"""results/model_b/의 표를 읽어 모델 B 그림(모델 비교, 문항 묶음, 타석 결과 설명력, 보정 곡선)을 그린다(03번 노트북도 이 함수를 쓴다).

사용법 (저장소 루트에서)
  python scripts/models/model_b_figures.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results/model_b"
FIG = RES / "figures"
NOISE_ORDER = ["none", "low", "mid", "high", "lenient"]
# 그림마다 같은 모델과 문항 묶음이 같은 색이 되도록 범주 색을 고정한다.
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
MODEL_COLOR = dict(zip(["centroid", "logit", "mlp_clean", "mlp_hard", "mlp_soft"], COLORS))
SET_COLOR = {"H5": COLORS[0], "H6": COLORS[1], "H7": COLORS[2], "P3": COLORS[0], "P4": COLORS[1]}
GROUP_SETS = {"hitter": ["H5", "H6", "H7"], "pitcher": ["P3", "P4"]}


def load():
    """평가 요약, 원자료, 기준값, 실행 요약을 읽는다."""
    summ = pd.read_csv(RES / "eval_summary.csv")
    raw = pd.read_csv(RES / "eval_raw.csv")
    refs = pd.read_csv(RES / "references.csv")
    meta = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    return summ, raw, refs, meta


def _style(ax):
    """격자와 테두리를 맞춘다."""
    ax.grid(alpha=0.25, lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)


def plot_models(summ):
    """평가자 3명, 기본 문항 묶음에서 잡음 수준별 모델의 정확도와 로그 손실을 그린다."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharex=True)
    for col, (g, it) in enumerate([("hitter", "H5"), ("pitcher", "P3")]):
        s = summ[(summ["group"] == g) & (summ["items"] == it) & (summ["raters"] == 3) & (summ["league"] == "all")]
        ceil = summ[(summ["group"] == g) & (summ["items"] == it) & (summ["model"] == "ceiling") & (summ["league"] == "all")]
        for row, metric in enumerate(["accuracy", "log_loss"]):
            ax = axes[row][col]
            for m, c in MODEL_COLOR.items():
                v = s[s["model"] == m].set_index("noise").loc[NOISE_ORDER, metric]
                ax.plot(range(len(NOISE_ORDER)), v, "o-", color=c, lw=2, ms=6, label=m)
            ax.axhline(ceil[metric].iloc[0], color="gray", ls="--", lw=1, label="ceiling (exact percentiles)")
            ax.set_xticks(range(len(NOISE_ORDER)), NOISE_ORDER)
            ax.set_ylabel(metric.replace("_", " "))
            ax.set_title(f"{g.title()}s ({it}), 3 raters: {metric.replace('_', ' ')}")
            _style(ax)
    for ax in axes[1]:
        ax.set_xlabel("survey noise level")
    axes[0][0].legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def plot_items(summ, meta):
    """선택된 모델의 문항 묶음별 정확도를 평가자 수와 잡음 수준에 따라 그린다."""
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), sharey="row")
    for row, g in enumerate(["hitter", "pitcher"]):
        for col, n in enumerate([1, 3, 5]):
            ax = axes[row][col]
            for it in GROUP_SETS[g]:
                m = meta["chosen_model"][f"{g}/{it}"]
                s = summ[(summ["group"] == g) & (summ["items"] == it) & (summ["model"] == m) & (summ["raters"] == n) & (summ["league"] == "all")]
                v = s.set_index("noise").loc[NOISE_ORDER, "accuracy"]
                ax.plot(range(len(NOISE_ORDER)), v, "o-", color=SET_COLOR[it], lw=2, ms=6, label=f"{it} ({m})")
                ceil = summ[(summ["group"] == g) & (summ["items"] == it) & (summ["model"] == "ceiling") & (summ["league"] == "all")]["accuracy"].iloc[0]
                ax.axhline(ceil, color=SET_COLOR[it], ls=":", lw=1)
            ax.set_xticks(range(len(NOISE_ORDER)), NOISE_ORDER)
            ax.set_title(f"{g.title()}s: {n} rater(s)")
            if col == 0:
                ax.set_ylabel("test accuracy")
            if row == 1:
                ax.set_xlabel("survey noise level")
            _style(ax)
        axes[row][0].legend(fontsize=8, frameon=False, title="item set (model)", title_fontsize=8)
    fig.suptitle("Dotted lines: ceiling with exact percentiles", fontsize=9, y=0.995)
    fig.tight_layout()
    return fig


def plot_outcomes(summ, refs, meta):
    """설문 확률로 가중한 타석 결과 설명력을 유형을 모를 때, 알 때, 모델 A 확률을 쓸 때와 비교해 그린다."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for ax, g in zip(axes, ["hitter", "pitcher"]):
        r = refs[(refs["group"] == g) & (refs["league"] == "all")].set_index("reference")["outcome_R2"]
        for it in GROUP_SETS[g]:
            m = meta["chosen_model"][f"{g}/{it}"]
            s = summ[(summ["group"] == g) & (summ["items"] == it) & (summ["model"] == m) & (summ["raters"] == 3) & (summ["league"] == "all")]
            ax.plot(range(len(NOISE_ORDER)), s.set_index("noise").loc[NOISE_ORDER, "outcome_R2"], "o-", color=SET_COLOR[it], lw=2, ms=6, label=f"{it} ({m})")
        for name, ls in [("type_known", "--"), ("modelA_prob", ":")]:
            ax.axhline(r[name], color="gray", ls=ls, lw=1, label=name.replace("_", " "))
        ax.axhline(0, color="black", lw=0.8)
        ax.set_xticks(range(len(NOISE_ORDER)), NOISE_ORDER)
        ax.set_xlabel("survey noise level"), ax.set_ylabel("outcome R² (vs league mean)")
        ax.set_title(f"{g.title()}s: plate-appearance outcomes explained, 3 raters")
        _style(ax)
        ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    return fig


def plot_calibration_confusion(meta):
    """평가자 3명, mid 잡음에서 선택된 모델의 보정 곡선과 혼동 행렬을 그린다."""
    import model_b as mb
    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    rng = np.random.default_rng(1)
    for row, (g, sets) in enumerate(GROUP_SETS.items()):
        df, K, probs_a = mb.load(g)
        trm = (df["season"] < mb.TEST_FROM).to_numpy()
        tr, te = df[trm].reset_index(drop=True), df[~trm].reset_index(drop=True)
        y = te["type"].to_numpy()
        ax = axes[row][0]
        cms = []
        for it in [sets[0], sets[-1]]:
            name = meta["chosen_model"][f"{g}/{it}"]
            items = mb.ITEM_SETS[g][it]
            P = {"X": tr[items].to_numpy(), "_tr": mb.split_players(tr)}
            model = mb.fit_all(P, tr["type"].to_numpy(), probs_a[trm], K, mb.SEED, 4, only=name)[name]
            prob = model.predict_proba(mb.simulate_survey(te[items].to_numpy(), "mid", 3, rng))
            conf, ok = prob.max(1), prob.argmax(1) == y
            bins = pd.cut(conf, np.linspace(0, 1, 11))
            cal = pd.DataFrame({"conf": conf, "ok": ok}).groupby(bins, observed=True).agg(conf=("conf", "mean"), ok=("ok", "mean"), n=("ok", "size"))
            cal = cal[cal["n"] >= 20]
            ax.plot(cal["conf"], cal["ok"], "o-", color=SET_COLOR[it], lw=2, ms=6, label=f"{it} ({name})")
            cm = pd.crosstab(y, prob.argmax(1), normalize="index").reindex(index=range(K), columns=range(K), fill_value=0).to_numpy()
            cms.append((it, cm))
        ax.plot([0, 1], [0, 1], color="gray", ls=":", lw=1)
        ax.set_xlabel("predicted probability of top type"), ax.set_ylabel("observed accuracy")
        ax.set_title(f"{g.title()}s: calibration (3 raters, mid)")
        ax.legend(fontsize=8, frameon=False)
        _style(ax)
        for j, (it, cm) in enumerate(cms):
            a = axes[row][1 + j]
            a.imshow(cm, cmap="Blues", vmin=0, vmax=1)
            for i in range(K):
                for k in range(K):
                    a.text(k, i, f"{cm[i, k]:.2f}", ha="center", va="center", fontsize=8, color="white" if cm[i, k] > 0.6 else "black")
            a.set_xticks(range(K)), a.set_yticks(range(K))
            a.set_xlabel("predicted type"), a.set_ylabel("Model A type")
            a.set_title(f"{g.title()}s {it}: confusion (row-normalized)")
    fig.tight_layout()
    return fig


def main():
    """네 그림을 저장한다."""
    FIG.mkdir(parents=True, exist_ok=True)
    summ, raw, refs, meta = load()
    for name, fig in [("models", plot_models(summ)), ("item_sets", plot_items(summ, meta)),
                      ("outcomes", plot_outcomes(summ, refs, meta)), ("calibration_confusion", plot_calibration_confusion(meta))]:
        fig.savefig(FIG / f"{name}.png", dpi=150, bbox_inches="tight")
        plt.close(fig)
        print("저장:", (FIG / f"{name}.png").relative_to(ROOT))


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
