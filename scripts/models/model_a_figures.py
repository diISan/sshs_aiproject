"""results/model_a/의 표를 읽어 모델 A 그림(기저 비교, 유형 수 선택, 유형 프로필, 유형 지도)을 그린다(02번 노트북도 이 함수를 쓴다).

사용법 (저장소 루트에서)
  python scripts/models/model_a_figures.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results/model_a"
FIG = RES / "figures"
GROUPS, VERSIONS = ["hitter", "pitcher"], ["B6", "S", "F"]


def short(c):
    """축 이름에서 접두사와 접미사를 떼어 짧게 만든다."""
    return c.replace("b6_", "").replace("_pct", "")


def plot_basis():
    """차원 수별 PCA와 오토인코더의 검증 복원 R²를 그린다."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, g in zip(axes, GROUPS):
        for v, m in zip(VERSIONS, ["o", "s", "^"]):
            p = RES / f"{g}_{v}" / "basis.csv"
            if not p.exists() or not (RES / f"{g}_{v}" / "summary.json").exists():
                continue
            b = pd.read_csv(p)
            line = ax.plot(b["d"], b["PCA_val_R2"], m + "--", ms=4, label=f"{v} PCA")[0]
            ax.plot(b["d"], b["AE_val_R2"], m + "-", ms=4, color=line.get_color(), label=f"{v} AE")
        ax.axhline(0.8, color="gray", ls=":", lw=1)
        ax.set_xlabel("latent dimension d"), ax.set_ylabel("validation R²"), ax.set_title(f"{g.title()}s: reconstruction")
        ax.grid(alpha=0.3), ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "basis.png", dpi=150, bbox_inches="tight")
    return fig


def plot_selection(group, version):
    """표현 공간과 k별 귀무 대비 차이와 두 안정성을 그린다."""
    res = pd.read_csv(RES / f"{group}_{version}" / "cluster_selection.csv")
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.8))
    for ax, col, lab in zip(axes, ["gap", "boot_ARI", "season_ARI"], ["silhouette − null silhouette", "bootstrap ARI", "odd/even season ARI"]):
        for space, g in res.groupby("space", sort=False):
            ax.plot(g["k"], g[col], "o-", ms=4, label=space)
            if col == "gap":
                ax.fill_between(g["k"], 0, 2 * g["null_sd"], alpha=0.08)
        ax.axhline(0.7 if col != "gap" else 0, color="gray", ls=":", lw=1)
        ax.set_title(f"{group.title()}s {version}: {lab}"), ax.set_xlabel("k"), ax.grid(alpha=0.3)
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(FIG / f"selection_{group}_{version}.png", dpi=150, bbox_inches="tight")
    return fig


def plot_profile(group, version):
    """유형별 평균 백분위를 열지도로 그린다."""
    prof = pd.read_csv(RES / f"{group}_{version}" / "type_profile.csv", index_col=0, dtype={"path": str})
    axes_ = [c for c in prof.columns if c.endswith("_pct")]
    m = prof[axes_].to_numpy()
    fig, ax = plt.subplots(figsize=(max(6, 0.45 * len(axes_) + 2), 0.45 * len(prof) + 1.5))
    im = ax.imshow(m, cmap="RdBu_r", vmin=0.1, vmax=0.9, aspect="auto")
    ax.set_xticks(range(len(axes_)), [short(c) for c in axes_], rotation=60, ha="right")
    ax.set_yticks(range(len(prof)), [f"type {i} [{p}] n={n}" for i, p, n in zip(prof.index, prof["path"], prof["n"])])
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=7)
    ax.set_title(f"{group.title()}s {version}: mean percentile by type")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.savefig(FIG / f"profile_{group}_{version}.png", dpi=150, bbox_inches="tight")
    return fig


def plot_type_map(group, version):
    """유형을 입력 백분위 공간의 첫 두 주성분 위에 그린다(그림용 투영이라 분류에는 쓰지 않는다)."""
    t = pd.read_csv(RES / f"{group}_{version}" / "types.csv", dtype={"player_id": str, "type_path": str})
    axes_ = [c for c in t.columns if c.endswith("_pct")]
    Z = PCA(2).fit_transform(t[axes_])
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for i in sorted(t["type"].unique()):
        m = (t["type"] == i).to_numpy()
        ax.scatter(Z[m, 0], Z[m, 1], s=3, alpha=0.4, color=plt.cm.tab10(i % 10), label=f"{i} [{t.loc[m, 'type_path'].iloc[0]}]")
    ax.set_xlabel("PC1"), ax.set_ylabel("PC2"), ax.legend(title="type [path]", fontsize=8, markerscale=4)
    ax.set_title(f"{group.title()}s {version}: types on first two PCs")
    fig.savefig(FIG / f"type_map_{group}_{version}.png", dpi=150, bbox_inches="tight")
    return fig


def main():
    """모든 버전의 그림을 저장한다."""
    FIG.mkdir(parents=True, exist_ok=True)
    plot_basis()
    for g in GROUPS:
        for v in VERSIONS:
            if (RES / f"{g}_{v}" / "summary.json").exists():
                plot_selection(g, v), plot_profile(g, v), plot_type_map(g, v)
                plt.close("all")
    chosen = RES / "chosen.json"
    print("그림 저장:", FIG, "| 최종:", json.loads(chosen.read_text()) if chosen.exists() else "finalize 전")


if __name__ == "__main__":
    main()
