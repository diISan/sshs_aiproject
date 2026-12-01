"""시뮬레이터 검증, 팀 유형 지도(갈래 1), 시나리오와 순위 유지율(갈래 2) 그림을 그린다.

  python scripts/sim/sim_figures.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SIM, TM, SC = ROOT / "results/simulator", ROOT / "results/team_map", ROOT / "results/scenarios"
ITEM_EN = {"s_contact": "contact", "s_eye": "plate discipline", "s_power": "power", "s_hit": "hard contact", "s_speed": "speed",
           "s_stuff": "stuff", "s_control": "control", "s_stamina": "stamina"}
H_EN = ["aggressive swinger", "singles & speed", "power & strikeouts", "patient"]
P_EN = ["SP walks", "SP contact", "SP strikeout ace", "RP power", "RP contact"]
STRAT_EN = {"power": "swing away", "standard": "standard", "small": "small ball"}
plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})


def validation():
    """KBO 리그 득점 재현과 팀-시즌 세 방식의 득점 상관을 그린다."""
    lg = pd.read_csv(SIM / "validate_league.csv")
    tm = pd.read_csv(SIM / "validate_teams.csv")
    fig, ax = plt.subplots(1, 4, figsize=(15, 3.6))
    x = np.arange(len(lg))
    ax[0].bar(x - 0.2, lg["actual_R_per_9"], 0.4, label="actual (play-by-play)")
    ax[0].bar(x + 0.2, lg["sim_R_per_9"], 0.4, yerr=2 * lg["se"], label="simulated")
    ax[0].set_xticks(x, lg["season"])
    ax[0].set_ylim(4, 5.8)
    ax[0].set_title("KBO league runs per 9 innings")
    ax[0].legend(fontsize=7)
    lim = [tm["actual_R_per_9"].min() - 0.4, tm[["sim_actual_rates", "sim_type_items"]].max().max() + 0.4]
    for a, col, t in [(ax[1], "sim_actual_rates", "players' actual rates"), (ax[2], "sim_type_mix", "type probabilities only"),
                      (ax[3], "sim_type_items", "types + survey-item correction")]:
        a.scatter(tm["actual_R_per_9"], tm[col], s=14, alpha=0.7)
        r = tm[["actual_R_per_9", col]].corr().iloc[0, 1]
        a.plot(lim, lim, "k--", lw=0.6)
        a.set_title(f"Team-seasons: {t}\nr = {r:.2f}")
        a.set_xlabel("actual runs per 9 (KBO 2023-2026)")
        a.set_ylabel("simulated runs per 9 (top-9 hitters)")
    fig.tight_layout()
    (SIM / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(SIM / "figures/validation.png", bbox_inches="tight")
    plt.close(fig)


def team_map():
    """팀 유형 지도 위의 야구부 위치와 유형 구성 비교를 그린다."""
    prof = pd.read_csv(TM / "team_profiles.csv")
    s = json.loads((TM / "summary.json").read_text(encoding="utf-8"))
    gap = pd.read_csv(TM / "school_composition_gap.csv")
    import joblib
    pca2 = joblib.load(TM / "team_map.joblib")["pca2"]
    school_xy = pca2.transform(np.array(list(s["school_profile"].values()))[None])[0]
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1, 1.3]})
    for t, mk in zip(sorted(prof["team_type"].unique()), ["o", "s"]):
        for lg, c in [("MLB", "C0"), ("KBO", "C3")]:
            d = prof[(prof["team_type"] == t) & (prof["league"] == lg)]
            ax[0].scatter(d["map_x"], d["map_y"], s=14, marker=mk, c=c, alpha=0.5, label=f"type {t} · {lg}")
    ax[0].scatter(*school_xy, s=220, marker="*", c="k", label="school team (example survey)")
    ax[0].set_xlabel("PC1 of team type composition")
    ax[0].set_ylabel("PC2")
    ax[0].set_title("Team-type map (pro team-seasons)")
    ax[0].legend(fontsize=7)
    x = np.arange(len(gap))
    ax[1].bar(x - 0.27, gap["pro_mean"], 0.27, label="pro average")
    ax[1].bar(x, gap["top_scoring_mean"], 0.27, label="top-25% scoring pro teams")
    ax[1].bar(x + 0.27, gap["school"], 0.27, label="school team")
    ax[1].set_xticks(x, H_EN + P_EN, rotation=35, ha="right")
    ax[1].set_ylabel("share of roster (type probability)")
    ax[1].set_title("Type composition")
    ax[1].legend(fontsize=7)
    fig.tight_layout()
    (TM / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(TM / "figures/team_map.png", bbox_inches="tight")
    plt.close(fig)


def scenarios():
    """선수 가치, 작전 비교, 투수 실점, 훈련 효과 열지도, 순위 유지율을 그린다."""
    s = json.loads((SC / "summary.json").read_text(encoding="utf-8"))
    hit = pd.read_csv(SC / "hitters.csv")
    tr = pd.read_csv(SC / "training_hitters.csv")
    pit = pd.read_csv(SC / "pitchers.csv")
    st = pd.read_csv(SC / "strategy.csv")
    ret = s["retention"]
    (SC / "figures").mkdir(parents=True, exist_ok=True)

    # 첫 그림은 선수 가치, 작전 비교, 투수 실점을 나란히 둔다.
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    h = hit.sort_values("value_runs_per9", ascending=False)
    starters = set(s["lineup"])
    ax[0].bar(h["code"], h["value_runs_per9"], color=["C0" if c in starters else "0.7" for c in h["code"]])
    ax[0].set_title("Player value: runs per 9 if all 9 batters were this player\n(blue = starters)")
    ax[0].set_ylabel("runs per 9 innings (school level)")
    w = st.pivot(index="strategy", columns="level", values="runs_per9").loc[["power", "standard", "small"]]
    xx = np.arange(3)
    ax[1].bar(xx - 0.2, w["school"], 0.4, label="school level (assumed)")
    ax[1].bar(xx + 0.2, w["pro"], 0.4, label="pro level")
    ax[1].set_xticks(xx, [STRAT_EN[k] for k in w.index])
    ax[1].set_ylabel("runs per 9 innings")
    ax[1].set_title("Strategy comparison (recommended lineup)")
    ax[1].legend(fontsize=7)
    p = pit.sort_values("RA9")
    ax[2].bar(p["code"], p["RA9"], color=["C1" if v >= 0.5 else "C2" for v in p["starter_prob"]])
    ax[2].set_ylabel("runs allowed per 9 vs average lineup")
    ax[2].set_title("Pitchers (orange = starter type, green = reliever type)")
    fig.tight_layout()
    fig.savefig(SC / "figures/lineup_strategy_pitchers.png", bbox_inches="tight")
    plt.close(fig)

    # 둘째 그림은 훈련 효과 열지도와 결론별 순위 유지율이다.
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.2), gridspec_kw={"width_ratios": [1.2, 1]})
    m = tr.pivot(index="code", columns="item", values="delta_runs").reindex(index=s["lineup"], columns=list(ITEM_EN)[:5])
    im = ax[0].imshow(m.to_numpy(), cmap="viridis", aspect="auto")
    ax[0].set_xticks(range(m.shape[1]), [ITEM_EN[c] for c in m.columns], rotation=25, ha="right")
    ax[0].set_yticks(range(m.shape[0]), [f"{i + 1}. {c}" for i, c in enumerate(m.index)])
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.iloc[i, j]
            if pd.notna(v):
                ax[0].text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=7, color="w" if v < m.max().max() * 0.6 else "k")
    plt.colorbar(im, ax=ax[0], label="added runs per 9 innings")
    ax[0].set_title("Training effect: +1 survey point (batting order rows)")
    keys = ["top1_training_in_top3", "top3_overlap_mean", "item_focus_same", "item_top2_same_set", "starters_same_share",
            "top_order_1to4_same_set", "slot_agreement", "small_worse_than_standard", "best_strategy_same", "ace_same", "pitcher_focus_same",
            "team_type_same"]
    lab = ["top-1 training stays in top 3", "top-3 training overlap", "most useful ability", "top-2 abilities (set)", "starting nine",
           "batters 1-4 (set)", "exact batting slot", "small ball not better", "best strategy", "ace pitcher", "pitcher training focus",
           "team type"]
    v = [ret.get(k, np.nan) for k in keys]
    ax[1].barh(lab[::-1], v[::-1], color=["C2" if x >= 0.8 else "C7" for x in v[::-1]])
    ax[1].axvline(0.8, color="k", ls="--", lw=0.7)
    ax[1].set_xlim(0, 1)
    ax[1].set_xlabel(f"share of {ret['n_reps']} noisy surveys with the same conclusion")
    ax[1].set_title("Rank retention under ±1-point survey noise")
    fig.tight_layout()
    fig.savefig(SC / "figures/training_retention.png", bbox_inches="tight")
    plt.close(fig)


def main():
    """세 묶음의 그림을 저장한다."""
    validation()
    team_map()
    if (SC / "summary.json").exists():
        scenarios()
    print("그림 저장: results/simulator/figures, results/team_map/figures, results/scenarios/figures")


if __name__ == "__main__":
    main()
