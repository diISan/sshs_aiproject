"""모델 A 1차 구현: 프로 타자 시즌 기록으로 타자 유형을 나눈다.

KBO(2010~2026, 2019 제외)와 MLB(Lahman, 2015~2025) 타자-시즌을 타석당 비율로 바꾸고,
리그·시즌 안에서 백분위로 바꿔 두 리그의 수준 차이를 없앤 뒤
오토인코더(6→8→2→8→6)로 2차원으로 압축하고 K-평균으로 유형을 나눈다.

사용법 (저장소 루트에서)
  pip install pandas scikit-learn
  python scripts/models/model_a_hitter_types.py --min-pa 200
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.neural_network import MLPRegressor

FEATURES = ["k_rate", "bb_rate", "single_rate", "xbh_rate", "hr_rate", "sb_att_rate"]


def add_rates(df):
    """타석당 비율 6개. 도루 시도는 1루 출루(단타·볼넷·사구) 대비로 잡는다."""
    df = df.copy()
    df["1B"] = df["H"] - df["2B"] - df["3B"] - df["HR"]
    df["k_rate"] = df["SO"] / df["PA"]
    df["bb_rate"] = (df["BB"] + df["HBP"]) / df["PA"]
    df["single_rate"] = df["1B"] / df["PA"]
    df["xbh_rate"] = (df["2B"] + df["3B"]) / df["PA"]
    df["hr_rate"] = df["HR"] / df["PA"]
    df["sb_att_rate"] = (df["SB"] + df["CS"]) / (df["1B"] + df["BB"] + df["HBP"]).clip(lower=1)
    return df


def load_kbo(root, min_pa):
    h = pd.read_csv(root / "data/processed/kbo/kbo_hitter_season_2010_2026.csv")
    # 2019년은 KBO 사이트에서 볼넷·삼진 항목을 받지 못해 뺀다.
    h = h[(h["season"] != 2019) & (h["PA"] >= min_pa)].dropna(subset=["BB", "SO", "HBP"])
    h[["SB", "CS"]] = h[["SB", "CS"]].fillna(0)
    h["league"] = "KBO"
    return add_rates(h)[["league", "season", "player_id", "name", "PA"] + FEATURES]


def load_mlb(root, min_pa):
    b = pd.read_csv(root / "data/raw/pro/mlb/lahman/Batting.csv")
    b = b[(b["yearID"] >= 2015) & (b["yearID"] <= 2025)]
    # 한 시즌에 여러 팀을 거친 선수는 합친다.
    cols = ["AB", "H", "2B", "3B", "HR", "SB", "CS", "BB", "SO", "HBP", "SH", "SF"]
    b = b.groupby(["playerID", "yearID"], as_index=False)[cols].sum()
    b["PA"] = b["AB"] + b["BB"] + b["HBP"] + b["SH"] + b["SF"]
    b = b[b["PA"] >= min_pa].rename(columns={"playerID": "player_id", "yearID": "season"})
    b["name"] = b["player_id"]
    b["league"] = "MLB"
    return add_rates(b)[["league", "season", "player_id", "name", "PA"] + FEATURES]


def to_percentile(df):
    """리그·시즌 안의 백분위(0~1). 삼진율은 낮을수록 좋으므로 뒤집어 '컨택' 점수로 쓴다."""
    p = df.groupby(["league", "season"])[FEATURES].rank(pct=True)
    p["k_rate"] = 1 - p["k_rate"]
    return p.rename(columns={"k_rate": "contact"})


def encode(model, X):
    """학습한 오토인코더의 앞 두 층(6→8→2)만 통과시켜 2차원 잠재값을 얻는다."""
    h = X
    for W, b in zip(model.coefs_[:2], model.intercepts_[:2]):
        h = np.tanh(h @ W + b)
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-pa", type=int, default=200)
    ap.add_argument("--k-range", default="4,5,6,7")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results/tables")
    args = ap.parse_args()

    root = Path(".")
    raw = pd.concat([load_kbo(root, args.min_pa), load_mlb(root, args.min_pa)], ignore_index=True)
    pct = to_percentile(raw)
    X = pct.to_numpy()

    ae = MLPRegressor(hidden_layer_sizes=(8, 2, 8), activation="tanh", max_iter=3000,
                      random_state=args.seed, early_stopping=True)
    ae.fit(X, X)
    recon = 1 - ((ae.predict(X) - X) ** 2).sum() / ((X - X.mean(0)) ** 2).sum()
    Z = encode(ae, X)

    # 잠재 공간에서 실루엣 점수가 가장 높은 유형 수를 고른다.
    scores = {}
    for k in [int(v) for v in args.k_range.split(",")]:
        km = KMeans(k, n_init=20, random_state=args.seed).fit(Z)
        scores[k] = silhouette_score(Z, km.labels_, sample_size=min(5000, len(Z)), random_state=args.seed)
    k = max(scores, key=scores.get)
    labels = KMeans(k, n_init=20, random_state=args.seed).fit_predict(Z)

    out = raw.assign(type=labels, z1=Z[:, 0], z2=Z[:, 1])
    profile = pct.assign(type=labels).groupby("type").mean().round(2)
    profile["n"] = out.groupby("type").size()
    profile["KBO_share"] = out.groupby("type")["league"].apply(lambda s: (s == "KBO").mean()).round(2)
    rates = out.groupby("type")[FEATURES].mean().round(3)

    Path(args.out).mkdir(parents=True, exist_ok=True)
    out.to_csv(Path(args.out) / "model_a_hitter_types.csv", index=False, encoding="utf-8-sig")
    profile.to_csv(Path(args.out) / "model_a_type_profile_pct.csv", encoding="utf-8-sig")
    rates.to_csv(Path(args.out) / "model_a_type_rates.csv", encoding="utf-8-sig")

    print(f"타자-시즌 {len(out)}개 (KBO {int((out.league == 'KBO').sum())}, MLB {int((out.league == 'MLB').sum())})")
    print(f"오토인코더 복원 설명력 R^2 = {recon:.3f}")
    print("유형 수별 실루엣:", {k_: round(v, 3) for k_, v in scores.items()}, "-> k =", k)
    print("\n유형별 백분위 평균")
    print(profile.to_string())
    print("\n유형별 타석당 비율")
    print(rates.to_string())


if __name__ == "__main__":
    main()
