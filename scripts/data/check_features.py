"""정리된 피처 표(data/processed/features/)를 검증한다. docs/features.md의 '검증' 절에 결과를 적는다.

  1. 합계 대조: 플레이 기록에서 센 선수-시즌 합계와 기록실·Lahman 합계
  2. 투구 지표의 리그 평균
  3. 파크팩터: 연도 간 예측력(단일 시즌 대 3년 축소), 경기 단위 안타 파크팩터와 타석 단위 값의 일치
  4. 보정의 효과: 팀을 옮긴 선수의 연도 간 상관, 홈·원정 분할 비율과 파크팩터
  5. 지수의 타석 가중 평균

검증에는 저장소에 든 표만 쓴다(MLB 원본 불필요). 결과는 results/feature_checks/에 저장한다.

사용법 (저장소 루트에서)
  python scripts/data/check_features.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_features import H_PITCH, H_SEASON, P_PITCH, P_SEASON, shrink  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "data/processed/features"
OUT = ROOT / "results/feature_checks"
EVENTS = ["single", "double", "triple", "hr", "ubb", "ibb", "hbp", "so"]


def load():
    h = pd.read_csv(F / "hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    p = pd.read_csv(F / "pitcher_season.csv", dtype={"player_id": str}, low_memory=False)
    pf = pd.read_csv(F / "park_factors.csv")
    return h, p, pf


def check_totals(h):
    """플레이 기록 합계(_check)와 시즌 기록(KBO 기록실, Lahman)을 리그·시즌·사건별로, 그리고 선수 단위로 대조한다."""
    c = pd.read_csv(F / "_check_batter_pbp_totals.csv", dtype={"batter": str}).rename(columns={"batter": "player_id"})
    seasons = c[["league", "season"]].drop_duplicates()
    s = h.merge(seasons, on=["league", "season"])[["league", "season", "player_id", "PA"] + [f"n_{e}" for e in EVENTS]]
    s = s.rename(columns={f"n_{e}": e for e in EVENTS})
    m = s.merge(c, on=["league", "season", "player_id"], how="outer", suffixes=("_rec", "_pbp"), indicator=True)
    rows = []
    for (lg, se), g in m.groupby(["league", "season"]):
        for e in EVENTS + ["PA"]:
            a, b = g[f"{e}_rec"].sum(), g[f"{e}_pbp"].sum()
            rows.append({"league": lg, "season": se, "event": e, "records": a, "pbp": b, "diff_pct": 100 * (b - a) / a if a else np.nan})
    league = pd.DataFrame(rows)
    both = m[m["_merge"] == "both"]
    mis = []
    for e in EVENTS + ["PA"]:
        d = (both[f"{e}_pbp"] - both[f"{e}_rec"]).abs()
        mis.append({"event": e, "players": len(both), "exact": (d == 0).mean(), "within_1": (d <= 1).mean(), "max_abs_diff": d.max()})
    only = m.groupby(["league", "_merge"], observed=True).agg(n=("player_id", "size"), pa_rec=("PA_rec", "sum"), pa_pbp=("PA_pbp", "sum"))
    return league, pd.DataFrame(mis), only.reset_index()


def check_pitch_means(h):
    """투구 지표의 리그·시즌 평균. 모든 타자(규정 미달 포함)를 투구 기록 타석 수로 가중한다. 규정 타자 단순 평균도 함께 둔다."""
    cols = ["pitches_pa", "swing", "whiff", "foul_swing", "called_take", "first_swing", "three_ball"]
    rows = []
    for (lg, se), g in h[h["pa_pbp"].notna()].groupby(["league", "season"]):
        w = g["pa_pbp"]
        r = {"league": lg, "season": se}
        for c in cols:
            r[c] = np.average(g[c], weights=w)
        r["swstr"] = r["swing"] * r["whiff"]
        r["contact"] = 1 - r["whiff"]
        q = g[g["qualified"]]
        r["whiff_qualified_mean"] = q["whiff"].mean()
        r["swing_qualified_mean"] = q["swing"].mean()
        rows.append(r)
    return pd.DataFrame(rows)


def check_parks(pf):
    """연도 간 예측력: s+1 시즌의 단일 시즌 로그 비율을 (a) s 시즌 단일 시즌 원값, (b) s-1 시즌 중심 3년 축소값(창이 s+1과 겹치지 않음)으로
    예측할 때의 상관. 3년 창이 겹치면 상관이 기계적으로 높아지므로 겹치지 않는 창으로 비교한다. 현재 표의 축소값과,
    고친 축소 함수(build_features.shrink)를 같은 원값에 다시 적용한 값을 함께 본다."""
    pf = pf[pf["games"] >= 20].copy()
    raw = pf[["level", "window", "league", "season", "park", "event", "home_teams", "games", "c_home", "n_home", "c_road", "n_road", "ratio"]]
    fixed = pd.concat([shrink(g) for _, g in raw.groupby(["level", "window"])], ignore_index=True)
    pf = pf.merge(fixed[["level", "window", "league", "season", "park", "event", "pf", "B"]],
                  on=["level", "window", "league", "season", "park", "event"], suffixes=("", "_fixed"))
    key = ["level", "league", "park", "event"]
    one = pf[pf["window"] == "single"][key + ["season", "log_r"]]
    three = pf[pf["window"] == "three_year"][key + ["season", "pf", "pf_fixed", "B", "B_fixed"]]
    rows = []
    for (lvl, lg, ev), g1 in one.groupby(["level", "league", "event"]):
        t = g1.rename(columns={"log_r": "target"}).assign(season=lambda d: d["season"] - 1)
        a = t.merge(g1, on=key + ["season"])
        b = t.assign(season=t["season"] - 1).merge(three, on=key + ["season"])
        rows.append({"level": lvl, "league": lg, "event": ev, "pairs": len(a),
                     "r_single_prev": a["target"].corr(a["log_r"]),
                     "r_3yr_shrunk_current": b["target"].corr(np.log(b["pf"])) if b["pf"].std() > 0 else np.nan,
                     "r_3yr_shrunk_fixed": b["target"].corr(np.log(b["pf_fixed"])) if b["pf_fixed"].std() > 0 else np.nan,
                     "sd_log_pf_current": np.log(three[(three.level == lvl) & (three.league == lg) & (three.event == ev)]["pf"]).std(),
                     "sd_log_pf_fixed": np.log(three[(three.level == lvl) & (three.league == lg) & (three.event == ev)]["pf_fixed"]).std(),
                     "B_median_current": three[(three.level == lvl) & (three.league == lg) & (three.event == ev)]["B"].median(),
                     "B_median_fixed": three[(three.level == lvl) & (three.league == lg) & (three.event == ev)]["B_fixed"].median()})
    yty = pd.DataFrame(rows)

    # 경기 단위 안타(H) 비율과 타석 단위 안타 네 종류 합의 비율을 같은 구장·시즌에서 비교한다(KBO 2023~).
    pa = pf[(pf["level"] == "pa") & (pf["league"] == "KBO") & pf["event"].isin(["single", "double", "triple", "hr"])]
    pa_h = pa.groupby(["window", "season", "park"]).agg(c_home=("c_home", "sum"), n_home=("n_home", "first"),
                                                         c_road=("c_road", "sum"), n_road=("n_road", "first")).reset_index()
    pa_h["log_r_pa"] = np.log((pa_h["c_home"] / pa_h["n_home"]) / (pa_h["c_road"] / pa_h["n_road"]))
    gm = pf[(pf["level"] == "game") & (pf["event"] == "H")][["window", "season", "park", "log_r", "pf", "pf_fixed"]]
    hm = pa_h.merge(gm, on=["window", "season", "park"])
    hit_agree = hm.groupby("window").apply(lambda d: pd.Series({"parks": len(d), "r_log_ratio": d["log_r_pa"].corr(d["log_r"]),
                                                                "mean_abs_diff": (d["log_r_pa"] - d["log_r"]).abs().mean()}),
                                           include_groups=False).reset_index()
    examples = three[(three["level"] == "pa") & (three["event"] == "hr") & (three["season"] == 2024)].sort_values("pf_fixed")
    return yty, hit_agree, pd.concat([examples.head(3), examples.tail(3)]), fixed


def check_movers(h):
    """팀을 옮긴 타자(한 시즌 한 팀만 뛰고 다음 시즌 다른 팀)의 연도 간 비율 상관을 보정 전후로 비교한다. 규정 타자만 쓴다."""
    q = h[h["qualified"] & ~h["team"].astype(str).str.contains("/")][["league", "season", "player_id", "team"] +
                                                                    [f"raw_{e}" for e in ["hr", "single", "double", "so", "ubb"]] +
                                                                    ["hr", "single", "double", "so", "ubb"]]
    nxt = q.assign(season=q["season"] - 1)
    pair = q.merge(nxt, on=["league", "season", "player_id"], suffixes=("", "_next"))
    pair["moved"] = pair["team"] != pair["team_next"]
    rows = []
    for (lg, mv), g in pair.groupby(["league", "moved"]):
        for e in ["hr", "single", "double", "so", "ubb"]:
            rows.append({"league": lg, "moved": mv, "event": e, "pairs": len(g),
                         "r_raw": g[f"raw_{e}"].corr(g[f"raw_{e}_next"]), "r_adjusted": g[e].corr(g[f"{e}_next"])})
    return pd.DataFrame(rows)


def check_home_road(h, pf_fixed):
    """한 팀만 뛴 타자의 홈·원정 타석을 팀-시즌으로 합쳐 log(홈 비율 / 원정 비율)을 구하고, 홈구장 파크팩터와 비교한다.
    파크팩터가 구장 효과를 잡는다면 log(pf)와 상관이 있고, log(홈/원정)에서 log(pf)를 빼면 팀 간 흩어짐이 줄어야 한다.
    원정 구장들의 평균 파크팩터는 리그 평균(1)으로 근사한다."""
    hr = pd.read_csv(F / "_check_batter_home_road.csv", dtype={"batter": str}).rename(columns={"batter": "player_id"})
    one = h[~h["team"].astype(str).str.contains("/")][["league", "season", "player_id", "team"]]
    hr = hr.merge(one, on=["league", "season", "player_id"])
    t = hr.groupby(["league", "season", "team", "is_home_bat"])[["hr", "single", "double", "so", "ubb", "PA"]].sum().reset_index()
    pf = pf_fixed[(pf_fixed["level"] == "pa") & (pf_fixed["window"] == "three_year") & (pf_fixed["games"] >= 20)].copy()
    pf["team"] = pf["home_teams"].str.split("/")
    pf = pf.explode("team")
    # 한 팀이 여러 구장을 홈으로 쓴 시즌은 경기가 가장 많은 구장을 홈구장으로 본다.
    main = pf.sort_values("games").groupby(["league", "season", "team", "event"]).tail(1)
    rows = []
    for e in ["hr", "single", "double", "so", "ubb"]:
        home = t[t["is_home_bat"] == 1].set_index(["league", "season", "team"])
        road = t[t["is_home_bat"] == 0].set_index(["league", "season", "team"])
        lr = np.log((home[e] / home["PA"]) / (road[e] / road["PA"])).rename("log_hr").reset_index()
        cur = pd.read_csv(F / "park_factors.csv")
        cur = cur[(cur["level"] == "pa") & (cur["window"] == "three_year") & (cur["event"] == e) & (cur["games"] >= 20)].copy()
        cur["team"] = cur["home_teams"].str.split("/")
        cur = cur.explode("team").sort_values("games").groupby(["league", "season", "team"]).tail(1)
        m = lr.merge(main[main["event"] == e][["league", "season", "team", "pf"]], on=["league", "season", "team"])
        m = m.merge(cur[["league", "season", "team", "pf"]], on=["league", "season", "team"], suffixes=("_fixed", "_current"))
        for lg, g in m.groupby("league"):
            g = g.replace([np.inf, -np.inf], np.nan).dropna()
            rows.append({"league": lg, "event": e, "team_seasons": len(g),
                         "sd_log_home_road": g["log_hr"].std(),
                         "sd_after_current_pf": (g["log_hr"] - np.log(g["pf_current"])).std(),
                         "sd_after_fixed_pf": (g["log_hr"] - np.log(g["pf_fixed"])).std(),
                         "r_with_fixed_pf": g["log_hr"].corr(np.log(g["pf_fixed"]))})
    return pd.DataFrame(rows)


def check_index(h, p):
    rows = []
    for df, feats, size, grp in [(h, H_SEASON + H_PITCH, "PA", "hitter"), (p, P_SEASON + P_PITCH, "TBF", "pitcher")]:
        for c in feats:
            ok = df[f"{c}_idx"].notna() & np.isfinite(df[f"{c}_idx"])
            g = df[ok].groupby(["league", "season"])
            m = g.apply(lambda d: np.average(d[f"{c}_idx"], weights=d[size]) if d[size].sum() > 0 else np.nan, include_groups=False)
            rows.append({"group": grp, "feature": c, "league_seasons": m.notna().sum(), "min_mean": m.min(), "max_mean": m.max(),
                         "n_inf": int((~np.isfinite(df[f"{c}_idx"].dropna())).sum())})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 220)
    h, p, pf = load()

    league, mis, only = check_totals(h)
    league.to_csv(OUT / "1_totals_league.csv", index=False, encoding="utf-8-sig")
    mis.to_csv(OUT / "1_totals_player.csv", index=False, encoding="utf-8-sig")
    only.to_csv(OUT / "1_totals_unmatched.csv", index=False, encoding="utf-8-sig")
    print("1. 합계 대조: 리그·시즌별 차이(%) 절댓값 최대\n", league.assign(a=league["diff_pct"].abs()).pivot_table(
        index="event", columns="league", values="a", aggfunc="max").round(2), "\n", mis.round(3).to_string(index=False), "\n", only, "\n")

    pm = check_pitch_means(h)
    pm.round(4).to_csv(OUT / "2_pitch_means.csv", index=False, encoding="utf-8-sig")
    print("2. 투구 지표 리그 평균\n", pm.round(3).to_string(index=False), "\n")

    yty, hit_agree, ex, fixed = check_parks(pf)
    yty.round(3).to_csv(OUT / "3_park_year_to_year.csv", index=False, encoding="utf-8-sig")
    hit_agree.round(3).to_csv(OUT / "3_park_hit_game_vs_pa.csv", index=False, encoding="utf-8-sig")
    print("3. 파크팩터 연도 간 예측력\n", yty.round(3).to_string(index=False), "\n", hit_agree.round(3), "\n",
          ex[["league", "park", "pf", "pf_fixed", "B", "B_fixed"]].round(3), "\n")

    mv = check_movers(h)
    mv.round(3).to_csv(OUT / "4_movers.csv", index=False, encoding="utf-8-sig")
    hrd = check_home_road(h, fixed)
    hrd.round(4).to_csv(OUT / "4_home_road.csv", index=False, encoding="utf-8-sig")
    print("4. 팀 이동 선수 연도 간 상관\n", mv.round(3).to_string(index=False), "\n", hrd.round(3).to_string(index=False), "\n")

    ix = check_index(h, p)
    ix.round(3).to_csv(OUT / "5_index_means.csv", index=False, encoding="utf-8-sig")
    print("5. 지수 가중 평균\n", ix.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
