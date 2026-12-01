"""6개 피처 기준선의 오토인코더 잠재공간을 k = 2~7로 나눠 보는 그림을 만든다.

02번 노트북의 기준선 설정(k→16→d→16→k, tanh, L-BFGS, 시드 3개 중 손실 최소)을 그대로 쓰고,
오토인코더 2·3차원 공간에서 K-평균을 k마다 돌려 다음을 그린다.
  1. 잠재공간 산점도: 실제 데이터와, 축마다 값을 섞어 축 사이 관계를 없앤 귀무 데이터
  2. 유형별 백분위 프로필: k가 늘 때 각 유형이 무엇을 뜻하는지
  3. 유형 흐름: k가 하나 늘 때 기존 유형이 어떻게 갈라지는지

입력은 data/processed/features/의 보정 전 횟수로 01번 노트북과 같은 비율·백분위를 다시 만든다.
클라우드 세션에 Lahman 원본이 없어서이며, MLB 타자 표본은 원래와 같고 KBO는 몇 명 차이가 난다.
유형 번호는 k-1 단계에서 가장 많이 겹치는 유형의 번호를 이어받게 맞춰, k가 바뀌어도 색이 같은 유형을 가리키게 한다.

사용법 (저장소 루트에서)
  python scripts/model_a/visualize_ae_k.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.neural_network import MLPRegressor

ROOT = Path(__file__).resolve().parents[2]
FEAT = ROOT / "data/processed/features"
BASE = ROOT / "results/baseline_6features"
OUT = BASE / "ae_k_sweep"
OUT.mkdir(parents=True, exist_ok=True)

KS = range(2, 8)
SEED = 0
H_AXES = ["p_contact", "p_bb", "p_single", "p_xbh", "p_hr", "p_sb_att"]
P_AXES = ["p_k", "p_control", "p_hr_supp", "p_stamina"]
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": "#bdbdbd", "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlesize": 9.5, "axes.titlecolor": INK, "figure.facecolor": "white",
})


def pct(df, col, higher_is_better=True):
    """리그·시즌 안의 백분위. 01번 노트북과 같은 정의다."""
    r = df.groupby(["league", "season"])[col].rank(pct=True)
    return r if higher_is_better else 1 - r + 1 / df.groupby(["league", "season"])[col].transform("size")


def load_hitters():
    h = pd.read_csv(FEAT / "hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    h = h[(h["PA"] >= 200) & ~((h["league"] == "KBO") & (h["season"] == 2019))].copy()
    bb = h["n_ubb"] + h["n_ibb"] + h["n_hbp"]
    h["k_rate"] = h["n_so"] / h["PA"]
    h["bb_rate"] = bb / h["PA"]
    h["single_rate"] = h["n_single"] / h["PA"]
    h["xbh_rate"] = (h["n_double"] + h["n_triple"]) / h["PA"]
    h["hr_rate"] = h["n_hr"] / h["PA"]
    h["sb_att_rate"] = (h["sb"] + h["cs"]) / (h["n_single"] + bb).clip(lower=1)
    h["p_contact"] = pct(h, "k_rate", higher_is_better=False)
    for c in ["bb_rate", "single_rate", "xbh_rate", "hr_rate", "sb_att_rate"]:
        h["p_" + c.replace("_rate", "")] = pct(h, c)
    return h.reset_index(drop=True)


def load_pitchers():
    p = pd.read_csv(FEAT / "pitcher_season.csv", dtype={"player_id": str}, low_memory=False)
    p = p[(p["TBF"] >= 150) & (p["G"] > 0)].copy()
    p["k_rate"] = p["n_so"] / p["TBF"]
    p["bb_rate"] = (p["n_ubb"] + p["n_ibb"] + p["n_hbp"]) / p["TBF"]
    p["hr_rate"] = p["n_hr"] / p["TBF"]
    p["ip_per_g"] = p["IPouts"] / 3 / p["G"]
    p["p_k"] = pct(p, "k_rate")
    p["p_control"] = pct(p, "bb_rate", higher_is_better=False)
    p["p_hr_supp"] = pct(p, "hr_rate", higher_is_better=False)
    p["p_stamina"] = pct(p, "ip_per_g")
    return p.reset_index(drop=True)


def fit_ae(X, d, seed):
    return MLPRegressor(hidden_layer_sizes=(16, d, 16), activation="tanh", solver="lbfgs",
                        max_iter=4000, alpha=1e-4, random_state=seed).fit(X, X)


def best_ae(X, d, seeds=(0, 1, 2)):
    # 시드마다 병렬로 학습하고 학습 손실이 가장 작은 것을 쓴다.
    models = Parallel(n_jobs=len(seeds))(delayed(fit_ae)(X, d, s) for s in seeds)
    return min(models, key=lambda m: m.loss_)


def encode(m, X):
    h = X
    for W, b in zip(m.coefs_[:2], m.intercepts_[:2]):
        h = np.tanh(h @ W + b)
    return h


def r2(m, X):
    return 1 - ((X - m.predict(X)) ** 2).sum() / ((X - X.mean(0)) ** 2).sum()


def sweep(Z):
    labels = {k: KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(Z) for k in KS}
    sil = {k: silhouette_score(Z, labels[k], sample_size=min(4000, len(Z)), random_state=SEED) for k in KS}
    return labels, sil


def align(labels):
    """k마다 유형 번호를 다시 매긴다. k=2는 크기 순, 그 뒤로는 k-1의 번호와 겹침이 최대가 되게 잇고 새 유형이 k-1번을 받는다."""
    ks = sorted(labels)
    out = {}
    first = labels[ks[0]]
    order = np.argsort(-np.bincount(first))
    out[ks[0]] = np.argsort(order)[first]
    for k in ks[1:]:
        prev, cur = out[k - 1], labels[k]
        C = pd.crosstab(cur, prev).reindex(index=range(k), columns=range(k - 1), fill_value=0).to_numpy()
        rows, cols = linear_sum_assignment(-C)
        mapping = {r: c for r, c in zip(rows, cols)}
        new = [r for r in range(k) if r not in mapping]
        mapping[new[0]] = k - 1
        out[k] = np.vectorize(mapping.get)(cur)
    return out


def null_data(X, rng):
    return np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])


def saved_eval(group, space):
    t = pd.read_csv(BASE / f"tables/model_a_{group}_cluster_selection.csv")
    return t[t["space"] == space].set_index("k")


def draw_scatter(ax, Z, lab, k, dims3):
    rng = np.random.default_rng(SEED)
    order = rng.permutation(len(Z))
    cols = np.array(COLORS)[lab[order]]
    if dims3:
        ax.scatter(Z[order, 0], Z[order, 1], Z[order, 2], c=cols, s=2, alpha=.5, linewidths=0, depthshade=False)
        ax.view_init(elev=22, azim=-58)
        for a in (ax.xaxis, ax.yaxis, ax.zaxis):
            a.set_pane_color((1, 1, 1, 0))
            a._axinfo["grid"]["color"] = GRID
        ax.set_xticklabels([]); ax.set_yticklabels([]); ax.set_zticklabels([])
    else:
        ax.scatter(Z[order, 0], Z[order, 1], c=cols, s=2.5, alpha=.5, linewidths=0, rasterized=True)
        ax.set_xticks([]); ax.set_yticks([])
    # 유형 번호를 중심에 적어 색 말고도 유형을 구분할 수 있게 한다.
    for j in range(k):
        c = Z[lab == j].mean(0)
        kw = dict(ha="center", va="center", fontsize=8, fontweight="bold", color=INK,
                  bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=COLORS[j], lw=1.2))
        if dims3:
            ax.text(c[0], c[1], c[2], str(j), **kw)
        else:
            ax.text(c[0], c[1], str(j), **kw)


def fig_latent(name, group, space, Z, lab, sil, Zn, labn, siln, r2v):
    dims3 = Z.shape[1] == 3
    ev = saved_eval(group, space)
    n = len(KS)
    fig = plt.figure(figsize=(2.55 * n, 5.9))
    for i, k in enumerate(KS):
        for row, (ZZ, LL, SS, tag) in enumerate([(Z, lab, sil, "data"), (Zn, labn, siln, "null")]):
            ax = fig.add_subplot(2, n, row * n + i + 1, projection="3d" if dims3 else None)
            draw_scatter(ax, ZZ, LL[k], k, dims3)
            if row == 0:
                e = ev.loc[k]
                ok = e["boot_ARI"] >= .7 and e["season_ARI"] >= .7 and e["gap"] > 2 * e["null_sd"]
                ax.set_title(f"k = {k}   silhouette {SS[k]:.2f}\n"
                             f"gap {e['gap']:+.3f} · boot {e['boot_ARI']:.2f} · season {e['season_ARI']:.2f}"
                             + ("  ✓" if ok else ""), fontsize=8.5)
            else:
                ax.set_title(f"null, k = {k}   silhouette {SS[k]:.2f}", fontsize=8.5, color=INK2)
    fig.text(0.008, 0.73, "data", rotation=90, va="center", fontsize=10, color=INK)
    fig.text(0.008, 0.27, "null\n(axes shuffled)", rotation=90, va="center", ha="center", fontsize=10, color=INK2)
    fig.suptitle(f"{name}: K-means in the {Z.shape[1]}-D autoencoder latent space (reconstruction R² {r2v:.2f}, all data)",
                 x=0.02, ha="left", fontsize=11, color=INK, y=0.995)
    fig.text(0.02, 0.945, "gap, boot, season = saved evaluation in results/baseline_6features "
             "(✓ passes the pre-set rule: both ARIs ≥ 0.7 and gap > 2 null SD)", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0.015, 0, 1, 0.94))
    path = OUT / f"{group}_{space}_latent_by_k.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_profiles(name, group, space, df, axes, lab):
    n = len(KS)
    fig, axs = plt.subplots(1, n, figsize=(2.9 * n + 1, 3.6 + 0.12 * max(KS)))
    fig.subplots_adjust(wspace=0.75)
    for ax, k in zip(axs, KS):
        prof = df[axes].groupby(lab[k]).mean().reindex(range(k))
        size = np.bincount(lab[k], minlength=k)
        m = prof.to_numpy()
        im = ax.imshow(m, cmap="RdBu_r", vmin=0.15, vmax=0.85, aspect="auto")
        ax.set_xticks(range(len(axes)), [a[2:] for a in axes], rotation=60, ha="right", fontsize=7.5)
        ax.set_yticks(range(k), [f"{j}  n={s}" for j, s in enumerate(size)], fontsize=7.5)
        ax.tick_params(axis="y", pad=6)
        for j, t in enumerate(ax.get_yticklabels()):
            t.set_bbox(dict(boxstyle="square,pad=0.15", fc="white", ec=COLORS[j], lw=1.5))
        for a in range(m.shape[0]):
            for b in range(m.shape[1]):
                ax.text(b, a, f"{m[a, b]:.2f}", ha="center", va="center", fontsize=6.5,
                        color="white" if abs(m[a, b] - .5) > .25 else INK)
        ax.set_title(f"k = {k}")
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
    cb = fig.colorbar(im, ax=axs, shrink=0.75, pad=0.015)
    cb.set_label("mean percentile within league-season")
    fig.suptitle(f"{name}: mean percentile by type, {space.upper()} latent space", x=0.02, ha="left", fontsize=11)
    path = OUT / f"{group}_{space}_profiles_by_k.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_flow(name, group, panels):
    """k가 하나 늘 때 유형이 갈라지는 모습. 막대 높이는 유형 크기, 띠 두께는 두 단계에서 겹치는 선수 수다."""
    fig, axs = plt.subplots(1, len(panels), figsize=(6.2 * len(panels), 4.6))
    axs = np.atleast_1d(axs)
    gap, w = 0.012, 0.16
    for ax, (space, lab, N) in zip(axs, panels):
        pos = {}
        for k in KS:
            size = np.bincount(lab[k], minlength=k) / N
            y = 0.0
            for j in range(k):
                pos[(k, j)] = (y, y + size[j])
                ax.add_patch(plt.Rectangle((k - w / 2, y), w, size[j], fc=COLORS[j], ec="white", lw=1))
                if size[j] > 0.045:
                    ax.text(k, y + size[j] / 2, str(j), ha="center", va="center", fontsize=7.5, color="white", fontweight="bold")
                y += size[j] + gap
        for k in list(KS)[:-1]:
            C = pd.crosstab(lab[k], lab[k + 1]).reindex(index=range(k), columns=range(k + 1), fill_value=0).to_numpy() / N
            out_off = {j: pos[(k, j)][0] for j in range(k)}
            in_off = {j: pos[(k + 1, j)][0] for j in range(k + 1)}
            t = np.linspace(0, 1, 40)
            s = 3 * t ** 2 - 2 * t ** 3
            x = (k + w / 2) + (1 - w) * t
            for a in range(k):
                for b in range(k + 1):
                    f = C[a, b]
                    if f < 0.002:
                        continue
                    y0, y1 = out_off[a], in_off[b]
                    lo = y0 + (y1 - y0) * s
                    ax.fill_between(x, lo, lo + f, color=COLORS[a], alpha=.35, lw=0)
                    out_off[a] += f
                    in_off[b] += f
        ax.set_xlim(min(KS) - .4, max(KS) + .4)
        ax.set_ylim(-0.02, 1 + gap * max(KS))
        ax.invert_yaxis()
        ax.set_xticks(list(KS), [f"k={k}" for k in KS])
        ax.set_yticks([])
        for s in ["left", "right", "top"]:
            ax.spines[s].set_visible(False)
        ax.set_title(f"{space.upper()} latent space", loc="left")
    fig.suptitle(f"{name}: how types split as k increases (bar height = share of player-seasons)",
                 x=0.02, ha="left", fontsize=11)
    fig.tight_layout()
    path = OUT / f"{group}_type_flow.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def run(name, group, df, axes, spaces):
    X = df[axes].to_numpy()
    rng = np.random.default_rng(SEED)
    Xn = null_data(X, rng)
    rows, flows, paths = [], [], []
    for space in spaces:
        d = int(space[2:])
        m, mn = best_ae(X, d), best_ae(Xn, d)
        Z, Zn = encode(m, X), encode(mn, Xn)
        lab, sil = sweep(Z)
        labn, siln = sweep(Zn)
        lab, labn = align(lab), align(labn)
        r2v = r2(m, X)
        paths.append(fig_latent(name, group, space, Z, lab, sil, Zn, labn, siln, r2v))
        paths.append(fig_profiles(name, group, space, df, axes, lab))
        flows.append((space, lab, len(df)))
        for k in KS:
            rows.append({"group": group, "space": space, "k": k, "n": len(df), "train_R2": round(r2v, 3),
                         "silhouette": round(sil[k], 3), "null_silhouette_1rep": round(siln[k], 3),
                         "sizes": "/".join(map(str, np.bincount(lab[k], minlength=k)))})
        df[[f"{space}_z{i}" for i in range(d)]] = Z
        for k in KS:
            df[f"{space}_k{k}"] = lab[k]
    paths.append(fig_flow(name, group, flows))
    keep = ["league", "season", "player_id", "name"] + axes + [c for c in df if c.startswith(tuple(spaces))]
    df[keep].to_csv(OUT / f"{group}_ae_labels_by_k.csv", index=False, encoding="utf-8-sig")
    return pd.DataFrame(rows), paths


def main():
    hit, pit = load_hitters(), load_pitchers()
    print("타자", hit.groupby("league").size().to_dict(), "/ 투수", pit.groupby("league").size().to_dict())
    th, ph = run("Hitters", "hitter", hit, H_AXES, ["ae2", "ae3"])
    tp, pp = run("Pitchers", "pitcher", pit, P_AXES, ["ae2", "ae3"])
    summary = pd.concat([th, tp])
    summary.to_csv(OUT / "summary_by_k.csv", index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False))
    for p in ph + pp:
        print(p.relative_to(ROOT))


if __name__ == "__main__":
    main()
