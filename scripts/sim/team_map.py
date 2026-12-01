"""갈래 1: 팀 유형 진단. 프로 팀-시즌의 선수 유형 구성으로 팀 유형 지도를 만들고, 야구부 로스터를 그 위에 놓는다.

팀 프로필은 그 팀-시즌 규정 선수들의 유형 확률 평균이다(타자 4유형은 타석, 투수 5유형은 상대 타자 수로 가중). 팀 유형은 모델 A와
같은 방식으로 나눈다. 표현 공간 4개(원공간, PCA, 오토인코더 2·3차원) × k = 2~6마다 귀무 대비 실루엣 차이, 부트스트랩 ARI,
홀수·짝수 시즌 분할 ARI를 재고, 모델 A의 선택 규칙(실행 전에 정한 것)을 그대로 쓴다. 규칙을 통과한 후보가 없으면 팀 유형을 나누지 않고,
지도 위에서 가장 가까운 프로 팀-시즌들(최근접 20개)로 진단한다.

사용법 (저장소 루트에서)
  python scripts/sim/team_map.py run   [--survey data/processed/model/school_type_probs_example.csv]
"""
import argparse
import json
import os
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from joblib import parallel_config
from sklearn.decomposition import PCA

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/models"))
sys.path.insert(0, str(ROOT / "scripts/sim"))
import model_a  # noqa: E402
import simulator as sim  # noqa: E402

MODEL = ROOT / "data/processed/model"
FEAT = ROOT / "data/processed/features"
OUT = ROOT / "results/team_map"
H_NAMES = ["aggressive swinger", "singles & speed", "power & strikeouts", "patient"]
P_NAMES = ["SP walks", "SP contact", "SP strikeout ace", "RP power", "RP contact"]
N_NEIGHBORS = 20


def team_profiles():
    """팀-시즌마다 타자·투수 유형 구성과 팀 공격·투구 기록(전체 선수 합산)을 만든다."""
    h = pd.read_csv(MODEL / "hitter_types.csv", dtype={"player_id": str})
    p = pd.read_csv(MODEL / "pitcher_types.csv", dtype={"player_id": str})
    hk, pk = h["type"].nunique(), p["type"].nunique()
    key = ["league", "season", "team"]
    hm = h.groupby(key).apply(lambda g: pd.Series(np.average(g[[f"prob_{k}" for k in range(hk)]], axis=0, weights=g["PA"]),
                                                  index=[f"h{k}" for k in range(hk)]), include_groups=False)
    pm = p.groupby(key).apply(lambda g: pd.Series(np.average(g[[f"prob_{k}" for k in range(pk)]], axis=0, weights=g["TBF"]),
                                                  index=[f"p{k}" for k in range(pk)]), include_groups=False)
    nh, npi = h.groupby(key).size().rename("n_hitters"), p.groupby(key).size().rename("n_pitchers")
    prof = hm.join(pm, how="inner").join(nh).join(npi)
    prof = prof[(prof["n_hitters"] >= 5) & (prof["n_pitchers"] >= 5)].reset_index()

    hs = pd.read_csv(FEAT / "hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    # 시즌 중 팀을 옮긴 선수의 합산 행(팀 코드에 '/'가 든 행)은 팀 합계에서 뺀다.
    hs = hs[~hs["team"].astype(str).str.contains("/") & (hs["PA"] > 0)]
    cols = ["PA", "n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "n_double", "n_triple", "n_hr", "sb", "cs", "n_sh"]
    t = hs.groupby(key)[cols].sum()
    off = pd.DataFrame({"K_rate": t["n_so"] / t["PA"], "BB_rate": (t["n_ubb"] + t["n_ibb"] + t["n_hbp"]) / t["PA"],
                        "HR_rate": t["n_hr"] / t["PA"], "XBH_rate": (t["n_double"] + t["n_triple"]) / t["PA"],
                        "1B_rate": t["n_single"] / t["PA"], "SB_att_per_on1": (t["sb"] + t["cs"]) / (t["n_single"] + t["n_ubb"] + t["n_ibb"] + t["n_hbp"]),
                        "SH_rate": t["n_sh"] / t["PA"]})
    # 리그·시즌 평균 대비 값(1 = 평균)으로 바꿔 리그 수준 차이를 지운다.
    rel = off.groupby(level=["league", "season"]).transform(lambda s: s / s.mean()).add_suffix("_rel")
    prof = prof.merge(off.join(rel).reset_index(), on=key, how="left")
    _, team_act = sim.actual_runs_per9()
    ka = team_act.rename("KBO_R_per_9").reset_index().assign(league="KBO")
    return prof.merge(ka, on=["league", "season", "team"], how="left"), hk, pk


def sim_team_runs(prof):
    """팀 합산 타석 결과(실제 비율)로 프로 수준 9이닝 기대 득점을 계산하고 리그·시즌 평균 대비로 둔다. 팀의 득점 방식 설명에 쓴다."""
    eng = sim.Engine(level="pro")
    hs = pd.read_csv(FEAT / "hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    out = []
    for _, r in prof.iterrows():
        g = hs[(hs["league"] == r["league"]) & (hs["season"] == r["season"]) & (hs["team"] == r["team"])]
        P, a, s = sim.season_rates(g)
        m, _, _ = sim.expected_runs(eng, np.repeat(P[None], 9, 0), np.full(9, a), np.full(9, s), n_games=3000)
        out.append(m)
    prof["sim_R_per_9"] = out
    prof["sim_R_rel"] = prof.groupby(["league", "season"])["sim_R_per_9"].transform(lambda s: s / s.mean())
    return prof


def school_profile(survey_probs, hk, pk):
    s = pd.read_csv(survey_probs)
    h = s[s["group"] == "hitter"][[f"prob_{k}" for k in range(hk)]].mean().to_numpy()
    p = s[s["group"] == "pitcher"][[f"prob_{k}" for k in range(pk)]].mean().to_numpy()
    return np.concatenate([h, p])


def run(cfg, survey_probs):
    OUT.mkdir(parents=True, exist_ok=True)
    prof, hk, pk = team_profiles()
    prof = sim_team_runs(prof)
    axes = [f"h{k}" for k in range(hk)] + [f"p{k}" for k in range(pk)]
    X = prof[axes].to_numpy()
    print(f"팀-시즌 {len(prof)}개 (KBO {(prof['league'] == 'KBO').sum()}, MLB {(prof['league'] == 'MLB').sum()}), 축 {len(axes)}개", flush=True)

    basis, pca_d = model_a.basis_table(X, cfg["seeds"], cfg["jobs"])
    basis.round(4).to_csv(OUT / "basis.csv", index=False)
    with parallel_config(backend="loky", inner_max_num_threads=1):
        res = model_a.evaluate(prof, axes, range(2, 7), pca_d, cfg)
    res.round(4).to_csv(OUT / "cluster_selection.csv", index=False)
    pick = model_a.choose(res)
    print(res.round(3).to_string(index=False))
    print("선택:", None if pick is None else pick[["space", "k", "gap", "boot_ARI", "season_ARI"]].to_dict(), flush=True)

    school = school_profile(survey_probs, hk, pk)
    pca2 = PCA(2, random_state=0).fit(X)
    prof[["map_x", "map_y"]] = pca2.transform(X)
    summary = {"n_team_seasons": int(len(prof)), "axes": axes, "pca_d": int(pca_d), "pick": None, "school_profile": dict(zip(axes, school.round(4)))}
    if pick is not None:
        node = model_a.fit_node(X, pick["space"], int(pick["k"]), pca_d, cfg["seeds"])
        prof["team_type"] = model_a.node_proba(node, X).argmax(1)
        school_p = model_a.node_proba(node, school[None])[0]
        summary["pick"] = {k: (v.item() if hasattr(v, "item") else v) for k, v in pick.to_dict().items()}
        summary["school_team_type_prob"] = school_p.round(4).tolist()
        summary["school_team_type"] = int(school_p.argmax())
        joblib.dump({"node": node, "axes": axes, "pca2": pca2}, OUT / "team_map.joblib")
    # 유형 수와 상관없이 최근접 프로 팀-시즌으로도 진단한다(유형 구성 공간의 유클리드 거리).
    d = np.sqrt(((X - school) ** 2).sum(1))
    nn = prof.iloc[np.argsort(d)[:N_NEIGHBORS]].assign(distance=np.sort(d)[:N_NEIGHBORS])
    nn.to_csv(OUT / "school_neighbors.csv", index=False, encoding="utf-8-sig")
    summary["distance_percentile_of_nearest"] = float((np.sort(d)[0] >= np.array([np.sort(np.sqrt(((X - x) ** 2).sum(1)))[1] for x in X])).mean())

    style = ["K_rate_rel", "BB_rate_rel", "1B_rate_rel", "XBH_rate_rel", "HR_rate_rel", "SB_att_per_on1_rel", "SH_rate_rel", "sim_R_rel"]
    summary["neighbors_style_mean"] = nn[style].mean().round(3).to_dict()
    summary["neighbors_KBO_R_per_9"] = None if nn["KBO_R_per_9"].isna().all() else float(nn["KBO_R_per_9"].mean())
    # 득점이 많은 프로 팀(리그·시즌 안 상위 25%)의 유형 구성과 비교해 우리 팀에 적은 유형을 찾는다.
    top = prof[prof.groupby(["league", "season"])["sim_R_rel"].rank(pct=True) >= 0.75]
    gap = pd.DataFrame({"axis": axes, "school": school, "pro_mean": X.mean(0), "pro_sd": X.std(0), "top_scoring_mean": top[axes].mean().to_numpy(),
                        "neighbors_mean": nn[axes].mean().to_numpy()})
    gap["z_vs_pro"] = (gap["school"] - gap["pro_mean"]) / gap["pro_sd"]
    gap["name"] = H_NAMES + P_NAMES
    gap.round(4).to_csv(OUT / "school_composition_gap.csv", index=False, encoding="utf-8-sig")
    # 득점 상위 팀과의 비교는 공격 기준이므로 타자 유형에만 적용한다.
    hit = gap["axis"].str.startswith("h")
    summary["short_types"] = gap.loc[hit & (gap["z_vs_pro"] <= -1) & (gap["top_scoring_mean"] > gap["school"]), "name"].tolist()
    if pick is not None:
        cl = prof.groupby("team_type")[axes + style].mean().round(3)
        cl["n"] = prof.groupby("team_type").size()
        cl["KBO_share"] = prof.groupby("team_type")["league"].apply(lambda x: (x == "KBO").mean()).round(3)
        cl.to_csv(OUT / "team_type_profile.csv", encoding="utf-8-sig")
    corr = prof[axes + ["sim_R_rel"]].corr()["sim_R_rel"].drop("sim_R_rel").round(3)
    summary["corr_type_share_vs_runs"] = dict(zip(H_NAMES + P_NAMES, corr.tolist()))
    prof.round(4).to_csv(OUT / "team_profiles.csv", index=False, encoding="utf-8-sig")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=float))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--survey", default=str(MODEL / "school_type_probs_example.csv"))
    r.add_argument("--seeds", type=int, default=3)
    r.add_argument("--boot", type=int, default=50)
    r.add_argument("--null", type=int, default=3)
    r.add_argument("--jobs", type=int, default=os.cpu_count())
    a = ap.parse_args()
    cfg = {"seeds": list(range(a.seeds)), "n_boot": a.boot, "n_null": a.null, "jobs": a.jobs}
    run(cfg, a.survey)


if __name__ == "__main__":
    main()
