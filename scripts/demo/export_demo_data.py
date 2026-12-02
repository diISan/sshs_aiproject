"""발표 데모(demo/index.html)가 읽는 모델 B 계수와 예시 설문, 가상 학교 기록, 기록 환산 기준, 목표 시즌 후보, 팀 방향을 서버 없이 열 수 있는 자바스크립트 파일(window 변수)로 내보낸다.

사용법 (저장소 루트에서)
  python scripts/demo/export_demo_data.py
"""
import json
import sys
import types
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "demo/data"
MODEL_DIR = ROOT / "data/processed/model"
FEAT = ROOT / "data/processed/features"

# 목표 시즌 후보는 같은 리그, 시즌, 유형 안에서 성적 백분위가 이 값 이상인 시즌이다.
IDEAL_MIN_PCT = 0.8

# 화면에 보일 유형 이름과 명사형 한 줄 설명이다.
TYPES = {
    "hitter": [
        ("적극 스윙형", "초구부터 적극 스윙, 적은 볼넷과 투구 수"),
        ("단타·주루형", "적은 삼진, 많은 단타·도루·번트"),
        ("장타·삼진형", "많은 홈런과 볼넷, 많은 삼진과 헛스윙"),
        ("선구형", "많은 볼넷, 긴 타석, 적은 헛스윙"),
    ],
    "pitcher": [
        ("볼넷 많은 선발", "긴 선발 이닝, 많은 볼넷과 3볼 카운트"),
        ("맞혀 잡는 선발", "적은 삼진과 볼넷, 맞혀 잡는 긴 이닝"),
        ("삼진형 에이스", "긴 선발 이닝, 많은 삼진과 헛스윙"),
        ("구위형 불펜", "짧은 이닝, 많은 삼진과 볼넷"),
        ("맞혀 잡는 불펜", "짧은 이닝, 적은 볼넷, 범타 유도"),
    ],
}

# 문항 이름, 1, 3, 5점 행동 기준(docs/survey/README.md를 줄인 것이며 지금 화면에는 쓰지 않는다), 높을수록 좋은지를 담는다.
ITEMS = {
    "s_contact": ("컨택", "삼진 많음", "2S 뒤 반은 맞힘", "삼진 거의 없음", 1),
    "s_eye": ("선구안", "볼에 자주 나감", "유인구에 가끔 속음", "볼 거의 안 침", 1),
    "s_power": ("장타력", "거의 단타", "가끔 2루타", "장타 많음", 1),
    "s_hit": ("안타 생산", "약한 타구", "보통", "강한 타구", 1),
    "s_speed": ("주력", "도루 안 함", "가끔 도루", "도루 많고 잘 삶", 1),
    "s_aggr": ("초구 공략", "초구 거의 안 침", "좋은 공이면 침", "초구부터 침", 0),
    "s_patience": ("공을 오래 봄", "2~3구 승부", "4구 안팎", "긴 승부", 0),
    "s_stuff": ("구위", "쉽게 맞음", "삼진 반 범타 반", "헛스윙 많음", 1),
    "s_control": ("제구", "볼넷 많음", "이닝당 볼넷 1개", "볼넷 드묾", 1),
    "s_stamina": ("체력", "1~2이닝", "3~4이닝", "5이닝 이상", 1),
    "s_count": ("3볼 카운트에 몰림", "거의 없음", "5타자에 1번", "자주", -1),
}
# 추가 문항의 원 지표이며 model_b.py와 같게 유형 표 안에서 리그, 시즌별 백분위를 다시 매긴다.
EXTRA = {"hitter": {"s_aggr": "first_swing_pct", "s_patience": "pitches_pa_pct"}, "pitcher": {"s_count": "three_ball_pct"}}

KBO_TEAM = {"HH": "한화", "HT": "KIA", "KT": "KT", "LG": "LG", "LT": "롯데", "NC": "NC", "OB": "두산", "SK": "SSG", "SS": "삼성", "WO": "키움"}
# 화면에는 MLB 구단을 한국어 연고지 이름으로 적는다.
MLB_KO = {"ARI": "애리조나", "ATH": "애슬레틱스", "ATL": "애틀랜타", "BAL": "볼티모어", "BOS": "보스턴", "CHC": "시카고 컵스",
          "CWS": "시카고 화이트삭스", "CIN": "신시내티", "CLE": "클리블랜드", "COL": "콜로라도", "DET": "디트로이트", "HOU": "휴스턴",
          "KC": "캔자스시티", "LAA": "LA 에인절스", "LAD": "LA 다저스", "MIA": "마이애미", "MIL": "밀워키", "MIN": "미네소타",
          "NYM": "뉴욕 메츠", "NYY": "뉴욕 양키스", "OAK": "오클랜드", "PHI": "필라델피아", "PIT": "피츠버그", "SD": "샌디에이고",
          "SEA": "시애틀", "SF": "샌프란시스코", "STL": "세인트루이스", "TB": "탬파베이", "TEX": "텍사스", "TOR": "토론토", "WSH": "워싱턴"}
MLB_TEAM = {"ANA": "LAA", "CHA": "CWS", "CHN": "CHC", "KCA": "KC", "LAN": "LAD", "NYA": "NYY", "NYN": "NYM", "SDN": "SD",
            "SFN": "SF", "SLN": "STL", "TBA": "TB", "WAS": "WSH", "FLO": "MIA"}


def load_model_b():
    """model_b.joblib을 읽는다(model_b.py가 torch를 불러오므로 torch가 없는 환경에서는 빈 모듈로 대신한다)."""
    if "torch" not in sys.modules:
        try:
            import torch  # noqa: F401
        except ImportError:
            stub = types.ModuleType("torch")
            stub.Tensor = type("Tensor", (), {})
            sys.modules["torch"] = stub
    sys.path.insert(0, str(ROOT / "scripts/models"))
    return joblib.load(ROOT / "results/models/model_b.joblib")


def model_b_json(bundle):
    """모델 B의 문항 묶음마다 계산 방식, 계수, 온도를 꺼낸다."""
    ev = pd.read_csv(ROOT / "results/model_b/eval_summary.csv")
    out = {}
    for key, b in bundle.items():
        group, set_name = key.split("/")
        base, name = b["model"].base, b["model_name"]
        if name == "logit":
            spec = {"kind": "linear", "W": base.m.coef_.round(6).tolist(), "b": base.m.intercept_.round(6).tolist()}
        elif name == "centroid":
            spec = {"kind": "centroid", "C": base.c.round(6).tolist()}
        else:
            # MLP는 층마다 가중치와 편향을 꺼내며, 활성화는 마지막 층을 뺀 relu다.
            layers = [m for m in base.net if hasattr(m, "weight")]
            spec = {"kind": "mlp", "activation": "relu",
                    "layers": [{"W": l.weight.detach().numpy().round(6).tolist(), "b": l.bias.detach().numpy().round(6).tolist()} for l in layers]}
        row = ev[(ev.group == group) & (ev["items"] == set_name) & (ev.model == name) & (ev.noise == "mid") & (ev.raters == 3) & (ev.league == "all")]
        out[key] = {"group": group, "item_set": set_name, "items": b["items"], "K": int(b["K"]), "temperature": round(float(b["model"].T), 6),
                    "model_name": name, "input": "평가자 평균 점수(1~5)", **spec,
                    "accuracy_mid3": round(float(row.accuracy.iloc[0]), 3) if len(row) else None,
                    "top2_mid3": round(float(row.top2.iloc[0]), 3) if len(row) else None}
    return out


def performance(group):
    """롤모델 스크립트와 같은 성적 점수(600타석당 평균 대비 득점 기여)와 화면에 보일 시즌 기록을 붙인다."""
    sys.path.insert(0, str(ROOT / "scripts/models"))
    sys.path.insert(0, str(ROOT / "scripts/sim"))
    import role_model as rm
    import simulator as sim
    sim.set_roe_pro()
    rv, steal = rm.run_values()
    val, _ = rm.pro_table(group, rv, steal)
    f = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    keep = (["AB", "H", "n_single", "n_double", "n_triple", "n_hr", "n_ubb", "n_ibb", "n_hbp", "n_sf", "n_so", "sb"] if group == "hitter"
            else ["G", "GS", "IPouts", "n_hr", "n_ubb", "n_so"])
    out = val[["league", "season", "player_id", "value600"]].rename(columns={"value600": "perf"})
    return out.merge(f[["league", "season", "player_id"] + keep], on=["league", "season", "player_id"], how="left"), rm.MIN_N[group]


def ideal_pool(group, items):
    """같은 리그, 시즌, 유형 안에서 성적 상위 20%인 프로 선수-시즌을 목표 시즌 후보로 모은다(유형마다 그 유형의 좋은 모습을 목표로 삼으려고 유형 안에서 순위를 매긴다)."""
    df = pd.read_csv(MODEL_DIR / f"{group}_types.csv", dtype={"player_id": str})
    g = [df["league"], df["season"]]
    for item, col in EXTRA[group].items():
        df[item] = df[col].groupby(g).rank(pct=True)
    perf, min_n = performance(group)
    df = df.merge(perf, on=["league", "season", "player_id"], how="left", suffixes=("", "_f"))
    # 순위는 모든 규정 선수 안에서 매기고, 그 뒤에 표본이 작은 시즌을 뺀다(롤모델 스크립트와 같은 순서).
    df["league_pct"] = df.groupby(["league", "season"])["perf"].rank(pct=True)
    df["perf_pct"] = df.groupby(["league", "season", "type"])["perf"].rank(pct=True)
    df = df[(df["perf_pct"] >= IDEAL_MIN_PCT) & (df["PA" if group == "hitter" else "TBF"] >= min_n)].copy()

    # 후보마다 화면에 보일 팀 이름, 백분위, 문항 값, 시즌 기록을 담는다.
    rows = []
    for r in df.itertuples(index=False):
        team = str(r.team)
        team = "/".join((KBO_TEAM if r.league == "KBO" else MLB_TEAM).get(t, t) for t in team.split("/"))
        if r.league == "MLB":
            team = "/".join(MLB_KO.get(t, t) for t in team.split("/"))
        row = {"league": r.league, "season": int(r.season), "name": r.name, "team": team, "type": int(r.type),
               "perf_pct": round(float(r.perf_pct), 3), "league_pct": round(float(r.league_pct), 3), "s": [round(float(getattr(r, i)), 3) for i in items]}
        if group == "hitter":
            pa_obp = r.AB + r.n_ubb + r.n_ibb + r.n_hbp + r.n_sf
            tb = r.n_single + 2 * r.n_double + 3 * r.n_triple + 4 * r.n_hr
            row["stats"] = {"PA": int(r.PA), "AVG": round(r.H / r.AB, 3), "OBP": round((r.H + r.n_ubb + r.n_ibb + r.n_hbp) / pa_obp, 3),
                            "SLG": round(tb / r.AB, 3), "HR": int(r.n_hr), "SB": int(r.sb), "K%": round(r.n_so / r.PA, 3),
                            "BB%": round((r.n_ubb + r.n_ibb) / r.PA, 3)}
        else:
            row["stats"] = {"G": int(r.G), "GS": int(r.GS), "IP": round(r.IPouts / 3, 1), "K%": round(r.n_so / r.TBF, 3),
                            "BB%": round(r.n_ubb / r.TBF, 3), "HR": int(r.n_hr), "TBF": int(r.TBF)}
        rows.append(row)
    return rows


def example_survey():
    """예시 설문(실제 부원이 아니다)의 평가자별 응답과 부원 설정을 읽는다."""
    sv = pd.read_csv(ROOT / "data/example/school_survey_example.csv", encoding="utf-8-sig")
    truth = pd.read_csv(ROOT / "data/example/school_roster_truth.csv", encoding="utf-8-sig").set_index("code")
    roster = []
    for code, sub in sv.groupby("code", sort=True):
        group = sub["group"].iloc[0]
        items = [c for c in ITEMS if c in sub.columns and sub[c].notna().all()]
        raters = {r.rater: {i: int(getattr(r, i)) for i in items} for r in sub.itertuples(index=False)}
        roster.append({"code": code, "group": group, "role": truth.loc[code, "role"], "raters": raters})
    return roster


# 기록 입력을 설문 문항 점수로 바꿀 때 쓰는 지표다. 학교 기록을 시뮬레이터의 학교 수준 가정(scripts/sim/simulator.py LEVELS)으로 나눠
# 프로 기준으로 바꾸고, 표본이 작으면 KBO 평균 쪽으로 줄인 뒤 KBO 규정 선수 안 위치로 읽는다.
RECORD_METRICS = {
    "hitter": {"K": "so", "BB": "bb", "XBH": "xbh", "BABIP": "babip", "SB": "sb_att", "3B": "triple"},
    "pitcher": {"K": "so", "BB": "bb", "IPG": "ip_per_g"},
}
SCHOOL_MULT = {"K": 1.1, "BB": 1.5, "2B": 0.9, "3B": 1.5, "HR": 0.35, "SB": 1.5}
# 경기당 이닝은 경기별 기록이 없어 분산으로 축소 강도를 구할 수 없으므로 2경기를 사전 크기로 가정한다.
IPG_PRIOR_GAMES = 2


def record_reference(group):
    """KBO 규정 선수-시즌의 지표 분포(분위수 101개), 평균, 경험적 베이즈 축소 강도를 계산한다."""
    t = pd.read_csv(MODEL_DIR / f"{group}_types.csv", dtype={"player_id": str})
    t = t[t["league"] == "KBO"][["league", "season", "player_id"]]
    f = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    d = t.merge(f, on=["league", "season", "player_id"], how="left")
    if group == "hitter":
        n = d["PA"]
        vals = {"K": (d["so"], n), "BB": (d["ubb"] + d["ibb"] + d["hbp"], n), "XBH": (d["double"] + d["triple"] + d["hr"], n),
                "BABIP": (d["babip"], d["AB"] - d["n_so"] - d["n_hr"] + d["n_sf"]),
                "SB": (d["sb_att"], d["n_single"] + d["n_ubb"] + d["n_ibb"] + d["n_hbp"]), "3B": (d["triple"], n)}
    else:
        n = d["TBF"]
        vals = {"K": (d["so"], n), "BB": (d["ubb"] + d["ibb"] + d["hbp"], n), "IPG": (d["ip_per_g"], d["G"])}
    ref = {}
    for key, (x, w) in vals.items():
        ok = x.notna() & w.notna() & (w > 0)
        x, w = x[ok].astype(float), w[ok].astype(float)
        m = float(np.average(x, weights=w))
        if key == "IPG":
            k = IPG_PRIOR_GAMES
        else:
            # 관측 분산에서 표집 분산을 빼 실력 분산을 구하고, 베타-이항의 사전 표본 크기 k = m(1-m)/실력 분산 - 1로 둔다.
            v_true = max(float(x.var()) - float((m * (1 - m) / w).mean()), 1e-6)
            k = max(m * (1 - m) / v_true - 1, 1.0)
        ref[key] = {"mean": round(m, 5), "k": round(k, 1), "q": np.quantile(x, np.linspace(0, 1, 101)).round(5).tolist()}
    if group == "hitter":
        # 주력 문항은 도루 시도율과 3루타 비율의 백분위 평균을 다시 백분위로 읽으므로(model_a.py survey_items) 그 평균의 분포도 둔다.
        sb, tr = vals["SB"][0], vals["3B"][0]
        ok = sb.notna() & tr.notna()
        avg = (sb[ok].rank(pct=True) + tr[ok].rank(pct=True)) / 2
        ref["SPEED"] = {"q": np.quantile(avg, np.linspace(0, 1, 101)).round(5).tolist()}
    return ref


def example_records(roster, ref):
    """예시 부원의 의도한 백분위(school_roster_truth.csv)로 학교 한 시즌 분량의 가상 기록을 만든다(실제 기록이 아니다)."""
    truth = pd.read_csv(ROOT / "data/example/school_roster_truth.csv", encoding="utf-8-sig").set_index("code")
    rng = np.random.default_rng(20261201)
    q = lambda g, key, p: float(np.interp(p * 100, np.arange(101), ref[g][key]["q"]))
    # 장타는 KBO 평균 비중(2루타 약 62%, 홈런 약 30%)으로 나눈다.
    for m in roster:
        t = truth.loc[m["code"]]
        if m["group"] == "hitter":
            pa = int(rng.integers(38, 57))
            k = rng.binomial(pa, min(q("hitter", "K", 1 - t.s_contact) * SCHOOL_MULT["K"], 0.6))
            bb = rng.binomial(pa - k, min(q("hitter", "BB", t.s_eye) * SCHOOL_MULT["BB"] / (1 - k / pa), 0.5))
            xbh = q("hitter", "XBH", t.s_power)
            hr = rng.binomial(pa, xbh * 0.30 * SCHOOL_MULT["HR"])
            sf = int(rng.integers(0, 2))
            bip = max(pa - k - bb - hr - sf, 1)
            hits = rng.binomial(bip, q("hitter", "BABIP", t.s_hit))
            tr = min(rng.binomial(pa, q("hitter", "3B", t.s_speed) * SCHOOL_MULT["3B"]), hits)
            db = min(rng.binomial(pa, xbh * 0.62 * SCHOOL_MULT["2B"]), hits - tr)
            on1 = hits - db - tr + bb
            att = rng.binomial(max(on1, 0), min(q("hitter", "SB", t.s_speed) * SCHOOL_MULT["SB"], 0.9))
            sb = rng.binomial(att, 0.75)
            m["record"] = {"PA": pa, "AB": pa - bb - sf, "H": int(hits + hr), "2B": int(db), "3B": int(tr), "HR": int(hr),
                           "BB": int(bb), "SO": int(k), "SF": sf, "SB": int(sb), "CS": int(att - sb)}
        else:
            g = int(rng.integers(5, 9))
            ipg = q("pitcher", "IPG", t.s_stamina)
            outs = max(int(round(ipg * g * 3 * rng.uniform(0.85, 1.15))), g)
            tbf = int(round(outs / 3 * 4.4))
            so = rng.binomial(tbf, min(q("pitcher", "K", t.s_stuff) * SCHOOL_MULT["K"], 0.6))
            bb = rng.binomial(tbf, min(q("pitcher", "BB", 1 - t.s_control) * SCHOOL_MULT["BB"], 0.4))
            m["record"] = {"G": g, "IP": f"{outs // 3}.{outs % 3}", "TBF": tbf, "SO": int(so), "BB": int(bb)}
    return roster


def team_direction():
    """예시 설문 전체로 미리 계산한 팀 방향(scripts/sim/scenarios.py 결과)과 잡음 속 유지율을 모은다."""
    sc = ROOT / "results/scenarios"
    summ = json.loads((sc / "summary.json").read_text(encoding="utf-8"))
    tm = json.loads((ROOT / "results/team_map/summary.json").read_text(encoding="utf-8"))
    ret = summ["retention"]
    lineup = pd.read_csv(sc / "lineup.csv", encoding="utf-8-sig")
    train = pd.read_csv(sc / "training_hitters.csv", encoding="utf-8-sig")
    pit = pd.read_csv(sc / "pitchers.csv", encoding="utf-8-sig").sort_values("RA9")
    strat = pd.read_csv(sc / "strategy.csv", encoding="utf-8-sig")
    school = strat[strat.level == "school"].set_index("strategy")["runs_per9"]
    top3 = [k.split(":") for k in summ["top3_training"]]
    return {
        "team_type": {"index": int(summ["team_type"]), "prob": summ["team_type_prob"][summ["team_type"]], "keep": ret["team_type_same"],
                      "profile": tm["school_profile"],
                      "short": tm.get("short_types", [])},
        "lineup": [{"slot": int(r.slot), "code": r.code, "type": r.type_ko} for r in lineup.itertuples()],
        "lineup_runs": summ["lineup_runs_per9"], "keep_starters": ret["starters_same_share"],
        "keep_top4": ret["top_order_1to4_same_set"],
        "item_effect": [{"item": k, "label": ITEMS[k][0], "runs": v} for k, v in summ["item_effect"].items()],
        "keep_item_top2": ret["item_top2_same_set"],
        "player_top3": [{"code": c, "item": i, "label": ITEMS[i][0],
                         "runs": float(train[(train.code == c) & (train.item == i)].delta_runs.iloc[0]),
                         "keep": ret["top3_training_each_in_top3"][f"{c}:{i}"]} for c, i in top3],
        "strategy": [{"key": k, "label": lab, "runs": float(school[k])}
                     for k, lab in [("standard", "기본"), ("power", "강공"), ("small", "작전 야구(번트, 도루)")]],
        "keep_small_worse": ret["small_worse_than_standard"], "keep_best_strategy": ret["best_strategy_same"],
        "pitchers": [{"code": r.code, "type": TYPES["pitcher"][int(r.type)][0], "ra9": float(r.RA9)} for r in pit.itertuples()],
        "keep_ace": ret["ace_same"], "pitcher_focus": ITEMS[summ["pitcher_focus"]][0], "keep_pitcher_focus": ret["pitcher_focus_same"],
        "pro_training": ITEMS[summ["pro_level"]["item_focus"]][0],
        "reps": ret["n_reps"],
    }


def sim_data():
    """팀 방향을 화면에서 다시 계산하는 데 필요한 시뮬레이터 자료(scripts/sim/simulator.py, scenarios.py와 같은 값)를 모은다."""
    sys.path.insert(0, str(ROOT / "scripts/sim"))
    import simulator as sim
    rules = sim.load_rules()
    P, out = rules["P"], rules["outcomes"]
    # 전이표는 칸(범주 × 주자 × 아웃)마다 확률이 0이 아닌 결과만 [결과 번호, 확률] 목록으로 담는다.
    cells = [[[int(m), round(float(P[c, s, o, m]), 6)] for m in np.nonzero(P[c, s, o])[0]]
             for c in range(P.shape[0]) for s in range(8) for o in range(3)]
    t = sim.type_tables("KBO")
    B_h, B_p = sim.load_item_correction()
    node = joblib.load(ROOT / "results/team_map/team_map.joblib")["node"]
    if node["space"] != "raw":
        raise ValueError("팀 유형 지도가 원공간이 아니면 화면 계산을 다시 만들어야 한다: " + node["space"])
    lv = sim.LEVELS["school"]
    tri = float(t["P"][0, 4] / (t["P"][0, 3] + t["P"][0, 4]))
    r6 = lambda a: np.round(np.asarray(a, dtype=float), 6).tolist()
    return {
        "n_pa": sim.N_PA, "cells": cells, "s2": out[:, 0].astype(int).tolist(), "d": out[:, 1].astype(int).tolist(),
        "r": out[:, 2].astype(int).tolist(),
        "level": {"mult": [lv["mult"].get(c, 1.0) for c in sim.CLASSES[:6]], "roe": lv["roe"], "sb_att": lv["sb_att"],
                  "sb_succ": lv["sb_succ"], "bunt_succ": lv["bunt_succ"]},
        "strategies": sim.STRATEGIES,
        "H": r6(t["H"]), "H_sb_att": r6(t["H_sb_att"]), "H_sb_succ": r6(t["H_sb_succ"]), "P": r6(t["P"]),
        "lg_sb_att": float(t["lg_sb_att"]), "lg_sb_succ": float(t["lg_sb_succ"]), "tri": tri,
        "B_h": r6(B_h), "B_p": r6(B_p), "items_h": sim.ITEMS, "items_p": sim.P_ITEMS,
        "train_h": ["s_contact", "s_eye", "s_power", "s_hit", "s_speed"], "train_p": ["s_stuff", "s_control", "s_stamina"],
        "team_map": {"centers": r6(node["kmeans"].cluster_centers_), "tau": float(node["tau"])},
        "seed": 7,
    }


def main():
    """두 데이터 파일을 써서 demo/data/에 저장한다."""
    OUT.mkdir(parents=True, exist_ok=True)
    bundle = load_model_b()
    mb = model_b_json(bundle)
    (OUT / "model_b.js").write_text(
        "// 설문 → 유형 확률 모델(모델 B). scripts/demo/export_demo_data.py가 만든다. 형식은 docs/demo.md\n"
        "window.MODEL_B = " + json.dumps({"source": "results/models/model_b.joblib", "sets": mb}, ensure_ascii=False) + ";\n",
        encoding="utf-8")

    # 문항이 가장 많은 묶음 기준으로 유형, 문항, 후보, 팀 방향, 기록 환산 기준, 예시 설문과 기록을 한 파일에 담는다.
    widest = {g: max((v for v in mb.values() if v["group"] == g), key=lambda v: len(v["items"]))["items"] for g in TYPES}
    data = {
        "config": {"ideal_min_pct": IDEAL_MIN_PCT, "top_n": 3},
        "types": {g: [{"name": n, "desc": d} for n, d in v] for g, v in TYPES.items()},
        "items": {k: {"label": v[0], "anchor": {"1": v[1], "3": v[2], "5": v[3]}, "better": v[4]} for k, v in ITEMS.items()},
        "pool": {g: {"items": widest[g], "rows": ideal_pool(g, widest[g])} for g in TYPES},
        "team": team_direction(),
        "sim": sim_data(),
    }
    ref = {g: record_reference(g) for g in TYPES}
    data["record"] = {"ref": ref, "mult": SCHOOL_MULT}
    data["roster"] = example_records(example_survey(), ref)
    (OUT / "demo_data.js").write_text(
        "// 데모 데이터. scripts/demo/export_demo_data.py가 만든다. 예시 설문은 실제 부원이 아니다\n"
        "window.DEMO_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    for g in TYPES:
        print(g, "목표 시즌 후보", len(data["pool"][g]["rows"]), "문항", widest[g])
    print("예시 부원", len(data["roster"]), "→", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
