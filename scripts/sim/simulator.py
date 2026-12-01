"""경기 시뮬레이터: 타자 9명의 타석 결과 확률로 경기를 여러 번 반복해 기대 득점을 구한다.

진루 규칙은 KBO 플레이별 기록(2023~2026)에서 센 상태 전이표다. 아웃 수와 주자 상황마다, 타석 결과(삼진, 볼넷·사구, 단타 등)가
나왔을 때 다음 주자 상황, 늘어난 아웃, 들어온 점수가 어떤 비율로 나왔는지를 그대로 쓴다. 그래서 단타 때 2루 주자가 홈에 들어오는 비율,
땅볼 병살, 희생플라이가 프로 기록의 빈도로 들어간다. 도루와 희생번트는 작전 성향에 따라 따로 다룬다.

학교 야구부는 기록지가 없으므로 전체 수준(볼넷·삼진·홈런·실책 빈도)을 가정값으로 맞추고 선수 사이의 상대 차이는 유지한다.
가정값은 LEVELS에 있고, 결론이 이 가정에 얼마나 흔들리는지는 프로 수준과 함께 돌려 비교한다(scripts/sim/scenarios.py).

사용법 (저장소 루트에서)
  python scripts/sim/simulator.py rules      # 상태 전이표를 만들어 data/processed/sim/에 저장
  python scripts/sim/simulator.py validate   # KBO 리그·팀 득점 재현 검증, results/simulator/에 저장
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PBP = ROOT / "data/processed/kbo/pbp"
MODEL = ROOT / "data/processed/model"
SIMDIR = ROOT / "data/processed/sim"
OUT = ROOT / "results/simulator"
SEED = 0

# 타석 결과 범주. 0~7은 선수 분포의 범주이고, 8(희생번트 성공)과 9(야수선택)는 번트 작전에서만 쓰는 전이 범주다.
CLASSES = ["K", "BB_HBP", "1B", "2B", "3B", "HR", "OIP", "ROE", "BUNT", "FC"]
N_PA = 8
EVENT_CLASS = {"strikeout": "K", "walk": "BB_HBP", "hit_by_pitch": "BB_HBP", "catcher_interference": "BB_HBP",
               "single": "1B", "double": "2B", "triple": "3B", "home_run": "HR",
               "field_out": "OIP", "double_play": "OIP", "triple_play": "OIP", "sac_fly": "OIP", "fielders_choice": "OIP",
               "field_error": "ROE", "sac_bunt": "BUNT"}
BASES = ["___", "1__", "_2_", "__3", "12_", "1_3", "_23", "123"]
BASE_CODE = {s: sum(1 << i for i, ch in enumerate(s) if ch != "_") for s in BASES}   # 1루=1, 2루=2, 3루=4
CODE_BASE = {v: k for k, v in BASE_CODE.items()}
MIN_CELL = 15

# 수준 가정. pro는 KBO 유형 분포를 그대로 쓴다. school은 기록지가 없어 정한 가정값이다(docs/simulator.md 2절).
# 범주 배수는 인플레이 아웃에서 덜어 내거나 채워 합을 1로 맞춘다. roe는 인플레이 아웃 중 실책 출루의 비율이다.
LEVELS = {
    "pro": {"mult": {}, "roe": None, "sb_att": 1.0, "sb_succ": 0.0, "bunt_succ": 0.75},
    "school": {"mult": {"BB_HBP": 1.5, "K": 1.1, "2B": 0.9, "3B": 1.5, "HR": 0.35}, "roe": 0.10,
               "sb_att": 1.5, "sb_succ": 0.05, "bunt_succ": 0.65},
}
# 작전 성향. small은 주자 1루(또는 1·2루), 무사에서 출루 기대가 낮은 타자에게 희생번트를 대고 도루를 두 배로 시도한다.
STRATEGIES = {"power": {"steal": 0.5, "bunt": False}, "standard": {"steal": 1.0, "bunt": False}, "small": {"steal": 2.0, "bunt": True}}


def events():
    return pd.concat([pd.read_csv(PBP / f"kbo_events_{y}.csv", low_memory=False) for y in range(2023, 2027)], ignore_index=True)


def build_rules(ev=None):
    """(범주, 주자, 아웃)마다 (다음 주자, 늘어난 아웃, 득점)의 분포. 표본이 적은 칸은 같은 주자 상황의 아웃 전체 분포로 메운다."""
    ev = events() if ev is None else ev
    ev = ev[(ev["is_pa"] == 1) & ev["events"].isin(EVENT_CLASS)].copy()
    ev["cls"] = ev["events"].map(EVENT_CLASS)
    fc = ev[ev["events"] == "fielders_choice"].assign(cls="FC")
    ev = pd.concat([ev, fc], ignore_index=True)
    ev["s"] = ev["base_state"].map(BASE_CODE)
    ev["s2"] = ev["post_base_state"].map(BASE_CODE)
    ev["d"] = (ev["post_outs"] - ev["outs_when_up"]).clip(0, 3)
    ev["r"] = ev["runs_scored"].clip(0, 4)
    ev.loc[ev["outs_when_up"] + ev["d"] >= 3, "s2"] = 0
    outcomes = ev[["s2", "d", "r"]].drop_duplicates().sort_values(["d", "r", "s2"]).to_numpy()
    okey = {tuple(o): i for i, o in enumerate(outcomes)}
    ev["m"] = [okey[(a, b, c)] for a, b, c in zip(ev["s2"], ev["d"], ev["r"])]
    M = len(outcomes)
    P = np.zeros((len(CLASSES), 8, 3, M))
    N = np.zeros((len(CLASSES), 8, 3))
    for (c, s, o), g in ev.groupby(["cls", "s", "outs_when_up"]):
        ci = CLASSES.index(c)
        P[ci, s, o] = np.bincount(g["m"], minlength=M)
        N[ci, s, o] = len(g)
    d_of = outcomes[:, 1]
    for ci in range(len(CLASSES)):
        for s in range(8):
            pooled = P[ci, s].sum(0)
            for o in range(3):
                if N[ci, s, o] >= MIN_CELL:
                    continue
                fill = pooled * (o + d_of <= 3)
                if fill.sum() == 0:
                    fill = fallback(outcomes, CLASSES[ci], s, o)
                P[ci, s, o] = P[ci, s, o] + MIN_CELL * fill / fill.sum()
    P /= P.sum(-1, keepdims=True)
    return {"P": P, "N": N, "outcomes": outcomes}


def fallback(outcomes, cls, s, o):
    """기록에 한 번도 없는 칸. 강제 진루만 하는 단순 규칙으로 채운다."""
    n_on = bin(s).count("1")
    if cls in ("K", "OIP", "BUNT", "FC"):
        tgt = (s if cls != "BUNT" else min(7, (s << 1) & 7), 1, 0)
    elif cls in ("BB_HBP", "1B", "ROE"):
        s2 = s | 1 if not s & 1 else (s << 1 | 1) & 7 if s != 7 else 7
        tgt = (s2, 0, int(s == 7))
    elif cls == "HR":
        tgt = (0, 0, n_on + 1)
    else:
        tgt = ({"2B": 2, "3B": 4}[cls], 0, n_on)
    v = np.array([(a, b, c) == tgt for a, b, c in outcomes], dtype=float)
    if v.sum() == 0:
        v = np.array([b == 1 for a, b, c in outcomes], dtype=float)
    return v


def save_rules(rules):
    SIMDIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(SIMDIR / "transition_rules.npz", P=rules["P"], N=rules["N"], outcomes=rules["outcomes"])
    rows = []
    for ci, c in enumerate(CLASSES):
        for s in range(8):
            for o in range(3):
                for m in np.nonzero(rules["P"][ci, s, o] > 0.001)[0]:
                    s2, d, r = rules["outcomes"][m]
                    rows.append({"class": c, "base": CODE_BASE[s], "outs": o, "n": int(rules["N"][ci, s, o]),
                                 "post_base": CODE_BASE[int(s2)], "outs_added": int(d), "runs": int(r), "prob": round(rules["P"][ci, s, o, m], 4)})
    pd.DataFrame(rows).to_csv(SIMDIR / "transition_rules.csv", index=False, encoding="utf-8-sig")


def load_rules():
    z = np.load(SIMDIR / "transition_rules.npz")
    return {"P": z["P"], "N": z["N"], "outcomes": z["outcomes"]}


class Engine:
    """상태 전이표를 누적 확률로 바꿔 두고, 경기 G개를 배열로 한꺼번에 진행한다."""

    def __init__(self, rules=None, level="school"):
        rules = rules or load_rules()
        self.P = rules["P"]
        self.cdf = np.cumsum(rules["P"], -1).reshape(len(CLASSES) * 24, -1)
        self.cdf[:, -1] = 1.0
        o = rules["outcomes"]
        self.s2, self.d, self.r = o[:, 0].astype(int), o[:, 1].astype(int), o[:, 2].astype(float)
        self.level = level
        self.cfg = LEVELS[level]

    def adjust(self, P):
        """수준 가정을 적용한다. 입력 P는 타자(또는 투수 상대 타석) × [K, BB_HBP, 1B, 2B, 3B, HR, OIP] 확률이고, 출력은 실책 출루를 나눈 8범주다."""
        P = np.array(P, dtype=float)
        for c, f in self.cfg["mult"].items():
            P[:, CLASSES.index(c)] *= f
        P[:, 6] = np.clip(1 - P[:, :6].sum(1), 0.05, None)
        P /= P.sum(1, keepdims=True)
        roe = ROE_PRO if self.cfg["roe"] is None else self.cfg["roe"]
        return np.column_stack([P[:, :6], P[:, 6] * (1 - roe), P[:, 6] * roe])

    def linear_weights(self, p8, att=0.0, succ=0.7, strategy="standard"):
        """평균 타자 p8(8범주)을 기준으로 상태별 기대 득점(RE24)과 범주별 득점 가치를 전이표에서 정확히 계산한다.

        훈련 효과처럼 작은 변화의 순위는 몬테카를로 잡음에 흔들리므로, 한 선수의 분포 변화 Δp의 효과를
        타석 수 × Σ Δp × 득점 가치로 계산하는 데 쓴다(몬테카를로와의 일치는 scenarios.py가 확인한다).
        """
        P = self.P[:N_PA]
        RE = np.zeros((8, 4))
        for _ in range(500):
            nxt = self.r[None] + RE[self.s2[None], np.minimum(np.arange(3)[:, None] + self.d[None], 3)]   # (아웃, 결과)
            E = np.einsum("csom,om->cso", P, nxt)
            new = np.einsum("c,cso->so", p8, E)
            if np.abs(new - RE[:, :3]).max() < 1e-10:
                break
            RE[:, :3] = new
        RV = (E - RE[None, :, :3])
        # 이닝 시작(주자 없음, 무사)부터 타석이 시작되는 상태의 방문 횟수
        visit = np.zeros((8, 3))
        mass = np.zeros((8, 3))
        mass[0, 0] = 1.0
        for _ in range(200):
            visit += mass
            flow = np.einsum("so,csom->som", mass, P * p8[:, None, None, None])
            new = np.zeros((8, 3))
            for o in range(3):
                for m in range(len(self.r)):
                    o2 = o + self.d[m]
                    if o2 < 3:
                        new[self.s2[m], o2] += flow[:, o, m].sum()
            mass = new
            if mass.sum() < 1e-12:
                break
        pi = visit / visit.sum()
        rv = np.einsum("so,cso->c", pi, RV)
        # 도루 가치: 2루가 빈 1루 주자, 2아웃 전. 1루에 나간 직후의 상태 분포로 기회 비율을 잰다.
        st = STRATEGIES[strategy]
        sc = np.clip(succ + self.cfg["sb_succ"], 0, 0.95)
        steal_states = [(s_, o_) for s_ in (1, 5) for o_ in (0, 1)]
        w = np.array([pi[s_, o_] for s_, o_ in steal_states])
        gain = np.array([RE[(s_ & ~1) | 2, o_] - RE[s_, o_] for s_, o_ in steal_states])
        loss = np.array([RE[s_ & ~1, o_ + 1] - RE[s_, o_] for s_, o_ in steal_states])
        steal_value = lambda q: float(np.average(q * gain + (1 - q) * loss, weights=w))
        q = np.zeros(N_PA)
        for c in (1, 2, 7):
            post = np.einsum("so,som->m", pi, P[c])
            ok = (self.s2 & 1 == 1) & (self.s2 & 2 == 0) & (self.d == 0)
            q[c] = post[ok].sum() * (pi[:, :2].sum() / 1.0)
        return {"RE": RE[:, :3], "rv": rv, "pa_per_inning": float(visit.sum()), "q_steal": q, "steal_value": steal_value,
                "att_mult": self.cfg["sb_att"] * st["steal"], "succ": sc}

    def delta_runs(self, lw, p8_old, p8_new, att_old, att_new, succ, pa):
        """한 선수의 분포가 바뀔 때 9이닝 기대 득점 변화의 선형 근사. pa는 그 선수의 경기당 타석 수."""
        d = (p8_new - p8_old) @ lw["rv"]
        sv = lw["steal_value"](np.clip(succ + self.cfg["sb_succ"], 0, 0.95))
        steal = ((p8_new * np.clip(att_new * lw["att_mult"], 0, 0.9)) - (p8_old * np.clip(att_old * lw["att_mult"], 0, 0.9))) @ lw["q_steal"] * sv
        return pa * (d + steal)

    def play(self, P8, steal_att, steal_succ, n_games, rng, innings=9, strategy="standard", bunt_ok=None):
        """타순 9명(P8: 9 × 8범주)으로 n_games 경기를 진행해 경기별 득점을 돌려준다."""
        st = STRATEGIES[strategy]
        att = np.clip(np.asarray(steal_att) * self.cfg["sb_att"] * st["steal"], 0, 0.9)
        succ = np.clip(np.asarray(steal_succ) + self.cfg["sb_succ"], 0, 0.95)
        bunt_ok = np.zeros(9, bool) if (bunt_ok is None or not st["bunt"]) else np.asarray(bunt_ok, bool)
        cdfP = np.cumsum(P8, 1)
        cdfP[:, -1] = 1.0
        G = n_games
        slot = np.zeros(G, int)
        outs = np.zeros(G, int)
        base = np.zeros(G, int)
        inn = np.ones(G, int)
        runs = np.zeros(G)
        r1 = np.full(G, -1)
        fresh = np.zeros(G, bool)
        idx = np.arange(G)
        while idx.size:
            b, o, sl = base[idx], outs[idx], slot[idx]
            # 도루: 새로 1루에 나간 주자가 2루가 비었을 때 다음 타석 전에 한 번 시도한다.
            can = fresh[idx] & (b & 1 == 1) & (b & 2 == 0) & (o < 2)
            if can.any():
                runner = r1[idx]
                go = can & (rng.random(idx.size) < att[runner.clip(0)])
                ok = go & (rng.random(idx.size) < succ[runner.clip(0)])
                b = np.where(ok, (b & ~1) | 2, np.where(go, b & ~1, b))
                o = o + (go & ~ok)
                r1[idx[go]] = -1
            fresh[idx] = False
            # 이번 타석의 결과 범주. 번트 작전이면 무사 주자 1루(또는 1·2루)에서 정해 둔 타자가 희생번트를 댄다.
            cls = (cdfP[sl] < rng.random(idx.size)[:, None]).sum(1)
            bunt = bunt_ok[sl] & (o == 0) & ((b == 1) | (b == 3))
            if bunt.any():
                cls = np.where(bunt, np.where(rng.random(idx.size) < self.cfg["bunt_succ"], 8, 9), cls)
            # 상태 전이: 주자·아웃 상태에서 KBO 기록의 빈도로 다음 상태와 득점을 뽑는다.
            live = o < 3
            key = cls * 24 + b * 3 + np.minimum(o, 2)
            m = (self.cdf[key] < rng.random(idx.size)[:, None]).sum(1)
            nb = np.where(live, self.s2[m], b)
            no = np.where(live, o + self.d[m], o)
            runs[idx] += np.where(live, self.r[m], 0)
            batter_on1 = live & np.isin(cls, (1, 2, 7, 9)) & (nb & 1 == 1)
            r1[idx] = np.where(batter_on1, sl, np.where(nb & 1 == 1, r1[idx], -1))
            fresh[idx] = batter_on1
            slot[idx] = np.where(live, (sl + 1) % 9, sl)
            end = no >= 3
            no[end], nb[end] = 0, 0
            r1[idx[end]] = -1
            fresh[idx[end]] = False
            inn[idx] += end
            base[idx], outs[idx] = nb, no
            idx = idx[inn[idx] <= innings]
        return runs


ROE_PRO = None


def set_roe_pro():
    """프로 수준의 실책 출루 비율(KBO 인플레이 아웃 중 실책 출루). 전이표와 함께 저장해 둔 값을 읽는다."""
    global ROE_PRO
    meta = json.loads((SIMDIR / "rules_meta.json").read_text(encoding="utf-8"))
    ROE_PRO = meta["roe_share_pro"]


def type_tables(league="KBO"):
    """모델 A의 유형별 결과 분포. 타자는 7범주와 도루, 투수는 2·3루타를 KBO 타자 비율로 나눠 7범주로 맞춘다."""
    h = pd.read_csv(MODEL / "hitter_type_outcomes.csv").query("league == @league").sort_values("type")
    p = pd.read_csv(MODEL / "pitcher_type_outcomes.csv").query("league == @league").sort_values("type")
    H = h[["K", "BB_HBP", "1B", "2B", "3B", "HR", "out_in_play"]].to_numpy()
    tri = (h["3B"] * h["PA"]).sum() / ((h["2B"] + h["3B"]) * h["PA"]).sum()
    Pt = np.column_stack([p["K"], p["BB_HBP"], p["1B"], p["2B_3B"] * (1 - tri), p["2B_3B"] * tri, p["HR"], p["out_in_play"]])
    return {"H": H, "H_sb_att": h["SB_att_per_on1"].to_numpy(), "H_sb_succ": h["SB_success"].to_numpy(), "P": Pt,
            "lg_sb_att": np.average(h["SB_att_per_on1"], weights=h["PA"]), "lg_sb_succ": np.average(h["SB_success"], weights=h["PA"])}


def player_inputs(probs, tables):
    """유형 확률(선수 × 유형)로 가중한 타석 결과 분포와 도루 시도율·성공률."""
    probs = np.asarray(probs)
    return probs @ tables["H"], probs @ tables["H_sb_att"], probs @ tables["H_sb_succ"]


def expected_runs(engine, P7, att, succ, n_games=20000, seed=SEED, strategy="standard", bunt_ok=None, innings=9):
    rng = np.random.default_rng(seed)
    runs = engine.play(engine.adjust(P7), att, succ, n_games, rng, innings=innings, strategy=strategy, bunt_ok=bunt_ok)
    return runs.mean(), runs.std(ddof=1) / np.sqrt(n_games), runs


def runs_allowed(engine, p7, tables, n_games=20000, seed=SEED, innings=9):
    """투수 한 명이 리그 평균 타선을 상대로 9이닝을 던질 때의 기대 실점. 모든 타석이 그 투수의 유형 분포를 따른다."""
    rng = np.random.default_rng(seed)
    P8 = engine.adjust(np.repeat(np.asarray(p7)[None], 9, 0))
    runs = engine.play(P8, np.full(9, tables["lg_sb_att"]), np.full(9, tables["lg_sb_succ"]), n_games, rng, innings=innings)
    return runs.mean(), runs.std(ddof=1) / np.sqrt(n_games)


# 문항 보정: 유형은 타격 스타일을 담고 수준(얼마나 잘 치는지)은 덜 담는다. 유형 확률로 가중한 분포에서 남는 차이를
# 설문 문항 백분위로 설명하는 선형 보정을 프로 선수로 학습한다. 보정 대상은 7범주 비율과 도루 시도율이다.
ITEMS = ["s_contact", "s_eye", "s_power", "s_hit", "s_speed"]
TARGETS = ["K", "BB_HBP", "1B", "2B", "3B", "HR", "SB_att"]


def hitter_rates():
    """모델 A 최종 유형 표의 선수-시즌마다 실제 결과 비율(원 카운트)과 도루 시도율을 붙인다."""
    types = pd.read_csv(MODEL / "hitter_types.csv", dtype={"player_id": str, "type_path": str})
    hs = pd.read_csv(ROOT / "data/processed/features/hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    cols = ["n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "n_double", "n_triple", "n_hr", "sb", "cs"]
    df = types.merge(hs[["league", "season", "player_id"] + cols], on=["league", "season", "player_id"], how="left")
    r = pd.DataFrame({"K": df["n_so"], "BB_HBP": df["n_ubb"] + df["n_ibb"] + df["n_hbp"], "1B": df["n_single"], "2B": df["n_double"],
                      "3B": df["n_triple"], "HR": df["n_hr"]}).div(df["PA"], axis=0)
    on1 = df["n_single"] + df["n_ubb"] + df["n_ibb"] + df["n_hbp"]
    r["SB_att"] = (df["sb"] + df["cs"]) / on1.clip(lower=1)
    return df, r


def fit_item_correction(df, rates, mask):
    """잔차(실제 비율 − 유형 가중 분포)를 (문항 백분위 − 0.5)에 타석 가중 최소제곱으로 회귀한다. 리그별 유형 분포를 쓴다."""
    K = df["type"].nunique()
    probs = df[[f"prob_{k}" for k in range(K)]].to_numpy()
    base = np.zeros((len(df), len(TARGETS)))
    for lg in df["league"].unique():
        t = type_tables(lg)
        m = (df["league"] == lg).to_numpy()
        base[m, :6] = probs[m] @ t["H"][:, :6]
        base[m, 6] = probs[m] @ t["H_sb_att"]
    X = df[ITEMS].to_numpy() - 0.5
    Y = rates[TARGETS].to_numpy() - base
    w = np.sqrt(df["PA"].to_numpy())[:, None]
    m = mask & np.isfinite(Y).all(1)
    B, *_ = np.linalg.lstsq(X[m] * w[m], Y[m] * w[m], rcond=None)
    pred = base + X @ B
    r2 = {}
    for j, t in enumerate(TARGETS):
        ok = ~mask & np.isfinite(Y[:, j])
        if not ok.any():
            continue
        yy, pw = rates[t].to_numpy()[ok], df["PA"].to_numpy()[ok]
        ss = lambda e: np.average(e ** 2, weights=pw)
        r2[t] = {"type_only": 1 - ss(yy - base[ok, j]) / ss(yy - np.average(yy, weights=pw)),
                 "type_items": 1 - ss(yy - pred[ok, j]) / ss(yy - np.average(yy, weights=pw))}
    return B, r2


def apply_items(P7, att, items, B):
    """유형 가중 분포에 문항 보정을 더한다. items는 선수 × 5문항 백분위(설문 점수 s는 (s − 0.5)/5로 바꿔 넣는다)."""
    adj = (np.asarray(items) - 0.5) @ B
    P = np.array(P7, dtype=float)
    P[:, :6] = np.clip(P[:, :6] + adj[:, :6], 0.002, None)
    P[:, 6] = np.clip(1 - P[:, :6].sum(1), 0.05, None)
    P /= P.sum(1, keepdims=True)
    return P, np.clip(np.asarray(att) + adj[:, 6], 0.0, 0.9)


P_ITEMS = ["s_stuff", "s_control", "s_stamina"]
P_TARGETS = ["K", "BB_HBP", "1B", "2B_3B", "HR"]


def pitcher_rates():
    types = pd.read_csv(MODEL / "pitcher_types.csv", dtype={"player_id": str, "type_path": str})
    ps = pd.read_csv(ROOT / "data/processed/features/pitcher_season.csv", dtype={"player_id": str}, low_memory=False)
    cols = ["n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "double", "triple", "n_hr"]
    df = types.merge(ps[["league", "season", "player_id"] + cols], on=["league", "season", "player_id"], how="left")
    r = pd.DataFrame({"K": df["n_so"], "BB_HBP": df["n_ubb"] + df["n_ibb"] + df["n_hbp"], "1B": df["n_single"],
                      "2B_3B": df["double"] + df["triple"], "HR": df["n_hr"]}).div(df["TBF"], axis=0)
    return df, r


def fit_pitcher_correction(df, rates, mask):
    """투수판 문항 보정. 유형 가중 분포(상대 타석 결과)에서 남는 차이를 구위·제구·체력 문항 백분위로 회귀한다."""
    K = df["type"].nunique()
    probs = df[[f"prob_{k}" for k in range(K)]].to_numpy()
    base = np.zeros((len(df), len(P_TARGETS)))
    for lg in df["league"].unique():
        t = type_tables(lg)["P"]
        m = (df["league"] == lg).to_numpy()
        T = np.column_stack([t[:, 0], t[:, 1], t[:, 2], t[:, 3] + t[:, 4], t[:, 5]])
        base[m] = probs[m] @ T
    X = df[P_ITEMS].to_numpy() - 0.5
    Y = rates[P_TARGETS].to_numpy() - base
    w = np.sqrt(df["TBF"].to_numpy())[:, None]
    m = mask & np.isfinite(Y).all(1)
    B, *_ = np.linalg.lstsq(X[m] * w[m], Y[m] * w[m], rcond=None)
    r2 = {}
    pred = base + X @ B
    for j, t in enumerate(P_TARGETS):
        ok = ~mask & np.isfinite(Y[:, j])
        if not ok.any():
            continue
        yy, pw = rates[t].to_numpy()[ok], df["TBF"].to_numpy()[ok]
        ss = lambda e: np.average(e ** 2, weights=pw)
        r2[t] = {"type_only": 1 - ss(yy - base[ok, j]) / ss(yy - np.average(yy, weights=pw)),
                 "type_items": 1 - ss(yy - pred[ok, j]) / ss(yy - np.average(yy, weights=pw))}
    return B, r2


def apply_pitcher_items(p7, items, B, tri):
    """투수 상대 타석 분포(7범주)에 문항 보정을 더한다. 2·3루타 보정은 KBO 타자의 3루타 비율로 나눈다."""
    adj = (np.asarray(items) - 0.5) @ B
    P = np.array(p7, dtype=float)
    P[:, [0, 1, 2, 5]] += adj[:, [0, 1, 2, 4]]
    P[:, 3] += adj[:, 3] * (1 - tri)
    P[:, 4] += adj[:, 3] * tri
    P[:, :6] = np.clip(P[:, :6], 0.002, None)
    P[:, 6] = np.clip(1 - P[:, :6].sum(1), 0.05, None)
    return P / P.sum(1, keepdims=True)


def score_to_pct(scores):
    """설문 점수(1~5, 평가자 평균)를 백분위로 바꾼다. 5등분의 가운데로 보낸다(3점 = 0.5)."""
    return (np.asarray(scores, dtype=float) - 0.5) / 5


def load_item_correction():
    z = json.loads((SIMDIR / "item_correction.json").read_text(encoding="utf-8"))
    return np.array(z["B"]), np.array(z["pitcher"]["B"])


# 검증: 프로 수준으로 KBO 리그 평균 타선과 팀 타선의 득점을 재현하는지 본다. 실제 득점은 플레이별 기록의 9이닝당 득점이다.
def season_rates(df):
    s = df[["PA", "n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "n_double", "n_triple", "n_hr", "sb", "cs"]].sum() if df.ndim == 2 else df
    P = np.array([s["n_so"], s["n_ubb"] + s["n_ibb"] + s["n_hbp"], s["n_single"], s["n_double"], s["n_triple"], s["n_hr"]]) / s["PA"]
    on1 = s["n_single"] + s["n_ubb"] + s["n_ibb"] + s["n_hbp"]
    return np.append(P, 1 - P.sum()), (s["sb"] + s["cs"]) / max(on1, 1), s["sb"] / max(s["sb"] + s["cs"], 1)


def actual_runs_per9():
    ev = events()
    ev["season"] = ev["game_date"].str[:4].astype(int)
    ev["team"] = np.where(ev["bat_home"] == 1, ev["home_team"], ev["away_team"])
    hi = ev.groupby(["season", "team", "game_pk", "inning"])["runs_scored"].sum().reset_index()
    team = hi.groupby(["season", "team"])["runs_scored"].mean() * 9
    league = hi.groupby("season")["runs_scored"].mean() * 9
    return league, team


def validate(n_games=20000):
    OUT.mkdir(parents=True, exist_ok=True)
    eng = Engine(level="pro")
    df, rates = hitter_rates()
    train = ((df["league"] == "MLB") & (df["season"] <= 2022)).to_numpy()
    B_tr, r2 = fit_item_correction(df, rates, train)
    hs = pd.read_csv(ROOT / "data/processed/features/hitter_season.csv", dtype={"player_id": str}, low_memory=False)
    hs = hs[(hs["league"] == "KBO") & (hs["season"] >= 2023)]
    lg_act, team_act = actual_runs_per9()
    lg_rows = []
    for season, g in hs.groupby("season"):
        P, a, s = season_rates(g)
        m, se, _ = expected_runs(eng, np.repeat(P[None], 9, 0), np.full(9, a), np.full(9, s), n_games)
        lg_rows.append({"season": season, "sim_R_per_9": m, "se": se, "actual_R_per_9": lg_act[season]})
    lg = pd.DataFrame(lg_rows)
    lg.to_csv(OUT / "validate_league.csv", index=False)

    # 팀-시즌: 타석이 많은 9명을 세 방식으로 넣는다. 실제 비율, 유형 확률 가중 분포, 유형 가중 + 문항 보정. 타순은 출루율 순.
    tables = type_tables("KBO")
    K = tables["H"].shape[0]
    pc = [f"prob_{k}" for k in range(K)]
    typed = df[df["league"] == "KBO"].set_index(["season", "player_id"])
    team_rows = []
    for (season, team), g in hs.groupby(["season", "team"]):
        if (season, team) not in team_act.index:
            continue
        top = g.sort_values("PA", ascending=False).head(9)
        rows = [season_rates(r) for _, r in top.iterrows()]
        P = np.array([r[0] for r in rows])
        order = np.argsort(-P[:, 1:6].sum(1))
        a_act, s_act = np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
        m_act, _, _ = expected_runs(eng, P[order], a_act[order], s_act[order], n_games // 4)
        keys = list(zip(top["season"], top["player_id"]))
        known = np.array([k in typed.index for k in keys])
        pr = np.array([typed.loc[k, pc].to_numpy(float) if ok else np.full(K, 1 / K) for k, ok in zip(keys, known)])
        it = np.array([typed.loc[k, ITEMS].to_numpy(float) if ok else np.full(len(ITEMS), 0.5) for k, ok in zip(keys, known)])
        P7, a, s = player_inputs(pr, tables)
        m_typ, _, _ = expected_runs(eng, P7[order], a[order], s[order], n_games // 4)
        P7i, ai = apply_items(P7, a, it, B_tr)
        m_itm, _, _ = expected_runs(eng, P7i[order], ai[order], s[order], n_games // 4)
        team_rows.append({"season": season, "team": team, "sim_actual_rates": m_act, "sim_type_mix": m_typ, "sim_type_items": m_itm,
                          "actual_R_per_9": team_act[(season, team)], "typed_players": int(known.sum())})
    tm = pd.DataFrame(team_rows)
    tm.to_csv(OUT / "validate_teams.csv", index=False)
    summ = {"league_sim_mean": lg["sim_R_per_9"].mean(), "league_actual_mean": lg["actual_R_per_9"].mean(),
            "league_max_abs_err_pct": float((lg["sim_R_per_9"] / lg["actual_R_per_9"] - 1).abs().max() * 100),
            "n_team_seasons": len(tm), "item_correction_trained_on": "MLB 2015-2022", "player_R2_KBO_MLB_2023+": r2}
    for c in ["sim_actual_rates", "sim_type_mix", "sim_type_items"]:
        summ[f"team_corr_{c}"] = tm[[c, "actual_R_per_9"]].corr().iloc[0, 1]
        summ[f"team_bias_{c}"] = (tm[c] - tm["actual_R_per_9"]).mean()
    # 선수 결과 분포에 쓸 방식은 실행 전에 정한 규칙으로 고른다: 팀 득점 상관이 0.1 이상 높으면 문항 보정, 아니면 유형 가중만.
    summ["player_mode"] = "type_items" if summ["team_corr_sim_type_items"] - summ["team_corr_sim_type_mix"] >= 0.1 else "type_mix"
    (OUT / "validate_summary.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False), encoding="utf-8")
    # 배포용 보정 계수는 모든 시즌으로 다시 학습한다.
    B_all, _ = fit_item_correction(df, rates, np.ones(len(df), bool))
    pdf, prates = pitcher_rates()
    ptrain = ((pdf["league"] == "MLB") & (pdf["season"] <= 2022)).to_numpy()
    _, pr2 = fit_pitcher_correction(pdf, prates, ptrain)
    PB_all, _ = fit_pitcher_correction(pdf, prates, np.ones(len(pdf), bool))
    summ["pitcher_R2_KBO_MLB_2023+"] = pr2
    (OUT / "validate_summary.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False), encoding="utf-8")
    (SIMDIR / "item_correction.json").write_text(json.dumps({"items": ITEMS, "targets": TARGETS, "B": B_all.round(5).tolist(),
                                                               "trained_on": "KBO 2023-2026, MLB 2015-2025 (model A final types)",
                                                               "player_mode": summ["player_mode"],
                                                               "pitcher": {"items": P_ITEMS, "targets": P_TARGETS, "B": PB_all.round(5).tolist()}},
                                                              indent=1, ensure_ascii=False), encoding="utf-8")
    print(lg.round(3).to_string(index=False))
    print(json.dumps(summ, ensure_ascii=False, indent=1, default=lambda x: round(x, 3)))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rules")
    v = sub.add_parser("validate")
    v.add_argument("--games", type=int, default=20000)
    a = ap.parse_args()
    if a.cmd == "rules":
        ev = events()
        rules = build_rules(ev)
        save_rules(rules)
        pa = ev[ev["is_pa"] == 1]
        oip = pa["events"].map(EVENT_CLASS).isin(["OIP", "ROE", "BUNT"]).sum()
        meta = {"source": "KBO play-by-play 2023-2026", "n_pa": int(len(pa)), "roe_share_pro": float((pa["events"] == "field_error").sum() / oip),
                "n_outcomes": int(len(rules["outcomes"]))}
        (SIMDIR / "rules_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        print(meta)
    else:
        set_roe_pro()
        validate(a.games)


if __name__ == "__main__":
    main()
else:
    if (SIMDIR / "rules_meta.json").exists():
        set_roe_pro()
