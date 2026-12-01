"""갈래 2와 종합: 설문 → 유형 확률 → 시뮬레이터로 타순, 작전 성향, 훈련 우선순위, 투수 운용을 정하고, 설문 잡음에 대한 순위 유지율을 잰다.

흐름
  1. 설문(평가자별 응답)을 부원별 평균 점수로 묶고 모델 B로 유형 확률을 낸다.
  2. 타자는 유형 확률로 가중한 KBO 유형별 타석 결과 분포에 문항 보정(scripts/sim/simulator.py)을 더해 선수별 분포를 만든다.
  3. 선발 9명: 선수 한 명으로 9명을 채운 타선의 9이닝 기대 득점(선수 가치) 상위 9명.
     타순: 규칙 기반 후보 세 개 중 가장 좋은 것에서 출발해 두 자리 맞바꾸기로 기대 득점이 오르지 않을 때까지 고친다.
  4. 작전 성향: 강공(power), 기본(standard), 작전 야구(small)의 기대 득점을 비교한다.
  5. 훈련 우선순위: 선발 9명 × 타격 문항 5개마다 평균 점수를 1점 올렸을 때(최대 5점) 팀 기대 득점이 얼마나 느는지 계산한다.
     투수는 문항을 1점 올렸을 때 9이닝 기대 실점이 얼마나 주는지 계산한다.
  6. 순위 유지율: 응답 하나하나를 −1, 0, +1점 중 하나로 무작위로 바꾼 설문으로 1~5를 다시 돌려, 결론이 같은 비율을 잰다.
  모든 비교는 같은 난수(공통 난수)를 써서 시나리오 사이의 차이가 시뮬레이션 잡음에 덜 흔들리게 한다.

사용법 (저장소 루트에서)
  python scripts/sim/scenarios.py run [--survey data/example/school_survey_example.csv] [--reps 200]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from joblib import Parallel, delayed

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/models"))
sys.path.insert(0, str(ROOT / "scripts/sim"))
import model_b  # noqa: E402
import model_a  # noqa: E402,F401  (팀 유형 지도 객체를 불러올 때 필요)
import simulator as sim  # noqa: E402

OUT = ROOT / "results/scenarios"
SEED = 7
H_ITEMS = ["s_contact", "s_eye", "s_power", "s_hit", "s_speed", "s_aggr", "s_patience"]
P_ITEMS = ["s_stuff", "s_control", "s_stamina", "s_count"]
TRAIN_H = ["s_contact", "s_eye", "s_power", "s_hit", "s_speed"]
TRAIN_P = ["s_stuff", "s_control", "s_stamina"]
ITEM_KO = {"s_contact": "컨택", "s_eye": "선구안", "s_power": "장타력", "s_hit": "안타 생산", "s_speed": "주력", "s_aggr": "초구 공략",
           "s_patience": "공을 오래 봄", "s_stuff": "구위", "s_control": "제구", "s_stamina": "체력", "s_count": "3볼 카운트에 몰림"}
H_TYPE_KO = ["적극 스윙형", "단타·주루형", "장타·삼진형", "선구형"]
P_TYPE_KO = ["선발 볼넷 많은 형", "선발 맞혀 잡는 형", "선발 삼진형 에이스", "불펜 구위형", "불펜 맞혀 잡는 형"]
STRAT_KO = {"power": "강공", "standard": "기본", "small": "작전 야구(번트·도루)"}


class Context:
    def __init__(self, level="school"):
        self.level = level
        self.engine = sim.Engine(level=level)
        self.tables = sim.type_tables("KBO")
        self.B_h, self.B_p = sim.load_item_correction()
        self.bundle = joblib.load(ROOT / "results/models/model_b.joblib")
        h = pd.read_csv(sim.MODEL / "hitter_type_outcomes.csv").query("league == 'KBO'")
        self.tri = (h["3B"] * h["PA"]).sum() / ((h["2B"] + h["3B"]) * h["PA"]).sum()
        tm = ROOT / "results/team_map/team_map.joblib"
        self.team_map = joblib.load(tm) if tm.exists() else None


def mean_scores(survey):
    """평가자별 응답을 부원별 평균 점수로 묶는다(모델 B predict와 같은 묶음)."""
    items = [c for c in H_ITEMS + P_ITEMS if c in survey.columns]
    m = survey.groupby(["code", "group"])[items].mean().reset_index()
    m["rater"] = "mean"
    return m


def players(means, ctx):
    """평균 점수 표(variant 열이 있으면 변형마다)에서 선수별 유형 확률, 타석 결과 분포, 도루 시도율·성공률을 만든다."""
    pr = model_b.predict(means.rename(columns={"code": "_c"}).assign(code=lambda d: d["_c"] + "|" + d.get("variant", "base")), ctx.bundle)
    pr[["code", "variant"]] = pr["code"].str.split("|", expand=True)
    out = {}
    hk, pk = ctx.tables["H"].shape[0], ctx.tables["P"].shape[0]
    h = pr[pr["group"] == "hitter"]
    if len(h):
        probs = h[[f"prob_{k}" for k in range(hk)]].to_numpy()
        P7, att, succ = sim.player_inputs(probs, ctx.tables)
        P7, att = sim.apply_items(P7, att, sim.score_to_pct(h[sim.ITEMS].to_numpy()), ctx.B_h)
        out["hitter"] = h.assign(_i=range(len(h)))[["code", "variant"] + [f"prob_{k}" for k in range(hk)] + ["type"]].reset_index(drop=True)
        out["hitter_P"], out["hitter_att"], out["hitter_succ"] = P7, att, succ
    p = pr[pr["group"] == "pitcher"]
    if len(p):
        probs = p[[f"prob_{k}" for k in range(pk)]].to_numpy()
        P7 = sim.apply_pitcher_items(probs @ ctx.tables["P"], sim.score_to_pct(p[sim.P_ITEMS].to_numpy()), ctx.B_p, ctx.tri)
        out["pitcher"] = p[["code", "variant"] + [f"prob_{k}" for k in range(pk)] + ["type"]].reset_index(drop=True)
        out["pitcher_P"] = P7
    return out


def runs(ctx, P7, att, succ, G, seed, strategy="standard", bunt_ok=None):
    rng = np.random.default_rng(seed)
    return ctx.engine.play(ctx.engine.adjust(P7), att, succ, G, rng, strategy=strategy, bunt_ok=bunt_ok).mean()


def player_values(ctx, P7, att, succ, G, seed):
    return np.array([runs(ctx, np.repeat(P7[i:i + 1], 9, 0), np.repeat(att[i], 9), np.repeat(succ[i], 9), G, seed) for i in range(len(P7))])


def lineup_search(ctx, P7, att, succ, values, G, seed, passes=3, eps=0.003):
    """선발 9명과 타순을 정한다. 규칙 기반 후보 세 개를 비교한 뒤 두 자리 맞바꾸기(최선 개선)를 반복한다."""
    start = np.argsort(-values)[:9]
    obp = P7[:, 1:6].sum(1)
    book_slots = [2, 4, 1, 3, 5, 6, 7, 8, 9]   # 가치 1위 → 2번, 2위 → 4번, 3위 → 1번, 4위 → 3번, 5위 → 5번, 나머지는 순서대로
    book = np.empty(9, int)
    for rank, slot in enumerate(book_slots):
        book[slot - 1] = start[rank]
    cands = {"value_order": start, "obp_order": start[np.argsort(-obp[start])], "book_order": book}
    ev = lambda o: runs(ctx, P7[o], att[o], succ[o], G, seed)
    cand_runs = {k: ev(o) for k, o in cands.items()}
    name = max(cand_runs, key=cand_runs.get)
    best, best_r = cands[name].copy(), cand_runs[name]
    for _ in range(passes):
        trial = []
        for i in range(9):
            for j in range(i + 1, 9):
                o = best.copy()
                o[i], o[j] = o[j], o[i]
                trial.append((ev(o), o))
        r, o = max(trial, key=lambda t: t[0])
        if r <= best_r + eps:
            break
        best, best_r = o, r
    return best, best_r, cand_runs, name


def evaluate(survey, ctx, G=20000, seed=SEED, full=True, mc_check=0):
    """설문 하나로 전체 결론을 낸다. full=False면 순위 유지율 계산에 필요한 값만 낸다."""
    means = mean_scores(survey)
    base = players(means.assign(variant="base"), ctx)
    hit, P7, att, succ = base["hitter"], base["hitter_P"], base["hitter_att"], base["hitter_succ"]
    codes = hit["code"].to_numpy()
    values = player_values(ctx, P7, att, succ, max(G // 5, 2000), seed)
    order, base_runs, cand_runs, start_name = lineup_search(ctx, P7, att, succ, values, G, seed, passes=3 if full else 2)
    res = {"lineup": codes[order].tolist(), "lineup_runs": base_runs, "values": dict(zip(codes, values.round(4)))}

    # 작전 성향: 선발 중 선수 가치가 낮은 세 명에게 번트를 맡긴다.
    low3 = set(np.argsort(values[order])[:3])
    bunt_ok = np.array([i in low3 for i in range(9)])
    res["strategy"] = {s: runs(ctx, P7[order], att[order], succ[order], G, seed, strategy=s, bunt_ok=bunt_ok) for s in sim.STRATEGIES}
    res["best_strategy"] = max(res["strategy"], key=res["strategy"].get)
    if full and mc_check:
        mc_base = runs(ctx, P7[order], att[order], succ[order], mc_check, seed, strategy=res["best_strategy"], bunt_ok=bunt_ok)

    # 훈련 우선순위(타자): 선발 9명 × 문항 5개. 평균 점수 +1(최대 5).
    hm = means[means["group"] == "hitter"].set_index("code")
    var = []
    for c in codes[order]:
        for it in TRAIN_H:
            if hm.loc[c, it] >= 5:
                continue
            row = hm.loc[[c]].reset_index().assign(variant=it)
            row[it] = min(5.0, row[it].iloc[0] + 1)
            var.append(row)
    vp = players(pd.concat(var, ignore_index=True), ctx)
    # 효과는 득점 가치(선형 가중치)로 계산한다. 기준은 선발 9명의 평균 분포이고, 타석 수는 타순 자리마다 다르다.
    eng = ctx.engine
    P8o = eng.adjust(P7[order])
    lw = eng.linear_weights(P8o.mean(0), att[order].mean(), succ[order].mean(), res["best_strategy"])
    n_pa = 9 * lw["pa_per_inning"]
    pa_slot = n_pa / 9 + (4 - np.arange(9)) * 0.11
    rows = []
    pos = {c: i for i, c in enumerate(codes[order])}
    P8v = eng.adjust(vp["hitter_P"])
    for k, r in vp["hitter"].iterrows():
        i = pos[r["code"]]
        row = {"code": r["code"], "item": r["variant"], "slot": i + 1,
               "delta_runs": eng.delta_runs(lw, P8o[i], P8v[k], att[order][i], vp["hitter_att"][k], succ[order][i], pa_slot[i])}
        if full and mc_check:
            Pv, av = P7[order].copy(), att[order].copy()
            Pv[i], av[i] = vp["hitter_P"][k], vp["hitter_att"][k]
            row["delta_runs_mc"] = runs(ctx, Pv, av, succ[order], mc_check, seed, strategy=res["best_strategy"], bunt_ok=bunt_ok) - mc_base
        rows.append(row)
    tr = pd.DataFrame(rows).sort_values("delta_runs", ascending=False).reset_index(drop=True)
    res["training_hitters"] = tr
    if "delta_runs_mc" in tr:
        res["lw_vs_mc"] = {"corr": float(tr[["delta_runs", "delta_runs_mc"]].corr().iloc[0, 1]),
                           "top3_mc": [f"{a}:{b}" for a, b in tr.sort_values("delta_runs_mc", ascending=False)[["code", "item"]].head(3).to_numpy()]}
    res["top3_training"] = [f"{a}:{b}" for a, b in zip(tr["code"].head(3), tr["item"].head(3))]
    # 팀 단위 요약: 문항별 평균 효과(어떤 능력을 키울지)와 선수별 최대 효과(누구를 키울지)
    res["item_effect"] = tr.groupby("item")["delta_runs"].mean().sort_values(ascending=False).round(5).to_dict()
    res["item_focus"] = next(iter(res["item_effect"]))
    res["player_effect"] = tr.groupby("code")["delta_runs"].max().sort_values(ascending=False).round(5).to_dict()
    res["player_top3"] = list(res["player_effect"])[:3]

    # 투수: 9이닝 기대 실점과 문항 +1의 효과
    pit, PP = base["pitcher"], base["pitcher_P"]
    ra = np.array([sim.runs_allowed(ctx.engine, PP[i], ctx.tables, n_games=G // 2, seed=seed)[0] for i in range(len(PP))])
    sp_share = pit[[f"prob_{k}" for k in range(3)]].sum(1).to_numpy()
    res["pitchers"] = pd.DataFrame({"code": pit["code"], "RA9": ra, "starter_prob": sp_share, "type": pit["type"]})
    res["rotation"] = res["pitchers"].sort_values("RA9")["code"].tolist()
    pm = means[means["group"] == "pitcher"].set_index("code")
    pvar = []
    for c in pit["code"]:
        for it in TRAIN_P:
            if pm.loc[c, it] >= 5:
                continue
            row = pm.loc[[c]].reset_index().assign(variant=it)
            row[it] = min(5.0, row[it].iloc[0] + 1)
            pvar.append(row)
    pv = players(pd.concat(pvar, ignore_index=True), ctx)
    # 투수 문항 효과도 득점 가치로 계산한다. 기준은 그 투수의 원래 분포이고, 타석 수는 9이닝 동안 상대하는 타자 수다.
    PP8 = eng.adjust(PP)
    lws = {c: eng.linear_weights(PP8[i], ctx.tables["lg_sb_att"], ctx.tables["lg_sb_succ"]) for i, c in enumerate(pit["code"])}
    pidx = {c: i for i, c in enumerate(pit["code"])}
    PV8 = eng.adjust(pv["pitcher_P"])
    prow = []
    for k, r in pv["pitcher"].iterrows():
        i, lwi = pidx[r["code"]], lws[r["code"]]
        prow.append({"code": r["code"], "item": r["variant"],
                     "delta_RA9": 9 * lwi["pa_per_inning"] * float((PV8[k] - PP8[i]) @ lwi["rv"])})
    res["training_pitchers"] = pd.DataFrame(prow).sort_values("delta_RA9").reset_index(drop=True)
    res["pitcher_focus"] = res["training_pitchers"].groupby("item")["delta_RA9"].mean().idxmin()

    # 갈래 1의 팀 유형: 타자 전원과 투수 전원의 유형 확률 평균을 팀 유형 지도에 놓는다.
    if ctx.team_map is not None:
        hk, pk = ctx.tables["H"].shape[0], ctx.tables["P"].shape[0]
        prof = np.concatenate([hit[[f"prob_{k}" for k in range(hk)]].mean().to_numpy(), pit[[f"prob_{k}" for k in range(pk)]].mean().to_numpy()])
        tp = model_a.node_proba(ctx.team_map["node"], prof[None])[0]
        res["team_type"], res["team_type_prob"] = int(tp.argmax()), tp.round(4).tolist()
    if full:
        res["hitters"], res["hitter_P"], res["order_idx"] = hit, P7, order
        res["lineup_candidates"], res["lineup_start"] = cand_runs, start_name
        res["pitcher_table"], res["pitcher_P"] = pit, PP
    return res


def perturb(survey, rng):
    """응답 하나하나를 −1, 0, +1점 중 하나로 바꾼다(1~5 범위 유지)."""
    s = survey.copy()
    for c in [c for c in H_ITEMS + P_ITEMS if c in s.columns]:
        m = s[c].notna()
        s.loc[m, c] = np.clip(s.loc[m, c] + rng.integers(-1, 2, m.sum()), 1, 5)
    return s


def _rep(survey, i, G, level):
    import torch
    torch.set_num_threads(1)
    ctx = Context(level)
    r = evaluate(perturb(survey, np.random.default_rng([SEED, i])), ctx, G=G, seed=SEED + i, full=False)
    return {"rep": i, "lineup": r["lineup"], "top3": r["top3_training"], "top1": r["top3_training"][0],
            "best_strategy": r["best_strategy"], "rotation": r["rotation"], "pitcher_focus": r["pitcher_focus"],
            "team_type": r.get("team_type"), "strategy_runs": r["strategy"], "item_focus": r["item_focus"],
            "item_rank": list(r["item_effect"]), "player_top3": r["player_top3"]}


def retention(base, reps):
    """기본 결론이 잡음 설문에서도 유지되는 비율."""
    n = len(reps)
    top3 = set(base["top3_training"])
    lineup = base["lineup"]
    out = {"n_reps": n,
           "top1_training_same": np.mean([r["top1"] == base["top3_training"][0] for r in reps]),
           "top1_training_in_top3": np.mean([base["top3_training"][0] in r["top3"] for r in reps]),
           "top3_training_each_in_top3": {t: float(np.mean([t in r["top3"] for r in reps])) for t in base["top3_training"]},
           "top3_overlap_mean": float(np.mean([len(top3 & set(r["top3"])) / 3 for r in reps])),
           "starters_same_share": float(np.mean([len(set(lineup) & set(r["lineup"])) / 9 for r in reps])),
           "top_order_1to4_same_set": float(np.mean([set(lineup[:4]) == set(r["lineup"][:4]) for r in reps])),
           "slot_agreement": float(np.mean([np.mean([a == b for a, b in zip(lineup, r["lineup"])]) for r in reps])),
           "best_strategy_same": float(np.mean([r["best_strategy"] == base["best_strategy"] for r in reps])),
           "ace_same": float(np.mean([r["rotation"][0] == base["rotation"][0] for r in reps])),
           "pitcher_focus_same": float(np.mean([r["pitcher_focus"] == base["pitcher_focus"] for r in reps]))}
    out["item_focus_same"] = float(np.mean([r["item_focus"] == base["item_focus"] for r in reps]))
    out["item_top2_same_set"] = float(np.mean([set(r["item_rank"][:2]) == set(list(base["item_effect"])[:2]) for r in reps]))
    out["player_top3_each"] = {c: float(np.mean([c in r["player_top3"] for r in reps])) for c in base["player_top3"]}
    sd = [r["strategy_runs"]["standard"] - r["strategy_runs"]["small"] for r in reps]
    out["small_worse_than_standard"] = float(np.mean([d > 0 for d in sd]))
    out["standard_minus_small_mean"] = float(np.mean(sd))
    pw = [r["strategy_runs"]["power"] - r["strategy_runs"]["standard"] for r in reps]
    out["power_minus_standard_mean"], out["power_minus_standard_sd"] = float(np.mean(pw)), float(np.std(pw))
    if base.get("team_type") is not None:
        out["team_type_same"] = float(np.mean([r["team_type"] == base["team_type"] for r in reps]))
    # 강공과 작전 야구의 득점 차이가 잡음 속에서 어느 쪽으로 나오는지
    out["strategy_win_share"] = {s: float(np.mean([r["best_strategy"] == s for r in reps])) for s in sim.STRATEGIES}
    tr = pd.Series([t for r in reps for t in r["top3"]]).value_counts() / n
    out["most_frequent_top3"] = tr.head(6).round(3).to_dict()
    return out


def save(base, pro, ret, survey_path, cfg):
    OUT.mkdir(parents=True, exist_ok=True)
    hit, P7, order = base["hitters"], base["hitter_P"], base["order_idx"]
    hk = len([c for c in hit.columns if c.startswith("prob_")])
    pl = hit[["code"] + [f"prob_{k}" for k in range(hk)] + ["type"]].copy()
    pl["type_ko"] = [H_TYPE_KO[t] for t in pl["type"]]
    pl["value_runs_per9"] = pl["code"].map(base["values"])
    for j, c in enumerate(["K", "BB_HBP", "1B", "2B", "3B", "HR", "OIP"]):
        pl[f"pa_{c}"] = P7[:, j]
    pl.round(4).to_csv(OUT / "hitters.csv", index=False, encoding="utf-8-sig")
    lu = pd.DataFrame({"slot": range(1, 10), "code": base["lineup"]}).merge(pl[["code", "type_ko", "value_runs_per9"]], on="code")
    lu.to_csv(OUT / "lineup.csv", index=False, encoding="utf-8-sig")
    pd.Series(base["lineup_candidates"]).rename("runs_per9").to_csv(OUT / "lineup_candidates.csv", encoding="utf-8-sig")
    pd.DataFrame([{"level": lv, "strategy": s, "runs_per9": r} for lv, b in [("school", base), ("pro", pro)] for s, r in b["strategy"].items()]) \
        .to_csv(OUT / "strategy.csv", index=False, encoding="utf-8-sig")
    tr = base["training_hitters"].assign(item_ko=lambda d: d["item"].map(ITEM_KO))
    tr.round(4).to_csv(OUT / "training_hitters.csv", index=False, encoding="utf-8-sig")
    pt = base["pitchers"].assign(type_ko=lambda d: [P_TYPE_KO[t] for t in d["type"]])
    pt.round(4).to_csv(OUT / "pitchers.csv", index=False, encoding="utf-8-sig")
    base["training_pitchers"].assign(item_ko=lambda d: d["item"].map(ITEM_KO)).round(4).to_csv(OUT / "training_pitchers.csv", index=False, encoding="utf-8-sig")
    summary = {"survey": str(Path(survey_path).relative_to(ROOT)), "level": "school", "config": cfg,
               "lineup": base["lineup"], "lineup_runs_per9": base["lineup_runs"], "lineup_start_candidate": base["lineup_start"],
               "strategy_runs_per9": base["strategy"], "best_strategy": base["best_strategy"],
               "top3_training": base["top3_training"], "item_effect": base["item_effect"], "item_focus": base["item_focus"],
               "player_effect": base["player_effect"], "player_top3": base["player_top3"], "rotation": base["rotation"], "pitcher_focus": base["pitcher_focus"],
               "team_type": base.get("team_type"), "team_type_prob": base.get("team_type_prob"),
               "pro_level": {"lineup": pro["lineup"], "best_strategy": pro["best_strategy"], "strategy_runs_per9": pro["strategy"],
                             "top3_training": pro["top3_training"], "item_focus": pro["item_focus"], "item_effect": pro["item_effect"],
                             "rotation": pro["rotation"], "pitcher_focus": pro["pitcher_focus"]},
               "training_linear_vs_mc": base.get("lw_vs_mc"), "retention": ret}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    (OUT / "team_direction.md").write_text(direction_md(json.loads(json.dumps(summary, default=float)), lu, tr, pt), encoding="utf-8")
    return summary


def direction_md(s, lu, tr, pt):
    """종합 방향 한 장. 저장된 summary.json과 표만으로 만든다. 예시 설문이면 예시임을 밝힌다."""
    ret = s["retention"]
    ok = lambda v: "방향으로 제시" if v >= 0.8 else "참고"
    ex = "example" in s["survey"]
    L = ["# 팀 방향 요약" + (" (예시 설문)" if ex else ""), ""]
    if ex:
        L += ["실제 부원 설문이 아니라 `scripts/data/example_survey.py`가 만든 가상 야구부(타자 12명, 투수 5명)의 결과다.", ""]
    L += [f"설문 잡음 실험은 응답 하나하나를 −1·0·+1점 중 하나로 바꾼 설문 {ret['n_reps']}개로 계산했다. 유지율이 80% 이상인 결론만 방향으로 제시하고 "
          "나머지는 참고로 둔다(계획서 v2의 기준). 모든 결론은 \"설문 점수와 프로 백분위의 대응이 맞다면\"이라는 조건과 학교 수준 가정 아래의 값이다.", ""]
    tt = s.get("team_type")
    if tt is not None:
        name = ["선구·장타형 타선과 삼진형 선발이 많은 팀(프로에서 득점이 평균보다 4% 많은 쪽)",
                "적극 타격·단타형 타선과 맞혀 잡는 선발이 많은 팀(득점이 평균보다 4% 적은 쪽)"][tt]
        v = ret.get("team_type_same", float("nan"))
        L += ["## 1. 팀 유형", f"- {name}에 가깝다. 확률 {s['team_type_prob'][tt]:.2f}, 유지 {v:.0%} → {ok(v)}.", ""]
    L += ["## 2. 추천 타순",
          f"- 9이닝 기대 득점 {s['lineup_runs_per9']:.2f}점(학교 수준). 선발 9명은 유지 {ret['starters_same_share']:.0%} → {ok(ret['starters_same_share'])}.",
          f"- 1~4번의 구성은 유지 {ret['top_order_1to4_same_set']:.0%}, 자리별 일치는 {ret['slot_agreement']:.0%} → 참고. 타순 후보 사이의 기대 득점 차이가 0.1점 안쪽으로 작아 설문이 조금만 바뀌어도 순서가 바뀐다.", ""]
    L += ["| 타순 | 부원 | 유형 |", "| --- | --- | --- |"] + [f"| {r['slot']} | {r['code']} | {r['type_ko']} |" for _, r in lu.iterrows()] + [""]
    st = s["strategy_runs_per9"]
    L += ["## 3. 작전 성향",
          f"- 번트·도루를 늘리는 작전 야구는 기본보다 9이닝 기대 득점이 {ret['standard_minus_small_mean']:.2f}점 낮다. 유지 {ret['small_worse_than_standard']:.0%} → {ok(ret['small_worse_than_standard'])}.",
          f"- 강공과 기본은 차이가 {ret['power_minus_standard_mean']:+.2f}점(표준편차 {ret['power_minus_standard_sd']:.2f})으로 구별되지 않는다. 기본이 가장 높은 비율 {ret['best_strategy_same']:.0%} → 참고.",
          "- (" + ", ".join(f"{STRAT_KO[k]} {v:.2f}" for k, v in st.items()) + f"). 프로 수준 가정에서도 가장 높은 것은 {STRAT_KO[s['pro_level']['best_strategy']]}.", ""]
    ie = list(s["item_effect"].items())
    L += ["## 4. 우선 훈련 항목",
          f"- 능력 단위: 선발 9명의 평균 효과가 큰 문항은 {ITEM_KO[ie[0][0]]}({ie[0][1]:+.3f}), {ITEM_KO[ie[1][0]]}({ie[1][1]:+.3f}) 순이다. "
          f"상위 두 문항의 구성 유지 {ret['item_top2_same_set']:.0%} → {ok(ret['item_top2_same_set'])}. 1위 유지 {ret['item_focus_same']:.0%}.",
          "- 선수 × 문항 단위 상위 3개는 아래와 같다. 효과의 차이가 작아 잡음 속 유지율이 80%에 못 미치므로 참고로 둔다.", "",
          "| 순위 | 부원 | 문항 | 기대 득점 증가(9이닝) | 잡음 속 상위 3위 유지 |", "| --- | --- | --- | --- | --- |"]
    for i, (_, r) in enumerate(tr.head(3).iterrows()):
        key = f"{r['code']}:{r['item']}"
        L.append(f"| {i + 1} | {r['code']} | {ITEM_KO[r['item']]} | {r['delta_runs']:+.3f} | {ret['top3_training_each_in_top3'].get(key, float('nan')):.0%} |")
    L += ["", f"- 프로 수준 가정으로 돌리면 상위 3개가 모두 장타력({', '.join(s['pro_level']['top3_training'])})으로 바뀐다. "
          "학교 수준 가정에서 볼넷과 삼진의 비중이 커지기 때문이며, 기록지로 수준을 맞추기 전까지는 이 차이를 함께 적는다.", ""]
    L += ["## 5. 투수 운용", "- 9이닝 기대 실점 순: " + ", ".join(f"{r['code']}({r['RA9']:.2f}, {r['type_ko']})" for _, r in pt.sort_values('RA9').iterrows()),
          f"- 1선발 {s['rotation'][0]}: 유지 {ret['ace_same']:.0%} → {ok(ret['ace_same'])}.",
          f"- 투수진 공통으로 1점 올렸을 때 실점이 가장 많이 주는 문항은 {ITEM_KO[s['pitcher_focus']]}: 유지 {ret['pitcher_focus_same']:.0%} → {ok(ret['pitcher_focus_same'])}.", ""]
    return "\n".join(L) + "\n"


def report():
    """저장된 결과로 team_direction.md를 다시 만든다."""
    s = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    lu = pd.read_csv(OUT / "lineup.csv")
    tr = pd.read_csv(OUT / "training_hitters.csv")
    pt = pd.read_csv(OUT / "pitchers.csv")
    (OUT / "team_direction.md").write_text(direction_md(s, lu, tr, pt), encoding="utf-8")
    print((OUT / "team_direction.md").read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--survey", default=str(ROOT / "data/example/school_survey_example.csv"))
    r.add_argument("--reps", type=int, default=200)
    r.add_argument("--games", type=int, default=20000)
    r.add_argument("--rep-games", type=int, default=4000)
    r.add_argument("--jobs", type=int, default=os.cpu_count())
    r.add_argument("--mc-games", type=int, default=100000, help="훈련 효과 선형 근사를 몬테카를로로 확인할 때의 경기 수(0이면 생략)")
    sub.add_parser("report")
    a = ap.parse_args()
    if a.cmd == "report":
        report()
        return
    t0 = time.time()
    survey = pd.read_csv(a.survey)
    base = evaluate(survey, Context("school"), G=a.games, mc_check=a.mc_games)
    print("기본:", base["lineup"], round(base["lineup_runs"], 3), base["best_strategy"], base["top3_training"], base["rotation"], f"{time.time() - t0:.0f}s", flush=True)
    pro = evaluate(survey, Context("pro"), G=a.games)
    print("프로 수준:", pro["best_strategy"], pro["top3_training"], flush=True)
    reps = Parallel(n_jobs=a.jobs, backend="loky")(delayed(_rep)(survey, i, a.rep_games, "school") for i in range(a.reps))
    ret = retention(base, reps)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(reps).to_json(OUT / "noise_reps.json", orient="records", force_ascii=False, indent=0)
    cfg = {"games": a.games, "rep_games": a.rep_games, "reps": a.reps, "seconds": round(time.time() - t0)}
    s = save(base, pro, ret, a.survey, cfg)
    print(json.dumps(s["retention"], ensure_ascii=False, indent=1, default=float))
    print((OUT / "team_direction.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
