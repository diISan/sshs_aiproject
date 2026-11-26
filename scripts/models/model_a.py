"""모델 A: 프로 선수 기록으로 선수 유형을 비지도로 나눈다.

유형의 수와 의미를 미리 정하지 않는다. 피처 백분위를 기저(PCA, 오토인코더 잠재축)로 표현하고 K-평균 거리만으로 나눈 뒤,
유형 수는 결과를 보기 전에 정한 규칙으로 고른다. 나뉜 유형 하나하나에 같은 규칙을 다시 적용해 두 단계까지 하위 분할한다.

피처 버전 (docs/model_a.md)
  B6  비교 기준. 6개 비율(타자) 또는 4개 비율(투수)
  S   시즌 합계 피처
  F   시즌 합계 + 플레이·투구 피처

사용법 (저장소 루트에서)
  python scripts/models/model_a.py run --group hitter --version S
  python scripts/models/model_a.py run --group pitcher --version F --boot 50 --seeds 3 --jobs 4
  python scripts/models/model_a.py finalize      # 버전 비교와 최종 유형 출력

결과
  results/model_a/{group}_{version}/   선택 표, 분할 기록, 유형 프로필, 타석 결과 분포, 유지율, 예시
  results/model_a/comparison.csv       버전 비교
  data/processed/model/{hitter,pitcher}_types.csv, results/models/model_a.joblib   최종 유형 (finalize)
"""
import argparse
import hashlib
import json
import os
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score

ROOT = Path(__file__).resolve().parents[2]
FEAT = ROOT / "data/processed/features"
OUT = ROOT / "results/model_a"
CACHE = OUT / "_cache"
SEED = 0
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

# 모델에서 뺄 리그·시즌. KBO 2026 기록실 표는 11/26에 다시 받아 정상이 되었으므로 지금은 비어 있다(docs/features.md 검증 1).
EXCLUDE = set()

H_S = ["so", "ubb", "ibb", "hbp", "single", "double", "triple", "hr", "sh", "sf", "gdp", "babip", "sb_att", "sb_succ"]
H_F = H_S + ["pitches_pa", "swing", "whiff", "foul_swing", "called_take", "first_swing", "first_strike_seen", "three_ball",
             "two_strike_foul", "bunt_att", "gdp_opp_rate", "xbt"]
P_S = ["so", "ubb", "ibb", "hbp", "single", "xbh", "hr", "babip", "wp", "bk", "ip_per_g", "gs_share"]
P_F = P_S + ["pitches_pa", "swing", "whiff", "foul_swing", "called_take", "first_strike", "three_ball", "putaway", "gdp_opp_rate"]
# 기준선은 정리된 표의 보정 비율로 다시 만든다. 볼넷 축은 고의4구와 사구를 합친다(이전 기준선과 같은 정의).
H_B6 = {"so": ["so"], "bb": ["ubb", "ibb", "hbp"], "single": ["single"], "xbh": ["double", "triple"], "hr": ["hr"], "sb_att": ["sb_att"]}
P_B6 = {"so": ["so"], "bb": ["ubb", "ibb", "hbp"], "hr": ["hr"], "ip_per_g": ["ip_per_g"]}
VERSIONS = {"hitter": {"B6": H_B6, "S": H_S, "F": H_F}, "pitcher": {"B6": P_B6, "S": P_S, "F": P_F}}

SPACES = {"raw": None, "pca": "pca", "ae2": 2, "ae3": 3}
MIN_STAB, TOL, MIN_LEAF, MAX_DEPTH = 0.7, 0.01, 150, 2


def load(group, version):
    """규정 이상 선수-시즌만 쓰고, 버전의 모든 축이 있는 행만 남긴다. 입력은 리그·시즌 안 백분위(0~1)다."""
    df = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    df = df[df["qualified"]]
    df = df[~pd.MultiIndex.from_frame(df[["league", "season"]]).isin(list(EXCLUDE))]
    spec = VERSIONS[group][version]
    df = df.copy()
    if isinstance(spec, dict):
        b6 = pd.DataFrame({f"b6_{name}": df[parts].sum(axis=1, min_count=len(parts)) for name, parts in spec.items()}, index=df.index)
        b6_pct = b6.groupby([df["league"], df["season"]]).rank(pct=True).add_suffix("_pct")
        df = pd.concat([df, b6, b6_pct], axis=1)
        axes = list(b6_pct.columns)
    else:
        axes = [f"{c}_pct" for c in spec]
    n0 = df.groupby("league").size().to_dict()
    df = df.dropna(subset=axes).reset_index(drop=True)
    return df, axes, {"before_dropna": n0, "used": df.groupby("league").size().to_dict()}


# 오토인코더 (k→h→d→h→k, tanh, h = max(16, k)). 전체 배치 Adam으로 학습하고, 10% 검증 손실로 조기 종료한다. 시드마다 학습해 검증 손실이 가장 작은 것을 쓴다.
def ae_encode(ae, X):
    """학습이 끝난 오토인코더는 numpy 가중치 사전으로 들고 있어 병렬 작업 사이에 가볍게 주고받는다."""
    W = ae["W"]
    h = np.tanh((X - ae["mean"]) @ W[0] + W[1])
    return np.tanh(h @ W[2] + W[3])


def ae_predict(ae, X):
    W = ae["W"]
    h = np.tanh(ae_encode(ae, X) @ W[4] + W[5])
    return h @ W[6] + W[7] + ae["mean"]


def _train_one(X, d, seed, max_epochs=4000, patience=200, lr=1e-2, wd=1e-4):
    import torch
    from torch import nn

    torch.set_num_threads(1)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(X))
    n_val = max(1, len(X) // 10)
    mean = X[idx[n_val:]].mean(0)
    Xt = torch.tensor(X - mean, dtype=torch.float32)
    tr, va = torch.tensor(idx[n_val:]), torch.tensor(idx[:n_val])
    k, h = X.shape[1], max(16, X.shape[1])
    net = nn.Sequential(nn.Linear(k, h), nn.Tanh(), nn.Linear(h, d), nn.Tanh(), nn.Linear(d, h), nn.Tanh(), nn.Linear(h, k))
    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=wd)
    best, best_state, wait = np.inf, None, 0
    for _ in range(max_epochs):
        opt.zero_grad()
        loss = ((net(Xt[tr]) - Xt[tr]) ** 2).mean()
        loss.backward()
        opt.step()
        with torch.no_grad():
            v = ((net(Xt[va]) - Xt[va]) ** 2).mean().item()
        if v < best - 1e-7:
            best, best_state, wait = v, [p.detach().clone() for p in net.parameters()], 0
        else:
            wait += 1
            if wait >= patience:
                break
    W = [p.numpy().T.copy() if p.ndim == 2 else p.numpy().copy() for p in best_state]
    var = ((X[idx[:n_val]] - X[idx[:n_val]].mean(0)) ** 2).mean()
    return best, {"W": W, "mean": mean, "val_r2": 1 - best / var}


def fit_ae(X, d, seeds):
    """같은 데이터·차원·시드의 오토인코더는 캐시에서 읽는다. 귀무 데이터와 시즌 분할은 시드가 고정되어 있어 재실행 때 그대로 재사용된다."""
    key = hashlib.sha1(np.ascontiguousarray(X, dtype=np.float64).tobytes() + f"{d}|{tuple(seeds)}|v1".encode()).hexdigest()[:20]
    path = CACHE / f"ae_{key}.joblib"
    if path.exists():
        return joblib.load(path)
    best = min((_train_one(X, d, s) for s in seeds), key=lambda t: t[0])[1]
    CACHE.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, path)
    return best


def r2(Y, Yh):
    return 1 - ((Y - Yh) ** 2).sum() / ((Y - Y.mean(0)) ** 2).sum()


def basis_table(X, seeds, jobs):
    """같은 차원 수에서 PCA와 오토인코더가 검증 데이터를 얼마나 복원하는지 비교하고, PCA 차원(검증 R² 0.8 이상인 최소 차원)을 정한다."""
    rng = np.random.default_rng(SEED)
    idx = rng.permutation(len(X))
    va, tr = idx[: len(X) // 5], idx[len(X) // 5:]
    dims = [d for d in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16] if d < X.shape[1]]
    aes = Parallel(n_jobs=jobs)(delayed(fit_ae)(X[tr], d, seeds) for d in dims)
    rows = []
    for d, ae in zip(dims, aes):
        p = PCA(d).fit(X[tr])
        rows.append({"d": d, "PCA_val_R2": r2(X[va], p.inverse_transform(p.transform(X[va]))), "AE_val_R2": r2(X[va], ae_predict(ae, X[va]))})
    t = pd.DataFrame(rows)
    ok = t[t["PCA_val_R2"] >= 0.8]
    pca_d = int(ok["d"].iloc[0]) if len(ok) else int(t["d"].iloc[-1])
    return t, pca_d


def null_data(X, i):
    """축마다 값을 따로 섞어 축 사이의 관계를 없앤 데이터. i번째 귀무 데이터는 항상 같은 순열을 쓴다."""
    rng = np.random.default_rng([SEED, i])
    return np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])


def embed_fn(X, space, pca_d, seeds):
    if space == "raw":
        return lambda A: A
    if space == "pca":
        return PCA(pca_d, random_state=SEED).fit(X).transform
    ae = fit_ae(X, SPACES[space], seeds)
    return lambda A: ae_encode(ae, A)


def _embed_job(X, Xfit, space, pca_d, seeds):
    return embed_fn(Xfit, space, pca_d, seeds)(X)


def sil(Z, labels):
    return silhouette_score(Z, labels, sample_size=min(4000, len(Z)), random_state=SEED)


def _score(space, k, Z, nulls, Z_odd, Z_even, odd, n_boot, ti):
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(Z)
    s = sil(Z, km.labels_)
    s_nulls = [sil(Zn, KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(Zn)) for Zn in nulls]
    rng = np.random.default_rng([SEED, ti, k])
    boot = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(Z), len(Z))
        boot.append(adjusted_rand_score(km.labels_, KMeans(n_clusters=k, n_init=3, random_state=SEED).fit(Z[idx]).predict(Z)))
    la = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(Z_odd[odd]).predict(Z_odd)
    lb = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(Z_even[~odd]).predict(Z_even)
    return {"space": space, "k": k, "silhouette": s, "null_silhouette": np.mean(s_nulls), "null_sd": np.std(s_nulls, ddof=1),
            "gap": s - np.mean(s_nulls), "boot_ARI": np.mean(boot), "season_ARI": adjusted_rand_score(la, lb)}


def evaluate(df, axes, ks, pca_d, cfg):
    """표현 공간 × 유형 수마다 실루엣, 귀무 대비 차이, 재표본 안정성, 홀수·짝수 시즌 분할 안정성을 잰다."""
    X = df[axes].to_numpy(dtype=float)
    odd = (df["season"] % 2 == 1).to_numpy()
    nulls_X = [null_data(X, i) for i in range(cfg["n_null"])]
    jobs = []
    for space in SPACES:
        jobs.append((space, "main", X, X))
        jobs += [(space, f"null{i}", Xn, Xn) for i, Xn in enumerate(nulls_X)]
        jobs += [(space, "odd", X, X[odd]), (space, "even", X, X[~odd])]
    Zs = Parallel(n_jobs=cfg["jobs"])(delayed(_embed_job)(Xe, Xf, sp, pca_d, cfg["seeds"]) for sp, _, Xe, Xf in jobs)
    E = {(sp, role): Z for (sp, role, _, _), Z in zip(jobs, Zs)}
    tasks = []
    for ti, space in enumerate(SPACES):
        nulls = [E[(space, f"null{i}")] for i in range(cfg["n_null"])]
        for k in ks:
            tasks.append(delayed(_score)(space, k, E[(space, "main")], nulls, E[(space, "odd")], E[(space, "even")], odd, cfg["n_boot"], ti))
    return pd.DataFrame(Parallel(n_jobs=cfg["jobs"])(tasks))


def admissible(res):
    return res[(res["boot_ARI"] >= MIN_STAB) & (res["season_ARI"] >= MIN_STAB) & (res["gap"] > 2 * res["null_sd"])]


def choose(res):
    """두 안정성이 모두 0.7 이상이고 귀무 대비 차이가 귀무 표준편차의 2배를 넘는 후보 중 차이가 가장 큰 것. 차이가 0.01 안쪽이면 k가 작은 쪽."""
    ok = admissible(res)
    if ok.empty:
        return None
    best = ok["gap"].max()
    return ok[ok["gap"] >= best - TOL].sort_values(["k", "gap"], ascending=[True, False]).iloc[0]


# 하위 분할. 유형 번호는 분할 경로(예: 1.0)로 남기고, 각 단계의 하위 유형은 크기 순으로 번호를 매긴다.
def fit_node(X, space, k, pca_d, seeds):
    model = None if space == "raw" else PCA(pca_d, random_state=SEED).fit(X) if space == "pca" else fit_ae(X, SPACES[space], seeds)
    node = {"space": space, "k": k, "model": model}
    Z = node_embed(node, X)
    km = KMeans(n_clusters=k, n_init=50, random_state=SEED).fit(Z)
    km.cluster_centers_ = km.cluster_centers_[np.argsort(-np.bincount(km.labels_))]
    lab = km.predict(Z)
    d2 = ((Z[:, None, :] - km.cluster_centers_[None]) ** 2).sum(-1)
    node.update(kmeans=km, tau=d2[np.arange(len(Z)), lab].mean())
    return node


def node_embed(node, X):
    if node["space"] == "raw":
        return X
    if node["space"] == "pca":
        return node["model"].transform(X)
    return ae_encode(node["model"], X)


def node_proba(node, X):
    """유형 중심까지 거리 제곱의 소프트맥스. 온도는 유형 안 평균 제곱거리다."""
    Z = node_embed(node, X)
    d2 = ((Z[:, None, :] - node["kmeans"].cluster_centers_[None]) ** 2).sum(-1)
    p = np.exp(-(d2 - d2.min(1, keepdims=True)) / node["tau"])
    return p / p.sum(1, keepdims=True)


def child(path, j):
    return f"{path}.{j}" if path else str(j)


def grow(df, axes, pca_d, root_res, cfg):
    X_all = df[axes].to_numpy(dtype=float)
    tree, log, evals = {}, [], [root_res.assign(path="root")]
    path_of = np.empty(len(df), dtype=object)

    def visit(path, idx, depth):
        if path == "":
            res = root_res
        elif depth < MAX_DEPTH:
            res = evaluate(df.iloc[idx].reset_index(drop=True), axes, range(2, 7), pca_d, cfg)
            evals.append(res.assign(path=path))
        else:
            res = None
        entry = {"path": path or "root", "n": len(idx), "depth": depth}
        pick = choose(res) if res is not None else None
        if res is not None:
            best = res.sort_values("gap", ascending=False).iloc[0]
            entry.update(best_space=best["space"], best_k=int(best["k"]), best_gap=round(best["gap"], 3),
                         best_boot_ARI=round(best["boot_ARI"], 3), best_season_ARI=round(best["season_ARI"], 3))
        if pick is not None:
            node = fit_node(X_all[idx], pick["space"], int(pick["k"]), pca_d, cfg["seeds"])
            lab = node["kmeans"].predict(node_embed(node, X_all[idx]))
            sizes = np.bincount(lab, minlength=node["k"])
            if sizes.min() < MIN_LEAF:
                pick, entry["decision"] = None, f"stop: smallest subtype {sizes.min()}"
        elif res is None:
            entry["decision"] = "stop: max depth"
        else:
            entry["decision"] = "stop: no admissible candidate"
        if pick is None:
            tree[path] = None
            path_of[idx] = path or "0"
            log.append(entry)
            return
        entry.update(decision=f"split: {pick['space']}, k={int(pick['k'])}", gap=round(pick["gap"], 3),
                     boot_ARI=round(pick["boot_ARI"], 3), season_ARI=round(pick["season_ARI"], 3), sizes=sizes.tolist())
        log.append(entry)
        tree[path] = node
        for j in range(node["k"]):
            visit(child(path, j), idx[lab == j], depth + 1)

    visit("", np.arange(len(df)), 0)
    return tree, path_of, pd.DataFrame(log), pd.concat(evals, ignore_index=True)


def leaf_proba(tree, X):
    if tree.get("") is None:
        return ["0"], np.ones((len(X), 1))
    leaves = sorted(p for p, n in tree.items() if n is None)
    acc = {}

    def rec(path, w):
        node = tree[path]
        if node is None:
            acc[path] = w
            return
        P = node_proba(node, X)
        for j in range(node["k"]):
            rec(child(path, j), w * P[:, j])

    rec("", np.ones(len(X)))
    return leaves, np.column_stack([acc[l] for l in leaves])


# 분류 후 분석
def describe(profile, hi=0.65, lo=0.35):
    tags = []
    for _, r in profile.iterrows():
        h = [c.replace("_pct", "") for c in profile.columns if r[c] >= hi]
        l = [c.replace("_pct", "") for c in profile.columns if r[c] <= lo]
        tags.append(("high: " + ", ".join(h) if h else "") + (" / " if h and l else "") + ("low: " + ", ".join(l) if l else ""))
    return tags


def outcomes(out, group):
    """유형별 결과 분포. 리그 수준이 달라 리그별로 원 카운트를 합산한다(타석 수 가중). 시뮬레이터의 기본 입력이다."""
    g = out.groupby(["league", "type"])
    if group == "hitter":
        s = g[["PA", "n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "n_double", "n_triple", "n_hr", "sb", "cs"]].sum()
        t = pd.DataFrame({"K": s["n_so"], "BB_HBP": s["n_ubb"] + s["n_ibb"] + s["n_hbp"], "1B": s["n_single"], "2B": s["n_double"],
                          "3B": s["n_triple"], "HR": s["n_hr"]}).div(s["PA"], axis=0)
        t["out_in_play"] = 1 - t.sum(axis=1)
        on1 = s["n_single"] + s["n_ubb"] + s["n_ibb"] + s["n_hbp"]
        t["SB_att_per_on1"] = (s["sb"] + s["cs"]) / on1
        t["SB_success"] = s["sb"] / (s["sb"] + s["cs"])
        t["PA"] = s["PA"]
    else:
        s = g[["TBF", "n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "double", "triple", "n_hr", "IPouts", "G", "GS"]].sum()
        t = pd.DataFrame({"K": s["n_so"], "BB_HBP": s["n_ubb"] + s["n_ibb"] + s["n_hbp"], "1B": s["n_single"],
                          "2B_3B": s["double"] + s["triple"], "HR": s["n_hr"]}).div(s["TBF"], axis=0)
        t["out_in_play"] = 1 - t.sum(axis=1)
        t["IP_per_G"] = s["IPouts"] / 3 / s["G"]
        t["GS_share"] = s["GS"] / s["G"]
        t["TBF"] = s["TBF"]
    t["n"] = g.size()
    return t.round(4).reset_index()


def persistence(out):
    """다음 시즌 유지율과, 유형 크기만으로 우연히 같아질 확률을 뺀 카파."""
    a = out[["league", "player_id", "season", "type"]]
    b = a.assign(season=a["season"] - 1).rename(columns={"type": "next_type"})
    pair = a.merge(b, on=["league", "player_id", "season"])
    share = out["type"].value_counts(normalize=True)
    same, chance = (pair["type"] == pair["next_type"]).mean(), (share ** 2).sum()
    trans = pd.crosstab(pair["type"], pair["next_type"], normalize="index").round(3)
    return {"pairs": int(len(pair)), "same_type": round(float(same), 4), "chance": round(float(chance), 4),
            "kappa": round(float((same - chance) / (1 - chance)), 4) if chance < 1 else 0.0}, trans


def examples(out, size_col, n=4):
    rows = []
    for t, g in out.groupby("type"):
        g = g[g[size_col] >= g[size_col].quantile(0.5)].sort_values(f"prob_{t}", ascending=False)
        for lg in ["KBO", "MLB"]:
            ex = g[g["league"] == lg].head(n)
            rows.append({"type": t, "league": lg, "examples": ", ".join(f"{r['name']}({r['season']})" for _, r in ex.iterrows())})
    return pd.DataFrame(rows)


def run(group, version, cfg):
    t0 = time.time()
    out_dir = OUT / f"{group}_{version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    df, axes, counts = load(group, version)
    X = df[axes].to_numpy(dtype=float)
    print(f"[{group} {version}] {len(df)}행, 축 {len(axes)}개, {counts['used']}", flush=True)

    basis, pca_d = basis_table(X, cfg["seeds"], cfg["jobs"])
    basis.round(4).to_csv(out_dir / "basis.csv", index=False)
    print(f"  기저: PCA 차원 {pca_d}\n{basis.round(3).to_string(index=False)}", flush=True)

    ks = range(2, 11) if group == "hitter" else range(2, 9)
    res = evaluate(df, axes, ks, pca_d, cfg)
    res.round(4).to_csv(out_dir / "cluster_selection.csv", index=False)
    pick = choose(res)
    print(f"  선택: {None if pick is None else pick[['space', 'k', 'gap', 'boot_ARI', 'season_ARI']].to_dict()} ({time.time() - t0:.0f}s)", flush=True)

    tree, paths, log, evals = grow(df, axes, pca_d, res, cfg)
    log.to_csv(out_dir / "split_tree.csv", index=False, encoding="utf-8-sig")
    evals.round(4).to_csv(out_dir / "cluster_selection_all_nodes.csv", index=False)
    print(log.to_string(index=False), flush=True)

    leaves, prob = leaf_proba(tree, X)
    out = df.copy()
    out["type_path"] = paths
    out["type"] = out["type_path"].map({l: i for i, l in enumerate(leaves)})
    for i in range(len(leaves)):
        out[f"prob_{i}"] = prob[:, i]

    size_col = "PA" if group == "hitter" else "TBF"
    prof = out.groupby("type")[axes].mean()
    table = prof.round(3)
    table.insert(0, "path", out.groupby("type")["type_path"].first())
    table["n"] = out.groupby("type").size()
    table["KBO_share"] = out.groupby("type")["league"].apply(lambda s: (s == "KBO").mean()).round(3)
    table["max_prob_median"] = out.filter(like="prob_").max(axis=1).groupby(out["type"]).median().round(3)
    table["description"] = describe(prof)
    table.to_csv(out_dir / "type_profile.csv", encoding="utf-8-sig")
    outcomes(out, group).to_csv(out_dir / "type_outcomes.csv", index=False, encoding="utf-8-sig")
    pers, trans = persistence(out)
    trans.to_csv(out_dir / "persistence_transition.csv", encoding="utf-8-sig")
    examples(out, size_col).to_csv(out_dir / "type_examples.csv", index=False, encoding="utf-8-sig")
    agree = float((out.filter(like="prob_").to_numpy().argmax(1) == out["type"]).mean())

    keep = ["league", "season", "player_id", "name", "team", size_col, "type", "type_path"] + [f"prob_{i}" for i in range(len(leaves))]
    out[keep + axes].to_csv(out_dir / "types.csv", index=False, encoding="utf-8-sig")
    joblib.dump({"group": group, "version": version, "axes": axes, "tree": tree, "leaves": leaves, "pca_d": pca_d}, out_dir / "model.joblib")

    summary = {"group": group, "version": version, "axes": axes, "n": int(len(df)), "counts": counts, "pca_d": pca_d,
               "root_pick": None if pick is None else {k: (v.item() if hasattr(v, "item") else v) for k, v in pick.to_dict().items()},
               "n_types": len(leaves), "leaves": leaves, "type_sizes": out["type"].value_counts().sort_index().tolist(),
               "persistence": pers, "prob_argmax_agrees_with_path": round(agree, 4), "config": cfg, "seconds": round(time.time() - t0)}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"  유형 {len(leaves)}개 {summary['type_sizes']}, 유지율 {pers}, {summary['seconds']}s", flush=True)
    return summary


def survey_items(types, group):
    """모델 B가 쓰는 설문 문항 백분위(docs/survey/README.md 대응표). 보정 비율로 계산하고 유형 표본 안의 리그·시즌 백분위로 둔다."""
    df = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    df = types[["league", "season", "player_id"]].merge(df, on=["league", "season", "player_id"], how="left")
    g = [df["league"], df["season"]]
    pct = lambda x, asc=True: x.groupby(g).rank(pct=True, ascending=asc)
    if group == "hitter":
        items = {"s_contact": pct(df["so"], asc=False), "s_eye": pct(df["ubb"] + df["ibb"] + df["hbp"]),
                 "s_power": pct(df["double"] + df["triple"] + df["hr"]), "s_hit": pct(df["babip"]),
                 "s_speed": pct((pct(df["sb_att"]) + pct(df["triple"])) / 2)}
    else:
        items = {"s_stuff": pct(df["so"]), "s_control": pct(df["ubb"] + df["ibb"] + df["hbp"], asc=False), "s_stamina": pct(df["ip_per_g"])}
    return pd.DataFrame(items, index=types.index)


# 최종 버전 선택 규칙 (결과를 보기 전에 정함, docs/model_a.md)
# 후보는 S와 F다(B6은 비교 기준). 첫 분할이 규칙을 통과한 버전 중 다음 시즌 유지 카파가 큰 쪽을 고르고,
# 카파 차이가 0.02 안쪽이면 표본이 넓은(KBO 2010~2025를 모두 쓰는) S를 고른다.
def finalize():
    rows, chosen = [], {}
    for group in ["hitter", "pitcher"]:
        cand = {}
        for version in ["B6", "S", "F"]:
            p = OUT / f"{group}_{version}" / "summary.json"
            if not p.exists():
                continue
            s = json.loads(p.read_text(encoding="utf-8"))
            rp = s["root_pick"] or {}
            rows.append({"group": group, "version": version, "n": s["n"], "n_axes": len(s["axes"]), "pca_d": s["pca_d"],
                         "root_space": rp.get("space"), "root_k": rp.get("k"), "root_gap": rp.get("gap"), "root_boot_ARI": rp.get("boot_ARI"),
                         "root_season_ARI": rp.get("season_ARI"), "n_types": s["n_types"], "type_sizes": s["type_sizes"],
                         **{f"persist_{k}": v for k, v in s["persistence"].items()}})
            if version in ("S", "F") and s["root_pick"] is not None:
                cand[version] = s["persistence"]["kappa"]
        if cand:
            best = max(cand, key=cand.get)
            if best == "F" and "S" in cand and cand["F"] - cand["S"] <= 0.02:
                best = "S"
            chosen[group] = best
    comp = pd.DataFrame(rows)
    comp["chosen"] = [chosen.get(g) == v for g, v in zip(comp["group"], comp["version"])]
    comp.to_csv(OUT / "comparison.csv", index=False, encoding="utf-8-sig")
    print(comp.to_string(index=False))

    model_dir, mod = ROOT / "data/processed/model", ROOT / "results/models"
    model_dir.mkdir(parents=True, exist_ok=True)
    mod.mkdir(parents=True, exist_ok=True)
    bundle = {}
    for group, version in chosen.items():
        src = OUT / f"{group}_{version}"
        types = pd.read_csv(src / "types.csv", dtype={"player_id": str, "type_path": str})
        types = pd.concat([types, survey_items(types, group)], axis=1)
        types.to_csv(model_dir / f"{group}_types.csv", index=False, encoding="utf-8-sig")
        pd.read_csv(src / "type_outcomes.csv").to_csv(model_dir / f"{group}_type_outcomes.csv", index=False, encoding="utf-8-sig")
        bundle[group] = joblib.load(src / "model.joblib")
    joblib.dump(bundle, mod / "model_a.joblib")
    (OUT / "chosen.json").write_text(json.dumps(chosen), encoding="utf-8")
    print("최종:", chosen)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--group", choices=["hitter", "pitcher"], required=True)
    r.add_argument("--version", choices=["B6", "S", "F"], required=True)
    r.add_argument("--seeds", type=int, default=3)
    r.add_argument("--boot", type=int, default=50)
    r.add_argument("--null", type=int, default=3)
    r.add_argument("--jobs", type=int, default=os.cpu_count())
    sub.add_parser("finalize")
    a = ap.parse_args()
    if a.cmd == "run":
        cfg = {"seeds": list(range(a.seeds)), "n_boot": a.boot, "n_null": a.null, "jobs": a.jobs}
        with parallel_config(backend="loky", inner_max_num_threads=1):
            run(a.group, a.version, cfg)
    else:
        finalize()


if __name__ == "__main__":
    main()
