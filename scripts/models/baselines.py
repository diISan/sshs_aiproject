"""모델마다 널리 쓰이는 기본 방법을 같은 데이터와 같은 지표로 돌려, 우리 방법과 나란히 비교한다.

사용법 (저장소 루트에서)
  python scripts/models/baselines.py model_a       # 선수 유형: GMM(BIC), Ward 계층 군집, 같은 유형 수의 K-평균 vs 최종 분할
  python scripts/models/baselines.py model_b       # 설문 연결: 다수 유형, kNN, 그래디언트 부스팅 vs 선택된 모델
  python scripts/models/baselines.py runs          # 득점 추정: Runs Created, BaseRuns, 선형 가중치 vs 시뮬레이터
  python scripts/models/baselines.py comparables   # 비슷한 선수 찾기: 비슷한 선수의 다음 시즌으로 성적 예측
결과는 results/baselines/에 저장한다.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import adjusted_rand_score, log_loss, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import KNeighborsClassifier

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/models"))
sys.path.insert(0, str(ROOT / "scripts/sim"))
OUT = ROOT / "results/baselines"
SEED = 0


def kappa_next(df, labels):
    """다음 시즌에도 같은 유형인 비율에서 유형 크기만으로 우연히 같아질 확률을 뺀 카파."""
    a = df[["league", "player_id", "season"]].assign(t=labels)
    pair = a.merge(a.assign(season=a["season"] - 1), on=["league", "player_id", "season"], suffixes=("", "_next"))
    share = pd.Series(labels).value_counts(normalize=True)
    same, chance = (pair["t"] == pair["t_next"]).mean(), (share ** 2).sum()
    return float((same - chance) / (1 - chance))


def centroid_assign(X, labels, Y):
    """군집 중심에 가장 가까운 군집으로 새 점을 배정한다(Ward처럼 예측 함수가 없는 방법의 재표본 비교용)."""
    C = np.stack([X[labels == k].mean(0) for k in np.unique(labels)])
    return ((Y[:, None, :] - C[None]) ** 2).sum(-1).argmin(1)


def cluster(method, X, k, seed=SEED):
    """방법별로 군집을 학습해 학습 데이터의 군집 번호와 새 데이터 배정 함수를 돌려준다."""
    if method == "kmeans":
        m = KMeans(k, n_init=10, random_state=seed).fit(X)
        return m.labels_, m.predict
    if method == "gmm":
        m = GaussianMixture(k, covariance_type="full", n_init=3, random_state=seed).fit(X)
        return m.predict(X), m.predict
    lab = AgglomerativeClustering(k, linkage="ward").fit_predict(X)
    return lab, lambda Y, X=X, lab=lab: centroid_assign(X, lab, Y)


def eval_cluster(method, df, X, k, n_boot=20, n_null=3):
    """모델 A와 같은 지표: 실루엣, 귀무 대비 차이, 부트스트랩 ARI, 홀짝 시즌 분할 ARI, 다음 시즌 카파."""
    rng = np.random.default_rng(SEED)
    lab, pred = cluster(method, X, k)
    sil = silhouette_score(X, lab, sample_size=min(4000, len(X)), random_state=SEED)
    nulls = []
    for i in range(n_null):
        r = np.random.default_rng([SEED, i])
        Xn = np.column_stack([r.permutation(X[:, j]) for j in range(X.shape[1])])
        ln, _ = cluster(method, Xn, k)
        nulls.append(silhouette_score(Xn, ln, sample_size=min(4000, len(X)), random_state=SEED))
    boot = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(X), len(X))
        _, pb = cluster(method, X[idx], k)
        boot.append(adjusted_rand_score(lab, pb(X)))
    odd = (df["season"] % 2 == 1).to_numpy()
    _, po = cluster(method, X[odd], k)
    _, pe = cluster(method, X[~odd], k)
    return {"method": method, "k": k, "silhouette": sil, "null_gap": sil - np.mean(nulls), "null_sd": np.std(nulls, ddof=1),
            "boot_ARI": float(np.mean(boot)), "season_ARI": adjusted_rand_score(po(X), pe(X)), "kappa_next": kappa_next(df, lab)}, lab


def run_model_a():
    """최종 유형 표의 입력 백분위(F)로 기본 군집 방법을 돌리고, 최종 두 단계 분할과 같은 지표로 비교한다."""
    rows = []
    for group in ["hitter", "pitcher"]:
        df = pd.read_csv(ROOT / f"data/processed/model/{group}_types.csv", dtype={"player_id": str})
        axes = [c for c in df.columns if c.endswith("_pct")]
        X = df[axes].to_numpy()
        K = df["type"].nunique()
        # GMM은 26차원 전체 공분산이 불안정해서, 모델 A와 같은 기준(검증 R² 0.8)으로 정한 PCA 공간에서 맞춘다.
        Z = PCA(12 if group == "hitter" else 10, random_state=SEED).fit_transform(X)
        bic = {k: GaussianMixture(k, covariance_type="full", n_init=3, random_state=SEED).fit(Z).bic(Z) for k in range(2, 9)}
        k_bic = min(bic, key=bic.get)
        final_lab = df["type"].to_numpy()
        rows.append({"group": group, "method": "final (two-level split)", "k": K, "kappa_next": kappa_next(df, final_lab),
                     "ARI_vs_final": 1.0, "note": "model A rule, k chosen per node"})
        for method, space, k, note in [("kmeans", X, K, "same k as final"), ("ward", X, K, "same k as final"),
                                        ("gmm", Z, K, "same k as final"), ("gmm", Z, k_bic, f"k by BIC (BIC k=2..8: {k_bic})"),
                                        ("kmeans", X, 2, "first split only")]:
            r, lab = eval_cluster(method, df, space, k)
            rows.append({"group": group, **r, "ARI_vs_final": adjusted_rand_score(final_lab, lab), "note": note})
        print(group, "BIC best k:", k_bic, flush=True)
    t = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    t.round(4).to_csv(OUT / "model_a_baselines.csv", index=False)
    print(t.round(3).to_string(index=False))


def run_model_b(seeds=3, draws=5):
    """평가자 3명, mid 잡음 설문에서 기본 분류기와 선택된 모델의 정확도와 로그 손실을 비교한다."""
    import model_b as mb
    rows = []
    for group, sets in mb.ITEM_SETS.items():
        df, K, _ = mb.load(group)
        for set_name, items in sets.items():
            trm = (df["season"] < mb.TEST_FROM).to_numpy()
            tr, te = df[trm].reset_index(drop=True), df[~trm].reset_index(drop=True)
            for seed in range(seeds):
                rng = np.random.default_rng(seed)
                Xa, idx = mb.augment(tr[items].to_numpy(), rng, 2)
                ya = tr["type"].to_numpy()[idx]
                models = {"majority": None,
                          "knn (k=50)": KNeighborsClassifier(50).fit(Xa, ya),
                          "gradient boosting": HistGradientBoostingClassifier(max_iter=300, early_stopping=True, random_state=seed).fit(Xa, ya)}
                prior = np.bincount(tr["type"], minlength=K) / len(tr)
                rr = np.random.default_rng(seed + 1)
                for d in range(draws):
                    X = mb.simulate_survey(te[items].to_numpy(), "mid", 3, rr)
                    y = te["type"].to_numpy()
                    for name, m in models.items():
                        p = np.tile(prior, (len(X), 1)) if m is None else m.predict_proba(X)
                        p = np.clip(p, 1e-6, 1)
                        p /= p.sum(1, keepdims=True)
                        rows.append({"group": group, "items": set_name, "model": name, "seed": seed,
                                     "accuracy": (p.argmax(1) == y).mean(), "log_loss": log_loss(y, p, labels=range(K))})
            print(group, set_name, flush=True)
    t = pd.DataFrame(rows).groupby(["group", "items", "model"])[["accuracy", "log_loss"]].mean().reset_index()
    ev = pd.read_csv(ROOT / "results/model_b/eval_summary.csv")
    ev = ev[(ev["noise"] == "mid") & (ev["raters"] == 3) & (ev["league"] == "all")][["group", "items", "model", "accuracy", "log_loss"]]
    chosen = json.loads((ROOT / "results/model_b/summary.json").read_text(encoding="utf-8"))["chosen_model"]
    ev["model"] = [f"{m} (chosen)" if chosen[f"{g}/{s}"] == m else m for g, s, m in zip(ev["group"], ev["items"], ev["model"])]
    t = pd.concat([t, ev]).sort_values(["group", "items", "log_loss"])
    OUT.mkdir(parents=True, exist_ok=True)
    t.round(4).to_csv(OUT / "model_b_baselines.csv", index=False)
    print(t.round(3).to_string(index=False))


def run_runs():
    """KBO 팀-시즌 득점을 고전 득점 추정식과 시뮬레이터로 맞춰 본다(2019는 볼넷 원본이 없어 뺀다)."""
    import simulator as sim
    sim.set_roe_pro()
    hs = pd.read_csv(ROOT / "data/processed/features/hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    hs = hs[(hs["league"] == "KBO") & (hs["season"] != 2019) & ~hs["team"].astype(str).str.contains("/")]
    cols = ["PA", "AB", "H", "n_single", "n_double", "n_triple", "n_hr", "n_ubb", "n_ibb", "n_hbp", "n_so", "n_sh", "n_sf", "n_gdp", "sb", "cs"]
    t = hs.groupby(["season", "team"])[cols].sum().reset_index()
    gl = pd.read_csv(ROOT / "data/processed/kbo/kbo_gamelogs_2010_2026.csv")
    # 경기 기록에는 취소, 연기된 경기가 0점으로 들어 있어, 정상적으로 끝난 경기만 남긴다.
    gl = gl[gl["status"] == "정상경기"]
    gl = pd.concat([gl[["season", "away_team", "away_score"]].set_axis(["season", "team", "R"], axis=1),
                    gl[["season", "home_team", "home_score"]].set_axis(["season", "team", "R"], axis=1)])
    act = gl.groupby(["season", "team"])["R"].agg(["sum", "count"]).rename(columns={"sum": "R", "count": "G"}).reset_index()
    t = t.merge(act, on=["season", "team"])
    TB = t["n_single"] + 2 * t["n_double"] + 3 * t["n_triple"] + 4 * t["n_hr"]
    BB = t["n_ubb"] + t["n_ibb"]
    # Runs Created 기본식(Bill James): (H + BB) × TB / (AB + BB)
    t["RC"] = (t["H"] + BB) * TB / (t["AB"] + BB)
    # BaseRuns(David Smyth): A × B / (B + C) + D, B 배수는 리그 득점에 맞추지 않은 1.02 그대로 둔다.
    A = t["H"] + BB + t["n_hbp"] - t["n_hr"] - 0.5 * t["n_ibb"]
    B = (1.4 * TB - 0.6 * t["H"] - 3 * t["n_hr"] + 0.1 * (BB + t["n_hbp"] - t["n_ibb"]) + 0.9 * (t["sb"] - t["cs"] - t["n_gdp"])) * 1.02
    C = t["AB"] - t["H"] + t["cs"] + t["n_gdp"]
    t["BaseRuns"] = A * B / (B + C) + t["n_hr"]
    # 선형 가중치: KBO 플레이 기록 전이표로 계산한 결과별 득점 가치를 리그 평균 득점에 더한다.
    eng = sim.Engine(level="pro")
    tab = sim.type_tables("KBO")
    lw = eng.linear_weights(eng.adjust(tab["H"].mean(0)[None])[0], tab["lg_sb_att"], tab["lg_sb_succ"])
    rv = lw["rv"]
    out_ = t["PA"] - t["H"] - BB - t["n_hbp"] - t["n_so"]
    raw = (rv[0] * t["n_so"] + rv[1] * (BB + t["n_hbp"]) + rv[2] * t["n_single"] + rv[3] * t["n_double"] + rv[4] * t["n_triple"]
           + rv[5] * t["n_hr"] + rv[6] * out_)
    t["LinearWeights"] = raw - raw.groupby(t["season"]).transform("mean") + t["R"].groupby(t["season"]).transform("mean")
    # 시뮬레이터: 팀 합산 타석 결과로 9명을 채워 9이닝 득점을 내고, 2023~2025 플레이 기록의 팀 경기당 평균 공격 이닝으로 경기당 득점으로 바꾼다.
    ev = sim.events()
    ev = ev[ev["game_date"].str[:4].astype(int) <= 2025]
    inn = ev.groupby(["game_pk", "bat_home"])["inning"].nunique().mean()
    sims = []
    for _, r in t.iterrows():
        P, a, s = sim.season_rates(r)
        m, _, _ = sim.expected_runs(eng, np.repeat(P[None], 9, 0), np.full(9, a), np.full(9, s), n_games=4000)
        sims.append(m * inn / 9)
    t["Simulator"] = np.array(sims) * t["G"]
    rows = []
    for c in ["RC", "BaseRuns", "LinearWeights", "Simulator"]:
        pg, ag = t[c] / t["G"], t["R"] / t["G"]
        rows.append({"estimator": c, "n_team_seasons": len(t), "corr": pg.corr(ag), "RMSE_runs_per_game": float(np.sqrt(((pg - ag) ** 2).mean())),
                     "mean_error_pct": float(((t[c] - t["R"]) / t["R"]).mean() * 100), "MAE_pct": float(((t[c] - t["R"]).abs() / t["R"]).mean() * 100)})
    res = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    t.round(3).to_csv(OUT / "runs_team_seasons.csv", index=False)
    res.round(4).to_csv(OUT / "runs_estimators.csv", index=False)
    print(f"공격 이닝/경기 {inn:.3f}")
    print(res.round(3).to_string(index=False))


def shape_similarity(p_m, x_m, P, X):
    """이전 롤모델 방식의 비슷함: 유형 겹침(바타차리야 계수)과 문항 프로필 모양(평균을 뺀 코사인)을 반씩 섞는다."""
    bc = np.sqrt(np.clip(P, 0, 1) * np.clip(p_m, 0, 1)).sum(1)
    a = x_m - x_m.mean()
    B = X - X.mean(1, keepdims=True)
    cos = (B @ a) / (np.linalg.norm(B, axis=1) * np.linalg.norm(a) + 1e-9)
    return 0.5 * bc + 0.5 * (cos + 1) / 2


def run_comparables(k=20):
    """비슷한 선수의 다음 시즌 변화로 성적을 예측해, 비슷함을 재는 방법들을 비교한다(PECOTA식 비교 대상 평가)."""
    import role_model as rm
    import simulator as sim
    sim.set_roe_pro()
    rv, steal = rm.run_values()
    rows = []
    for group in ["hitter", "pitcher"]:
        df, K = rm.pro_table(group, rv, steal)
        items = rm.ITEMS[group]
        nxt = df[["league", "season", "player_id", "value600"]].assign(season=df["season"] - 1).rename(columns={"value600": "next_value"})
        d = df.merge(nxt, on=["league", "season", "player_id"]).dropna(subset=items + ["value600", "next_value"]).reset_index(drop=True)
        d["delta"] = d["next_value"] - d["value600"]
        pool, test = d[d["season"] <= 2022].reset_index(drop=True), d[d["season"] >= 2023].reset_index(drop=True)
        P = pool[[f"prob_{j}" for j in range(K)]].to_numpy()
        X = pool[items].to_numpy()
        slope = np.polyfit(pool["value600"], pool["next_value"], 1)
        # PECOTA처럼 기본 예측(평균으로의 회귀) 위에, 비슷한 선수들이 자기 기본 예측에서 벗어난 정도의 평균을 더한다.
        resid = (pool["next_value"] - np.polyval(slope, pool["value600"])).to_numpy()
        rng = np.random.default_rng(SEED)
        preds = {m: [] for m in ["regression to mean", "random same type", "item distance, any type",
                                 "type overlap + profile shape (earlier role model)", "item distance within type (final role model)"]}
        for _, r in test.iterrows():
            x = r[items].to_numpy(float)
            p = r[[f"prob_{j}" for j in range(K)]].to_numpy(float)
            same = (pool["type"] == r["type"]).to_numpy()
            preds["regression to mean"].append(np.polyval(slope, r["value600"]))
            pick = rng.choice(np.nonzero(same)[0], k, replace=False)
            base = np.polyval(slope, r["value600"])
            preds["random same type"].append(base + resid[pick].mean())
            dist = np.sqrt(((X - x) ** 2).sum(1))
            preds["item distance, any type"].append(base + resid[np.argsort(dist)[:k]].mean())
            s = np.where(same, shape_similarity(p, x, P, X), -1)
            preds["type overlap + profile shape (earlier role model)"].append(base + resid[np.argsort(-s)[:k]].mean())
            # 최종 롤모델 방식은 같은 유형 안에서 문항 거리가 가장 가까운 선수들이다.
            preds["item distance within type (final role model)"].append(base + resid[np.argsort(np.where(same, dist, np.inf))[:k]].mean())
        y = test["next_value"].to_numpy()
        for m, v in preds.items():
            v = np.array(v)
            rows.append({"group": group, "method": m, "n_test": len(test), "RMSE_next_value": float(np.sqrt(((v - y) ** 2).mean())),
                         "corr_next_value": float(np.corrcoef(v, y)[0, 1]),
                         "corr_change": float(np.corrcoef(v - test["value600"], test["delta"])[0, 1])})
        print(group, len(pool), len(test), flush=True)
    t = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    t.round(4).to_csv(OUT / "comparables.csv", index=False)
    print(t.round(3).to_string(index=False))


def main():
    """명령에 맞는 비교를 실행한다."""
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["model_a", "model_b", "runs", "comparables"])
    a = ap.parse_args()
    {"model_a": run_model_a, "model_b": run_model_b, "runs": run_runs, "comparables": run_comparables}[a.cmd]()


if __name__ == "__main__":
    main()
