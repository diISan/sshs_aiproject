"""프로 선수-시즌 피처 표를 만들고 모든 피처에 파크팩터와 리그, 시즌 대비 보정을 적용한다.

출력 (data/processed/features/)
  park_factors.csv   리그, 시즌, 구장, 사건별 파크팩터
  team_factors.csv   팀-시즌별 기대 파크 효과
  hitter_season.csv  타자-시즌 피처 (시즌 합계 층과 플레이, 투구 층)
  pitcher_season.csv 투수-시즌 피처

사용법 (저장소 루트에서)
  python scripts/data/build_features.py
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data"
OUT = D / "processed/features"
KBO_SEASONS = range(2010, 2027)
KBO_PBP_SEASONS = range(2023, 2027)
MLB_SEASONS = range(2015, 2026)
MIN_PA, MIN_TBF = 200, 150

# Retrosheet 투구 문자를 볼, 루킹, 헛스윙, 파울, 인플레이, 번트로 나누며, 파울팁은 배트에 맞은 공이라 파울로 센다.
BALL, CALLED, WHIFF, FOUL, INPLAY, BUNT = set("BIPVH"), set("CKA"), set("SQ"), set("FRT"), set("XY"), set("LMO")
PITCH = BALL | CALLED | WHIFF | FOUL | INPLAY | BUNT


def parse_pitches(seq):
    """투구 문자열 하나를 볼카운트를 따라가며 타석 단위 집계(스윙, 헛스윙, 3볼 도달 등)로 바꾼다."""
    n = sw = wh = fo = ca = bu = 0
    first_swing = first_strike = 0
    balls = strikes = 0
    reach3b = reach2s = 0
    p2s = f2s = 0
    for ch in str(seq) if isinstance(seq, str) else "":
        if ch not in PITCH:
            continue
        if n == 0:
            first_swing = int(ch in WHIFF | FOUL | INPLAY)
            first_strike = int(ch not in BALL)
        n += 1
        if strikes == 2:
            p2s += 1
            f2s += ch in FOUL
        if ch in BALL:
            balls += 1
        elif ch in CALLED or ch in WHIFF:
            strikes += 1
        elif ch in FOUL or ch in BUNT:
            strikes = min(2, strikes + 1) if ch in FOUL else strikes + 1
        sw += ch in WHIFF | FOUL | INPLAY
        wh += ch in WHIFF
        fo += ch in FOUL
        ca += ch in CALLED
        bu += ch in BUNT
        reach3b |= balls >= 3
        reach2s |= strikes >= 2
    return (n, sw, wh, fo, ca, bu, first_swing, first_strike, int(reach3b), int(reach2s), p2s, f2s)


PITCH_COLS = ["n_pitch", "n_swing", "n_whiff", "n_foul", "n_called", "n_bunt_pitch", "first_swing",
              "first_strike", "reach3b", "reach2s", "pitches_2s", "fouls_2s"]


def add_pitch_counts(pa):
    """같은 투구 문자열은 한 번만 해석해 타석 표에 투구 집계 열을 붙인다(문자열 종류가 타석 수보다 훨씬 적어 빠르다)."""
    pa = pa.assign(pitches=pa["pitches"].fillna("").astype(str))
    uniq = pd.Series(pa["pitches"].unique())
    table = pd.DataFrame(uniq.map(parse_pitches).tolist(), columns=PITCH_COLS)
    table["pitches"] = uniq.values
    return pa.merge(table, on="pitches", how="left")


def state(b1, b2, b3):
    """세 베이스의 주자 유무를 '1_3' 꼴 문자열로 바꾼다."""
    return np.where(pd.notna(b1), "1", "_") + np.where(pd.notna(b2), "2", "_") + np.where(pd.notna(b3), "3", "_")


def load_kbo_pa():
    """KBO 플레이 기록을 MLB와 같은 열 이름의 타석 단위 표로 만든다."""
    games = pd.read_csv(D / "processed/kbo/kbo_gamelogs_2010_2026.csv")
    games = games[games["status"] == "정상경기"]
    park = games.set_index("g_id")["park"]
    rows = []
    for s in KBO_PBP_SEASONS:
        e = pd.read_csv(D / f"processed/kbo/pbp/kbo_events_{s}.csv", dtype={"batter": str, "pitcher": str, "on_1b": str, "on_2b": str, "on_3b": str})
        e = e[e["is_pa"] == 1].copy()
        e["season"] = s
        rows.append(e)
    e = pd.concat(rows, ignore_index=True)
    cd = e["event_cd"]
    out = pd.DataFrame({
        "league": "KBO", "season": e["season"], "gid": e["g_id"], "park": e["g_id"].map(park),
        "bat_team": np.where(e["bat_home"] == 1, e["home_team"], e["away_team"]),
        "pit_team": np.where(e["bat_home"] == 1, e["away_team"], e["home_team"]),
        "is_home_bat": e["bat_home"].astype(int),
        "batter": e["batter"], "pitcher": e["pitcher"], "pitches": e["pitches"],
        "single": (cd == "S").astype(int), "double": (cd == "D").astype(int), "triple": (cd == "T").astype(int),
        "hr": (cd == "HR").astype(int), "ubb": (cd == "W").astype(int), "ibb": (cd == "IW").astype(int),
        "hbp": (cd == "HP").astype(int), "so": (cd == "K").astype(int), "sh": (cd == "SH").astype(int),
        "sf": (cd == "SF").astype(int), "gdp": (cd == "DP").astype(int),
        "outs_pre": e["outs_when_up"], "state_pre": e["base_state"], "state_post": e["post_base_state"],
        "runs": e["runs_scored"], "r1": e["on_1b"], "r2": e["on_2b"],
    })
    return out


def load_mlb_pa():
    """Retrosheet 플레이 기록을 타석 단위 표로 만들고 선수 번호를 Lahman 번호로 바꾼다."""
    # People 표에는 같은 retroID가 두 번 나오는 행이 몇 개 있어 첫 행만 쓴다.
    people = pd.read_csv(D / "raw/pro/mlb/lahman/People.csv", usecols=["playerID", "retroID"]).dropna().drop_duplicates("retroID")
    r2l = people.set_index("retroID")["playerID"]
    cols = ["gid", "batter", "pitcher", "batteam", "pitteam", "vis_home", "site", "pa", "single", "double", "triple", "hr",
            "walk", "iw", "hbp", "k", "sh", "sf", "gdp", "ground", "fly", "line", "bunt", "pitches", "outs_pre",
            "br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "runs", "gametype"]
    rows = []
    for s in MLB_SEASONS:
        p = pd.read_csv(D / f"raw/pro/mlb/retrosheet/csv/{s}/{s}plays.csv", usecols=cols, low_memory=False)
        p = p[(p["gametype"] == "regular") & (p["pa"] == 1)].copy()
        p["season"] = s
        rows.append(p)
    p = pd.concat(rows, ignore_index=True)
    out = pd.DataFrame({
        "league": "MLB", "season": p["season"], "gid": p["gid"], "park": p["site"],
        "bat_team": p["batteam"], "pit_team": p["pitteam"], "is_home_bat": p["vis_home"].astype(int),
        "batter": p["batter"].map(r2l), "pitcher": p["pitcher"].map(r2l), "pitches": p["pitches"],
        "single": p["single"], "double": p["double"], "triple": p["triple"], "hr": p["hr"],
        "ubb": p["walk"] - p["iw"], "ibb": p["iw"], "hbp": p["hbp"], "so": p["k"], "sh": p["sh"], "sf": p["sf"],
        "gdp": p["gdp"], "ground": p["ground"], "fly": p["fly"], "line": p["line"],
        "outs_pre": p["outs_pre"], "state_pre": state(p["br1_pre"], p["br2_pre"], p["br3_pre"]),
        "state_post": state(p["br1_post"], p["br2_post"], p["br3_post"]),
        "runs": p["runs"], "r1": p["br1_pre"].map(r2l), "r2": p["br2_pre"].map(r2l),
    })
    return out


# 파크팩터는 구장에서 열린 경기의 사건률을 같은 팀들의 다른 구장 경기 사건률로 나눈 값이며, 3년을 묶어 세고 경험적 베이즈로 축소한다.
PA_EVENTS = ["single", "double", "triple", "hr", "so", "ubb", "hbp", "runs"]
GAME_EVENTS = ["R", "H", "BB"]


def park_counts_pa(pa):
    """타석 표를 경기 단위로 합쳐 구장, 홈팀, 원정팀과 사건 수를 붙인다."""
    pa = pa.assign(n=1)
    games = pa.groupby(["league", "season", "gid"]).agg(park=("park", "first")).reset_index()
    home_team = pa[pa["is_home_bat"] == 1].groupby("gid")["bat_team"].first()
    away_team = pa[pa["is_home_bat"] == 0].groupby("gid")["bat_team"].first()
    games["home"], games["away"] = games["gid"].map(home_team), games["gid"].map(away_team)
    by_game = pa.groupby("gid")[PA_EVENTS + ["n"]].sum()
    return games.join(by_game, on="gid")


def park_counts_games(games):
    """KBO 경기 기록(득점, 안타, 볼넷만 있음)을 같은 경기 단위 꼴로 바꾼다."""
    g = games.copy()
    for ev in GAME_EVENTS:
        g[ev] = g[f"away_{ev}"] + g[f"home_{ev}"]
    g["n"] = 2
    return g.rename(columns={"g_id": "gid", "home_team": "home", "away_team": "away"})[["league", "season", "gid", "park", "home", "away", "n"] + GAME_EVENTS]


def park_factors(g, events, window):
    """구장, 시즌, 사건마다 홈 경기 사건률과 원정 비교 사건률의 비를 구한다(window=1이면 앞뒤 한 시즌을 묶는다)."""
    rows = []
    hosts = g.groupby(["league", "season", "park"])["home"].agg(lambda s: set(s)).reset_index()
    for _, h in hosts.iterrows():
        lg, s, P, teams = h["league"], h["season"], h["park"], h["home"]
        w = g[(g["league"] == lg) & g["season"].between(s - window, s + window)]
        at_p = w[w["park"] == P]
        # 묶는 시즌 동안 같은 구장을 홈으로 쓴 팀만 원정 비교에 넣는다.
        hosts_w = set(at_p["home"])
        road = w[(w["park"] != P) & (w["home"].isin(hosts_w) | w["away"].isin(hosts_w))]
        for ev in events:
            rows.append({"league": lg, "season": s, "park": P, "event": ev, "home_teams": "/".join(sorted(teams)),
                         "games": len(g[(g["league"] == lg) & (g["season"] == s) & (g["park"] == P)]),
                         "c_home": at_p[ev].sum(), "n_home": at_p["n"].sum(), "c_road": road[ev].sum(), "n_road": road["n"].sum()})
    pf = pd.DataFrame(rows)
    pf["ratio"] = (pf["c_home"] / pf["n_home"]) / (pf["c_road"] / pf["n_road"])
    return pf


MIN_PARK_GAMES = 20


def shrink(pf):
    """로그 비율을 표집 분산과 구장 간 분산의 비로 1 쪽으로 축소한다(적률 추정).

    두 분산을 같은 홈 표본 가중치로 평균하는 이유는, 가중치 없이 평균하면 한두 경기만 열린 특별 구장 때문에 구장 간 분산이 0이 되기 때문이다(11/25 수정).
    """
    pf = pf.copy()
    pf["log_r"] = np.log(pf["ratio"].clip(lower=1e-3))
    pf["v"] = 1 / pf["c_home"].clip(lower=1) + 1 / pf["c_road"].clip(lower=1)
    out = []
    for (lg, ev), g in pf.groupby(["league", "event"]):
        e = g[g["games"] >= MIN_PARK_GAMES]
        w = e["n_home"]
        mu = np.average(e["log_r"], weights=w)
        tau2 = max(0.0, np.average((e["log_r"] - mu) ** 2, weights=w) - np.average(e["v"], weights=w))
        g = g.assign(tau2=tau2, B=tau2 / (tau2 + g["v"]))
        g["pf"] = np.exp(g["B"] * g["log_r"])
        out.append(g)
    pf = pd.concat(out)
    # 리그, 시즌, 사건마다 홈 표본 가중 평균이 1이 되게 맞춘다.
    pf["pf"] /= pf.groupby(["league", "season", "event"]).apply(lambda g: np.average(g["pf"], weights=g["n_home"]), include_groups=False).reindex(
        pd.MultiIndex.from_frame(pf[["league", "season", "event"]])).to_numpy()
    return pf


def team_factors(g, pf):
    """팀-시즌의 기대 파크 효과: 그 팀이 경기를 치른 구장들의 파크팩터를 경기 수로 가중 평균한다(홈, 원정 모두)."""
    long = pd.concat([g[["league", "season", "park", "home"]].rename(columns={"home": "team"}),
                      g[["league", "season", "park", "away"]].rename(columns={"away": "team"})])
    share = long.groupby(["league", "season", "team", "park"]).size().rename("games").reset_index()
    m = share.merge(pf[["league", "season", "park", "event", "pf"]], on=["league", "season", "park"])
    return m.groupby(["league", "season", "team", "event"]).apply(lambda x: np.average(x["pf"], weights=x["games"]), include_groups=False).rename("tf").reset_index()


def kbo_name_to_code():
    """KBO 기록실의 팀 이름을 경기 기록의 팀 코드로 바꾸는 표를 만든다."""
    g = pd.read_csv(D / "processed/kbo/kbo_gamelogs_2010_2026.csv")
    m = pd.concat([g[["season", "home_name", "home_team"]].set_axis(["season", "name", "code"], axis=1),
                   g[["season", "away_name", "away_team"]].set_axis(["season", "name", "code"], axis=1)]).drop_duplicates()
    return m.set_index(["season", "name"])["code"]


def kbo_hitters():
    """KBO 기록실 타자 시즌 기록을 공통 열 이름의 표로 바꾼다."""
    h = pd.read_csv(D / "processed/kbo/kbo_hitter_season_2010_2026.csv", dtype={"player_id": str})
    code = kbo_name_to_code()
    h["team_code"] = [code.get((s, t), t) for s, t in zip(h["season"], h["team"])]
    for c in ["BB", "IBB", "HBP", "SO", "GDP", "SAC", "SF", "SB", "CS", "OOB", "PKO"]:
        h[c] = h[c].fillna(np.nan if c in ("BB", "IBB", "HBP", "SO", "GDP") else 0)
    t = pd.DataFrame({"league": "KBO", "season": h["season"], "player_id": h["player_id"], "name": h["name"], "team": h["team_code"],
                      "PA": h["PA"], "AB": h["AB"], "H": h["H"], "double": h["2B"], "triple": h["3B"], "hr": h["HR"],
                      "ubb": h["BB"] - h["IBB"].fillna(0), "ibb": h["IBB"], "hbp": h["HBP"], "so": h["SO"], "sh": h["SAC"], "sf": h["SF"],
                      "gdp": h["GDP"], "sb": h["SB"], "cs": h["CS"], "oob": h["OOB"], "pko": h["PKO"]})
    t["single"] = t["H"] - t["double"] - t["triple"] - t["hr"]
    return t


def mlb_hitters():
    """Lahman 타자 시즌 기록을 공통 열 이름의 표로 바꾼다."""
    b = pd.read_csv(D / "raw/pro/mlb/lahman/Batting.csv")
    b = b[b["yearID"].isin(MLB_SEASONS)]
    teams = pd.read_csv(D / "raw/pro/mlb/lahman/Teams.csv", usecols=["yearID", "teamID", "teamIDretro"])
    b = b.merge(teams, on=["yearID", "teamID"], how="left")
    people = pd.read_csv(D / "raw/pro/mlb/lahman/People.csv", usecols=["playerID", "nameFirst", "nameLast"])
    b = b.merge(people, on="playerID", how="left")
    b["PA"] = b["AB"] + b["BB"] + b["HBP"] + b["SH"] + b["SF"]
    t = pd.DataFrame({"league": "MLB", "season": b["yearID"], "player_id": b["playerID"],
                      "name": b["nameFirst"].fillna("") + " " + b["nameLast"].fillna(""), "team": b["teamIDretro"],
                      "PA": b["PA"], "AB": b["AB"], "H": b["H"], "double": b["2B"], "triple": b["3B"], "hr": b["HR"],
                      "ubb": b["BB"] - b["IBB"], "ibb": b["IBB"], "hbp": b["HBP"], "so": b["SO"], "sh": b["SH"], "sf": b["SF"],
                      "gdp": b["GIDP"], "sb": b["SB"], "cs": b["CS"], "oob": np.nan, "pko": np.nan})
    t["single"] = t["H"] - t["double"] - t["triple"] - t["hr"]
    return t


def kbo_pitchers():
    """KBO 기록실 투수 기록에 수비 기록의 선발 등판 수를 붙여 공통 열 이름의 표로 바꾼다."""
    p = pd.read_csv(D / "processed/kbo/kbo_pitcher_season_2010_2026.csv", dtype={"player_id": str})
    d = pd.read_csv(D / "processed/kbo/kbo_defense_season_2010_2026.csv", dtype={"player_id": str})
    d = d[d["POS"] == "투수"].groupby(["player_id", "season", "team"], as_index=False)["GS"].sum()
    p = p.merge(d, on=["player_id", "season", "team"], how="left")
    code = kbo_name_to_code()
    p["team_code"] = [code.get((s, t), t) for s, t in zip(p["season"], p["team"])]
    t = pd.DataFrame({"league": "KBO", "season": p["season"], "player_id": p["player_id"], "name": p["name"], "team": p["team_code"],
                      "TBF": p["TBF"], "G": p["G"], "GS": p["GS"].fillna(0), "IPouts": p["ip_outs"], "H": p["H"],
                      "double": p["2B"], "triple": p["3B"], "hr": p["HR"], "ubb": p["BB"] - p["IBB"].fillna(0), "ibb": p["IBB"],
                      "hbp": p["HBP"], "so": p["SO"], "sh": p["SAC"], "sf": p["SF"], "wp": p["WP"], "bk": p["BK"]})
    t["single"] = t["H"] - t["double"] - t["triple"] - t["hr"]
    return t.dropna(subset=["TBF"])


def mlb_pitchers(mlb_pa):
    """Lahman 투수 기록에 Retrosheet에서 센 피2루타, 피3루타를 붙여 공통 열 이름의 표로 바꾼다."""
    p = pd.read_csv(D / "raw/pro/mlb/lahman/Pitching.csv")
    p = p[p["yearID"].isin(MLB_SEASONS)]
    teams = pd.read_csv(D / "raw/pro/mlb/lahman/Teams.csv", usecols=["yearID", "teamID", "teamIDretro"])
    p = p.merge(teams, on=["yearID", "teamID"], how="left")
    people = pd.read_csv(D / "raw/pro/mlb/lahman/People.csv", usecols=["playerID", "nameFirst", "nameLast"])
    p = p.merge(people, on="playerID", how="left")
    # Lahman 투수 표에는 피2루타, 피3루타가 없어 Retrosheet 타석 기록에서 팀별로 센다.
    xb = mlb_pa.groupby(["season", "pitcher", "pit_team"])[["double", "triple"]].sum().reset_index()
    xb.columns = ["yearID", "playerID", "teamIDretro", "double", "triple"]
    p = p.merge(xb, on=["yearID", "playerID", "teamIDretro"], how="left")
    t = pd.DataFrame({"league": "MLB", "season": p["yearID"], "player_id": p["playerID"],
                      "name": p["nameFirst"].fillna("") + " " + p["nameLast"].fillna(""), "team": p["teamIDretro"],
                      "TBF": p["BFP"], "G": p["G"], "GS": p["GS"], "IPouts": p["IPouts"], "H": p["H"],
                      "double": p["double"].fillna(0), "triple": p["triple"].fillna(0), "hr": p["HR"],
                      "ubb": p["BB"] - p["IBB"], "ibb": p["IBB"], "hbp": p["HBP"], "so": p["SO"], "sh": p["SH"], "sf": p["SF"],
                      "wp": p["WP"], "bk": p["BK"]})
    t["single"] = t["H"] - t["double"] - t["triple"] - t["hr"]
    return t


# 사건마다 쓸 파크팩터이며, 플레이 기록이 없는 KBO 2010~2022는 경기 기록의 안타와 볼넷 파크팩터로 대신한다.
ADJ_PA = {"single": "single", "double": "double", "triple": "triple", "hr": "hr", "so": "so", "ubb": "ubb", "hbp": "hbp"}
ADJ_GAME = {"single": "H", "double": "H", "triple": "H", "hr": "H", "ubb": "BB"}


def player_factor(t, tf_pa, tf_game, size):
    """선수-시즌-팀 행마다 팀 파크 효과를 붙인 뒤 선수-시즌으로 합칠 때 타석(또는 상대 타자) 수로 가중한다."""
    t = t.copy()
    pa_keys = set(map(tuple, tf_pa[["league", "season"]].drop_duplicates().to_numpy()))
    for ev in ADJ_PA:
        f_pa = t.merge(tf_pa[tf_pa["event"] == ADJ_PA[ev]], on=["league", "season", "team"], how="left")["tf"].to_numpy()
        gev = ADJ_GAME.get(ev)
        f_g = (t.merge(tf_game[tf_game["event"] == gev], on=["league", "season", "team"], how="left")["tf"].to_numpy()
               if gev else np.ones(len(t)))
        use_pa = np.array([(lg, s) in pa_keys for lg, s in zip(t["league"], t["season"])])
        f = np.where(use_pa, f_pa, f_g)
        t[f"pf_{ev}"] = np.nan_to_num(f, nan=1.0)
    return t


def collapse(t, size, count_cols):
    """시즌 중 팀을 옮긴 선수의 팀별 행을 선수-시즌 한 줄로 합친다(파크 효과는 타석 가중 평균)."""
    pf_cols = [c for c in t if c.startswith("pf_")]
    w = t[size].clip(lower=1)
    tmp = t.assign(**{c: t[c] * w for c in pf_cols}, _w=w)
    agg = {c: "sum" for c in count_cols + pf_cols + ["_w"]}
    agg.update({"name": "first", "team": lambda s: "/".join(dict.fromkeys(s.dropna().astype(str)))})
    g = tmp.groupby(["league", "season", "player_id"], as_index=False).agg(agg)
    for c in pf_cols:
        g[c] /= g["_w"]
    return g.drop(columns="_w")


def shrink_rate(success, trials, prior_rate, n0=10):
    """작은 표본의 성공률을 리그 평균 n0회분으로 축소한다."""
    return (success + n0 * prior_rate) / (trials + n0)


def hitter_table(pa_all, tf_pa, tf_game):
    """타자-시즌 표를 만든다: 시즌 합계 층의 보정 비율과 플레이, 투구 층의 비율을 한 행에 붙인다."""
    t = pd.concat([kbo_hitters(), mlb_hitters()], ignore_index=True)
    counts = ["PA", "AB", "H", "single", "double", "triple", "hr", "ubb", "ibb", "hbp", "so", "sh", "sf", "gdp", "sb", "cs", "oob", "pko"]
    t = player_factor(t, tf_pa, tf_game, "PA")
    h = collapse(t, "PA", counts)
    # KBO 2019는 볼넷, 삼진 등이 원본에 없어 비워 둔다.
    miss = (h["league"] == "KBO") & (h["season"] == 2019)
    h.loc[miss, ["ubb", "ibb", "hbp", "so", "gdp"]] = np.nan

    # 사건 수를 파크 효과로 나눈 뒤 타석당 비율, BABIP, 도루 시도와 성공률을 계산한다.
    for ev in ADJ_PA:
        h[f"{ev}_adj"] = h[ev] / h[f"pf_{ev}"]
    f = pd.DataFrame(index=h.index)
    for ev in ["so", "ubb", "hbp", "single", "double", "triple", "hr"]:
        f[f"raw_{ev}"] = h[ev] / h["PA"]
        f[ev] = h[f"{ev}_adj"] / h["PA"]
    f["ibb"], f["sh"], f["sf"], f["gdp"] = h["ibb"] / h["PA"], h["sh"] / h["PA"], h["sf"] / h["PA"], h["gdp"] / h["PA"]
    hits_adj = h[["single_adj", "double_adj", "triple_adj"]].sum(1)
    bip = (h["AB"] - h["so_adj"].fillna(h["so"]) - h["hr_adj"] + h["sf"]).clip(lower=1)
    f["babip"] = hits_adj / bip
    on1 = (h["single_adj"] + h["ubb_adj"].fillna(0) + h["hbp"].fillna(0) + h["ibb"].fillna(0)).clip(lower=1)
    f["sb_att"] = (h["sb"] + h["cs"]) / on1
    lg_sb = h.groupby(["league", "season"])[["sb", "cs"]].transform("sum")
    f["sb_succ"] = shrink_rate(h["sb"], h["sb"] + h["cs"], lg_sb["sb"] / (lg_sb["sb"] + lg_sb["cs"]))
    f["oob"], f["pko"] = h["oob"] / h["PA"], h["pko"] / h["PA"]
    # 카운트 열은 같은 이름의 비율 열과 겹치지 않게 n_ 접두사를 붙여 남긴다.
    h = pd.concat([h.rename(columns={c: f"n_{c}" for c in f.columns if c in h.columns}), f], axis=1)

    # 플레이, 투구 층은 타석 표를 타자-시즌으로 합쳐 스윙, 헛스윙, 볼카운트 관련 비율을 계산한다.
    pa = pa_all
    g = pa.groupby(["league", "season", "batter"])
    s = g[["n_pitch", "n_swing", "n_whiff", "n_foul", "n_called", "n_bunt_pitch", "first_swing", "first_strike", "reach3b",
           "reach2s", "pitches_2s", "fouls_2s", "sh", "gdp", "gdp_opp", "ibb"]].sum()
    s["pa_pbp"] = g.size()
    if "ground" in pa:
        bb = g[["ground", "fly", "line"]].sum(min_count=1)
        s = s.join(bb)
    s = s.reset_index().rename(columns={"batter": "player_id", "sh": "sh_pbp", "gdp": "gdp_pbp", "ibb": "ibb_pbp"})
    pt = pd.DataFrame({"league": s["league"], "season": s["season"], "player_id": s["player_id"], "pa_pbp": s["pa_pbp"]})
    npa = (s["pa_pbp"] - s["ibb_pbp"]).clip(lower=1)
    pt["pitches_pa"] = s["n_pitch"] / npa
    pt["swing"] = s["n_swing"] / s["n_pitch"].clip(lower=1)
    pt["whiff"] = s["n_whiff"] / s["n_swing"].clip(lower=1)
    pt["foul_swing"] = s["n_foul"] / s["n_swing"].clip(lower=1)
    pt["called_take"] = s["n_called"] / (s["n_pitch"] - s["n_swing"] - s["n_bunt_pitch"]).clip(lower=1)
    pt["first_swing"] = s["first_swing"] / npa
    pt["first_strike_seen"] = s["first_strike"] / npa
    pt["three_ball"] = s["reach3b"] / npa
    pt["two_strike_foul"] = s["fouls_2s"] / s["pitches_2s"].clip(lower=1)
    pt["bunt_att"] = (s["n_bunt_pitch"] + s["sh_pbp"]) / npa
    lg_gdp = s.groupby(["league", "season"])[["gdp_pbp", "gdp_opp"]].transform("sum")
    pt["gdp_opp_rate"] = shrink_rate(s["gdp_pbp"], s["gdp_opp"], lg_gdp["gdp_pbp"] / lg_gdp["gdp_opp"])
    bip = s[["ground", "fly", "line"]].sum(1) if "ground" in s else None
    if bip is not None:
        for c in ["ground", "fly", "line"]:
            pt[f"{c}_bip"] = s[c] / bip.replace(0, np.nan)

    # 추가 진루는 주자 기준으로 단타 때 1루에서 3루 이상, 단타 때 2루에서 득점, 2루타 때 1루에서 득점한 비율이다.
    o1 = pa[(pa["single"] == 1) & (pa["state_pre"] == "1__")]
    o2 = pa[(pa["single"] == 1) & (pa["state_pre"] == "_2_")]
    o3 = pa[(pa["double"] == 1) & (pa["state_pre"] == "1__")]
    xbt = pd.concat([
        pd.DataFrame({"league": o1["league"], "season": o1["season"], "player_id": o1["r1"],
                      "extra": ((o1["runs"] >= 1) | (o1["state_post"].str[2] == "3")).astype(int)}),
        pd.DataFrame({"league": o2["league"], "season": o2["season"], "player_id": o2["r2"], "extra": (o2["runs"] >= 1).astype(int)}),
        pd.DataFrame({"league": o3["league"], "season": o3["season"], "player_id": o3["r1"], "extra": (o3["runs"] >= 1).astype(int)}),
    ]).dropna(subset=["player_id"])
    xb = xbt.groupby(["league", "season", "player_id"])["extra"].agg(["sum", "size"]).reset_index()
    lg = xb.groupby(["league", "season"])[["sum", "size"]].transform("sum")
    xb["xbt"] = shrink_rate(xb["sum"], xb["size"], lg["sum"] / lg["size"])
    xb["xbt_opp"] = xb["size"]
    pt = pt.merge(xb[["league", "season", "player_id", "xbt", "xbt_opp"]], on=["league", "season", "player_id"], how="left")
    pt["xbt"] = pt["xbt"].fillna(pt.groupby(["league", "season"])["xbt"].transform("median"))
    h["player_id"] = h["player_id"].astype(str)
    pt["player_id"] = pt["player_id"].astype(str)
    return h.merge(pt, on=["league", "season", "player_id"], how="left")


def pitcher_table(pa_all, tf_pa, tf_game):
    """투수-시즌 표를 만든다: 시즌 합계 층의 보정 비율과 플레이, 투구 층의 비율을 한 행에 붙인다."""
    mlb_pa = pa_all[pa_all["league"] == "MLB"]
    t = pd.concat([kbo_pitchers(), mlb_pitchers(mlb_pa)], ignore_index=True)
    counts = ["TBF", "G", "GS", "IPouts", "H", "single", "double", "triple", "hr", "ubb", "ibb", "hbp", "so", "sh", "sf", "wp", "bk"]
    t = player_factor(t, tf_pa, tf_game, "TBF")
    p = collapse(t, "TBF", counts)
    # 사건 수를 파크 효과로 나눈 뒤 상대 타자당 비율, BABIP, 등판당 이닝, 선발 비율을 계산한다.
    for ev in ADJ_PA:
        p[f"{ev}_adj"] = p[ev] / p[f"pf_{ev}"]
    f = pd.DataFrame(index=p.index)
    for ev in ["so", "ubb", "hbp", "single", "hr"]:
        f[f"raw_{ev}"] = p[ev] / p["TBF"]
        f[ev] = p[f"{ev}_adj"] / p["TBF"]
    f["xbh"] = (p["double_adj"] + p["triple_adj"]) / p["TBF"]
    f["ibb"], f["wp"], f["bk"] = p["ibb"] / p["TBF"], p["wp"] / p["TBF"], p["bk"] / p["TBF"]
    bip = (p["TBF"] - p["so_adj"] - p["ubb_adj"] - p["ibb"] - p["hbp"] - p["hr_adj"] - p["sh"].fillna(0)).clip(lower=1)
    f["babip"] = (p["single_adj"] + p["double_adj"] + p["triple_adj"]) / bip
    f["ip_per_g"] = p["IPouts"] / 3 / p["G"]
    f["gs_share"] = p["GS"] / p["G"]
    p = pd.concat([p.rename(columns={c: f"n_{c}" for c in f.columns if c in p.columns}), f], axis=1)

    # 플레이, 투구 층은 타석 표를 투수-시즌으로 합쳐 계산한다.
    pa = pa_all
    g = pa.groupby(["league", "season", "pitcher"])
    s = g[["n_pitch", "n_swing", "n_whiff", "n_foul", "n_called", "n_bunt_pitch", "first_strike", "reach3b", "reach2s",
           "so", "gdp", "gdp_opp", "ibb"]].sum()
    s["tbf_pbp"] = g.size()
    if "ground" in pa:
        s = s.join(g[["ground", "fly", "line"]].sum(min_count=1))
    s = s.reset_index().rename(columns={"pitcher": "player_id"})
    pt = pd.DataFrame({"league": s["league"], "season": s["season"], "player_id": s["player_id"], "tbf_pbp": s["tbf_pbp"]})
    npa = (s["tbf_pbp"] - s["ibb"]).clip(lower=1)
    pt["pitches_pa"] = s["n_pitch"] / npa
    pt["swing"] = s["n_swing"] / s["n_pitch"].clip(lower=1)
    pt["whiff"] = s["n_whiff"] / s["n_swing"].clip(lower=1)
    pt["foul_swing"] = s["n_foul"] / s["n_swing"].clip(lower=1)
    pt["called_take"] = s["n_called"] / (s["n_pitch"] - s["n_swing"] - s["n_bunt_pitch"]).clip(lower=1)
    pt["first_strike"] = s["first_strike"] / npa
    pt["three_ball"] = s["reach3b"] / npa
    pt["putaway"] = s["so"] / s["reach2s"].clip(lower=1)
    lg_gdp = s.groupby(["league", "season"])[["gdp", "gdp_opp"]].transform("sum")
    pt["gdp_opp_rate"] = shrink_rate(s["gdp"], s["gdp_opp"], lg_gdp["gdp"] / lg_gdp["gdp_opp"])
    if "ground" in s:
        bip = s[["ground", "fly", "line"]].sum(1).replace(0, np.nan)
        for c in ["ground", "fly", "line"]:
            pt[f"{c}_bip"] = s[c] / bip
    p["player_id"] = p["player_id"].astype(str)
    pt["player_id"] = pt["player_id"].astype(str)
    return p.merge(pt, on=["league", "season", "player_id"], how="left")


def season_relative(df, feats, size, min_size):
    """리그, 시즌 평균으로 나눈 지수(100 = 평균)와 규정 이상 선수 안의 백분위를 붙인다."""
    df = df.copy()
    for c in feats:
        w = df[size].where(df[c].notna(), 0)
        num = (df[c] * w).groupby([df["league"], df["season"]]).transform("sum")
        den = w.groupby([df["league"], df["season"]]).transform("sum")
        df[f"{c}_idx"] = 100 * df[c] / (num / den)
    q = df[size] >= min_size
    for c in feats:
        df.loc[q, f"{c}_pct"] = df.loc[q].groupby(["league", "season"])[c].rank(pct=True)
    df["qualified"] = q
    return df


H_SEASON = ["so", "ubb", "ibb", "hbp", "single", "double", "triple", "hr", "sh", "sf", "gdp", "babip", "sb_att", "sb_succ", "oob", "pko"]
H_PITCH = ["pitches_pa", "swing", "whiff", "foul_swing", "called_take", "first_swing", "first_strike_seen", "three_ball",
           "two_strike_foul", "bunt_att", "gdp_opp_rate", "xbt", "ground_bip", "fly_bip", "line_bip"]
P_SEASON = ["so", "ubb", "ibb", "hbp", "single", "xbh", "hr", "babip", "wp", "bk", "ip_per_g", "gs_share"]
P_PITCH = ["pitches_pa", "swing", "whiff", "foul_swing", "called_take", "first_strike", "three_ball", "putaway", "gdp_opp_rate",
           "ground_bip", "fly_bip", "line_bip"]


def main():
    """타석 표, 파크팩터, 팀 파크 효과, 타자, 투수 피처 표를 차례로 만들어 저장한다."""
    OUT.mkdir(parents=True, exist_ok=True)
    # 개발 중 반복 실행을 빠르게 하려고, BUILD_CACHE 환경 변수에 경로를 주면 타석 표를 저장해 두고 다시 쓴다.
    cache = os.environ.get("BUILD_CACHE")
    if cache and Path(cache).exists():
        pa_all = pd.read_pickle(cache)
    else:
        pa_all = add_pitch_counts(pd.concat([load_kbo_pa(), load_mlb_pa()], ignore_index=True))
        pa_all["gdp_opp"] = ((pa_all["state_pre"].str[0] == "1") & (pa_all["outs_pre"] < 2)).astype("int8")
        pa_all = pa_all.drop(columns="pitches")
        if cache:
            pa_all.to_pickle(cache)
    print("타석", pa_all.groupby(["league"]).size().to_dict(), "| 구장 미확인", int(pa_all["park"].isna().sum()))

    games = pd.read_csv(D / "processed/kbo/kbo_gamelogs_2010_2026.csv")
    games = games[games["status"] == "정상경기"].copy()
    games["league"] = "KBO"
    # 대구는 2016년에 시민운동장에서 라이온즈파크로 옮겼지만 경기 기록의 구장 이름이 같아 연도로 나눈다.
    games.loc[(games["park"] == "대구") & (games["season"] < 2016), "park"] = "대구(시민)"
    pa_all.loc[(pa_all["league"] == "KBO") & (pa_all["park"] == "대구") & (pa_all["season"] < 2016), "park"] = "대구(시민)"

    # 단일 시즌과 3년 묶음, 타석 단위와 경기 단위 파크팩터를 모두 만든 뒤 축소한다.
    gl = park_counts_games(games)
    pc = park_counts_pa(pa_all)
    pf_frames = []
    for window, label in [(0, "single"), (1, "three_year")]:
        pf_frames.append(park_factors(pc, PA_EVENTS, window).assign(level="pa", window=label))
        pf_frames.append(park_factors(gl, GAME_EVENTS, window).assign(level="game", window=label))
    pf_all = pd.concat(pf_frames, ignore_index=True)
    pf_all = pd.concat([shrink(g) for _, g in pf_all.groupby(["level", "window"])], ignore_index=True)
    pf_all.to_csv(OUT / "park_factors.csv", index=False, encoding="utf-8-sig")

    # 선수 보정에는 3년 묶음 축소값을 팀이 경기한 구장 비율로 가중해 쓴다.
    use = pf_all[pf_all["window"] == "three_year"]
    tf_pa = team_factors(pc, use[use["level"] == "pa"])
    tf_game = team_factors(gl, use[use["level"] == "game"])
    pd.concat([tf_pa.assign(level="pa"), tf_game.assign(level="game")]).to_csv(OUT / "team_factors.csv", index=False, encoding="utf-8-sig")

    hit = season_relative(hitter_table(pa_all, tf_pa, tf_game), H_SEASON + H_PITCH, "PA", MIN_PA)
    pit = season_relative(pitcher_table(pa_all, tf_pa, tf_game), P_SEASON + P_PITCH, "TBF", MIN_TBF)
    hit.to_csv(OUT / "hitter_season.csv", index=False, encoding="utf-8-sig")
    pit.to_csv(OUT / "pitcher_season.csv", index=False, encoding="utf-8-sig")
    print("타자", hit.shape, "| 규정", int(hit["qualified"].sum()), "| 투수", pit.shape, "| 규정", int(pit["qualified"].sum()))

    # 검증용 타석 표: 선수-시즌 합계 대조와 홈, 원정 분할에 쓴다.
    pa_all.groupby(["league", "season", "batter"])[["single", "double", "triple", "hr", "ubb", "ibb", "hbp", "so"]].sum().assign(
        PA=pa_all.groupby(["league", "season", "batter"]).size()).to_csv(OUT / "_check_batter_pbp_totals.csv", encoding="utf-8-sig")
    pa_all.groupby(["league", "season", "batter", "is_home_bat"])[["hr", "single", "double", "so", "ubb"]].sum().assign(
        PA=pa_all.groupby(["league", "season", "batter", "is_home_bat"]).size()).to_csv(OUT / "_check_batter_home_road.csv", encoding="utf-8-sig")


if __name__ == "__main__":
    main()
