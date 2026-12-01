"""발표 자료용 그림: 선수 유형별 핵심 지표 여섯 개의 평균 백분위를 처음 보는 사람도 읽을 수 있게 그린다.

  python scripts/final_figures.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/final_figures"

# 유형마다 보여 줄 지표와 영어 이름, 유형 이름이다(분류가 끝난 뒤 붙인 해석).
PANELS = {
    "hitter": {"cols": {"so_pct": "Strikeout", "ubb_pct": "Walk", "hr_pct": "Home run", "single_pct": "Single",
                        "swing_pct": "Swing rate", "pitches_pa_pct": "Pitches / PA"},
               "names": ["Aggressive swinger", "Singles & speed", "Power & strikeout", "Patient"], "title": "Hitter types (4)"},
    "pitcher": {"cols": {"so_pct": "Strikeout", "ubb_pct": "Walk", "hr_pct": "HR allowed", "whiff_pct": "Whiff rate",
                         "ip_per_g_pct": "Innings / game", "gs_share_pct": "Start share"},
                "names": ["SP walks", "SP contact", "SP strikeout ace", "RP power", "RP contact"], "title": "Pitcher types (5)"},
}


def main():
    """타자와 투수 유형 프로필을 위아래로 그린 그림 한 장을 저장한다."""
    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 6.4), gridspec_kw={"height_ratios": [4, 5]}, constrained_layout=True)
    for ax, (group, cfg) in zip(axes, PANELS.items()):
        t = pd.read_csv(ROOT / f"data/processed/model/{group}_types.csv")
        m = t.groupby("type")[list(cfg["cols"])].mean()
        im = ax.imshow(m.to_numpy(), cmap="RdBu_r", vmin=0.15, vmax=0.85, aspect="auto")
        ax.set_xticks(range(m.shape[1]), list(cfg["cols"].values()), rotation=20, ha="right")
        ax.set_yticks(range(m.shape[0]), [f"{cfg['names'][k]} (n={(t['type'] == k).sum():,})" for k in m.index])
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                v = m.iloc[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9, color="white" if v > 0.75 or v < 0.25 else "black")
        ax.set_title(cfg["title"])
    fig.colorbar(im, ax=axes, shrink=0.6, label="mean league percentile")
    fig.savefig(OUT / "type_profiles.png", dpi=200, bbox_inches="tight")
    print("저장:", (OUT / "type_profiles.png").relative_to(ROOT))


if __name__ == "__main__":
    main()
