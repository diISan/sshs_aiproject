"""부원마다 유형과 문항 프로필이 비슷하면서 성적이 리그 상위 20%인 프로 선수-시즌(롤모델)을 찾고, 무엇을 키우면 되는지 제시한다.

사용법 (저장소 루트에서)
  python scripts/models/role_model.py run [--probs data/processed/model/school_type_probs_example.csv]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/models"))
sys.path.insert(0, str(ROOT / "scripts/sim"))
import model_b  # noqa: E402
import simulator as sim  # noqa: E402

MODEL = ROOT / "data/processed/model"
FEAT = ROOT / "data/processed/features"
OUT = ROOT / "results/role_models"
ITEMS = {"hitter": ["s_contact", "s_eye", "s_power", "s_hit", "s_speed", "s_aggr", "s_patience"],
         "pitcher": ["s_stuff", "s_control", "s_stamina", "s_count"]}
# 발전 방향으로 제시하는 능력 문항이며, 초구 공략, 공을 오래 봄, 3볼 카운트는 스타일을 맞추는 데만 쓴다.
TRAIN = {"hitter": ["s_contact", "s_eye", "s_power", "s_hit", "s_speed"], "pitcher": ["s_stuff", "s_control", "s_stamina"]}
ITEM_KO = {"s_contact": "컨택", "s_eye": "선구안", "s_power": "장타력", "s_hit": "안타 생산", "s_speed": "주력", "s_aggr": "초구 공략",
           "s_patience": "공을 오래 봄", "s_stuff": "구위", "s_control": "제구", "s_stamina": "체력", "s_count": "3볼 카운트"}
TYPE_KO = {"hitter": ["적극 스윙형", "단타·주루형", "장타·삼진형", "선구형"],
           "pitcher": ["선발 볼넷 많은 형", "선발 맞혀 잡는 형", "선발 삼진형 에이스", "불펜 구위형", "불펜 맞혀 잡는 형"]}
TOP, N_ROLE = 0.8, 3
# 롤모델 후보의 최소 표본으로, 우연히 성적이 좋았던 짧은 시즌을 거른다.
MIN_N = {"hitter": 350, "pitcher": 250}


def run_values():
    """KBO 평균 타자 기준으로 결과별 득점 가치와 도루 성공, 실패의 가치를 상태 전이표에서 계산한다."""
    eng = sim.Engine(level="pro")
    t = sim.type_tables("KBO")
    lw = eng.linear_weights(eng.adjust(t["H"].mean(0)[None])[0], t["lg_sb_att"], t["lg_sb_succ"])
    return lw["rv"][:7], {"SB": lw["steal_value"](1.0), "CS": lw["steal_value"](0.0)}


def pro_table(group, rv, steal):
    """모델 A 유형 표에 추가 문항, 파크 보정 비율, 가치, 기록 요약을 붙인다."""
    df, K, _ = model_b.load(group)
    feat = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    if group == "hitter":
        f = feat[["league", "season", "player_id", "so", "ubb", "ibb", "hbp", "single", "double", "triple", "hr", "AB", "H", "sb", "cs"]]
        df = df.merge(f, on=["league", "season", "player_id"], how="left", suffixes=("", "_r"))
        # 도루는 타석당 (성공 × 성공 가치 + 실패 × 실패 가치)를 한 열로 더한다.
        stl = (df["sb"].fillna(0) * steal["SB"] + df["cs"].fillna(0) * steal["CS"]) / df["PA"]
        R = np.column_stack([df["so"], df["ubb"] + df["ibb"] + df["hbp"], df["single"], df["double"], df["triple"], df["hr"], stl])
        w = np.append(rv[:6] - rv[6], 1.0)
        df["AVG"], df["OBP_like"] = df["H"] / df["AB"], R[:, 1:6].sum(1)
    else:
        f = feat[["league", "season", "player_id", "so", "ubb", "ibb", "hbp", "single", "xbh", "hr", "IPouts", "G", "GS"]]
        df = df.merge(f, on=["league", "season", "player_id"], how="left", suffixes=("", "_r"))
        R = np.column_stack([df["so"], df["ubb"] + df["ibb"] + df["hbp"], df["single"], df["xbh"], df["hr"]])
        rv2 = np.array([rv[0], rv[1], rv[2], (rv[3] * 0.9 + rv[4] * 0.1), rv[5]])
        w = -(rv2 - rv[6])
        df["IP"] = df["IPouts"] / 3
    # 리그, 시즌 평균 대비 600타석당 득점 기여를 계산하며, 인플레이 아웃은 나머지로 두어 득점 가치의 차이로 셈한다.
    n = df["PA"] if group == "hitter" else df["TBF"]
    Rc = R.copy()
    for (lg, s), idx in df.groupby(["league", "season"]).groups.items():
        i = df.index.get_indexer(idx)
        Rc[i] = R[i] - np.average(R[i], axis=0, weights=n.iloc[i])
    df["value600"] = 600 * (Rc @ w)
    df["value_pct"] = df.groupby(["league", "season"])["value600"].rank(pct=True)
    return df, K


def similarity(p_m, x_m, P, X):
    """유형 겹침(바타차리야 계수)과 문항 프로필 모양(평균을 뺀 코사인)을 반씩 섞는다."""
    bc = np.sqrt(np.clip(P, 0, 1) * np.clip(p_m, 0, 1)).sum(1)
    a = x_m - x_m.mean()
    B = X - X.mean(1, keepdims=True)
    cos = (B @ a) / (np.linalg.norm(B, axis=1) * np.linalg.norm(a) + 1e-9)
    return 0.5 * bc + 0.5 * (cos + 1) / 2, bc, cos


def growth_model(df, group, K):
    """같은 선수의 연속 두 시즌에서 유형별로 문항 변화와 가치 변화의 관계를 능형 회귀로 학습한다(선수 단위 교차 검증 R²도 낸다)."""
    items = TRAIN[group]
    a = df[["league", "season", "player_id", "type", "value600"] + items]
    b = a.assign(season=a["season"] - 1)
    pair = a.merge(b, on=["league", "season", "player_id"], suffixes=("", "_next"))
    rows, coefs = [], {}
    for t in range(K):
        g = pair[pair["type"] == t]
        X = (g[[f"{c}_next" for c in items]].to_numpy() - g[items].to_numpy()) / 0.2   # 설문 1점 = 백분위 0.2
        y = g["value600_next"].to_numpy() - g["value600"].to_numpy()
        m = RidgeCV(alphas=np.logspace(-2, 3, 12)).fit(X, y)
        pred = cross_val_predict(RidgeCV(alphas=np.logspace(-2, 3, 12)), X, y, groups=g["player_id"], cv=GroupKFold(5))
        r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        coefs[t] = dict(zip(items, m.coef_))
        rows.append({"group": group, "type": t, "type_ko": TYPE_KO[group][t], "n_pairs": len(g), "cv_R2": r2,
                     **{f"per_point_{c}": v for c, v in zip(items, m.coef_)}})
    return coefs, pd.DataFrame(rows)


def recommend(member, df, K, group, coefs):
    """부원 한 명의 롤모델 3명, 가까운 목표 1명, 문항별 발전 방향을 낸다."""
    items = ITEMS[group]
    p_m = member[[f"prob_{k}" for k in range(K)]].to_numpy(float)
    x_m = sim.score_to_pct(member[items].to_numpy(float))
    t_m = int(p_m.argmax())
    P = df[[f"prob_{k}" for k in range(K)]].to_numpy()
    X = df[items].to_numpy()
    s, bc, cos = similarity(p_m, x_m, P, X)
    d = df.assign(similarity=s, type_overlap=bc, profile_cos=cos)
    n = d["PA"] if group == "hitter" else d["TBF"]
    ideal = d[(d["value_pct"] >= TOP) & (d["type"] == t_m) & (n >= MIN_N[group])].sort_values("similarity", ascending=False)
    # 선수마다 가장 비슷한 시즌 하나만 두고 KBO 둘, MLB 하나를 우선하며, 모자라면 다른 리그로 채운다.
    uniq = ideal.drop_duplicates("player_id")
    kbo, mlb = uniq[uniq["league"] == "KBO"], uniq[uniq["league"] == "MLB"]
    first = pd.concat([kbo.head(N_ROLE - 1), mlb.head(1)])
    rest = uniq.drop(first.index).head(N_ROLE - len(first))
    roles = pd.concat([first, rest]).sort_values("similarity", ascending=False).assign(kind="롤모델")
    tr = TRAIN[group]
    near_pool = ideal[ideal["similarity"] >= ideal["similarity"].quantile(0.7)].copy()
    near_pool["raise_points"] = (np.clip(near_pool[tr].to_numpy() - x_m[[items.index(c) for c in tr]], 0, None) / 0.2).sum(1)
    near = near_pool.sort_values("raise_points").head(1).assign(kind="가까운 목표")
    picks = pd.concat([roles, near])
    # 발전 방향의 우선순위는 가까운 목표와의 문항 차이(최대 2점)에 그 유형에서 1점의 가치를 곱한 값이다.
    tgt = near.iloc[0]
    dev = []
    for c in tr:
        cur = member[c]
        gap_pts = float(np.clip((tgt[c] - x_m[items.index(c)]) / 0.2, 0, 2))
        per = coefs[t_m][c]
        dev.append({"code": member["code"], "item": c, "item_ko": ITEM_KO[c], "current_score": round(float(cur), 2),
                    "target_score": round(min(5.0, float(cur) + gap_pts), 2), "gap_points": round(gap_pts, 2),
                    "value_per_point": per, "priority": gap_pts * max(per, 0)})
    dev = pd.DataFrame(dev)
    # 이미 목표에 닿은 부원은 5점이 아닌 문항 중 1점의 가치가 가장 큰 문항을 1점 올리는 것으로 둔다.
    if dev["priority"].max() <= 0:
        room = dev[dev["current_score"] < 5].sort_values("value_per_point", ascending=False)
        if len(room):
            i = room.index[0]
            dev.loc[i, "target_score"] = min(5.0, dev.loc[i, "current_score"] + 1)
            dev.loc[i, "gap_points"] = dev.loc[i, "target_score"] - dev.loc[i, "current_score"]
            dev.loc[i, "priority"] = dev.loc[i, "gap_points"] * max(dev.loc[i, "value_per_point"], 0)
    dev = dev.sort_values("priority", ascending=False)
    return t_m, picks, dev


def stat_line(r, group):
    """시연과 표에 보일 시즌 기록 한 줄을 만든다."""
    if group == "hitter":
        return f"{int(r['PA'])}타석 타율 {r['AVG']:.3f} 홈런 {r['hr'] * r['PA']:.0f} 볼넷+사구 {(r['ubb'] + r['ibb'] + r['hbp']) * r['PA']:.0f} 삼진 {r['so'] * r['PA']:.0f} 도루 {r['sb']:.0f}"
    return f"{r['IP']:.0f}이닝 {int(r['G'])}경기({int(r['GS'])}선발) 삼진 {r['so'] * r['TBF']:.0f} 볼넷+사구 {(r['ubb'] + r['ibb'] + r['hbp']) * r['TBF']:.0f} 피홈런 {r['hr'] * r['TBF']:.0f}"


def main():
    """타자와 투수마다 성장 모델을 학습하고 부원별 롤모델과 발전 방향을 저장한다."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--probs", default=str(MODEL / "school_type_probs_example.csv"))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    sim.set_roe_pro()
    rv, steal = run_values()
    members = pd.read_csv(a.probs)
    all_picks, all_dev, growth = [], [], []
    for group in ["hitter", "pitcher"]:
        df, K = pro_table(group, rv, steal)
        coefs, gt = growth_model(df, group, K)
        growth.append(gt)
        for _, m in members[members["group"] == group].iterrows():
            t_m, picks, dev = recommend(m, df, K, group, coefs)
            picks = picks.assign(code=m["code"], group=group, member_type=TYPE_KO[group][t_m])
            picks["type_ko"] = [TYPE_KO[group][t] for t in picks["type"]]
            picks["stat_line"] = [stat_line(rr, group) for _, rr in picks.iterrows()]
            all_picks.append(picks)
            all_dev.append(dev.assign(group=group, member_type=TYPE_KO[group][t_m]))
    keep = ["code", "group", "member_type", "kind", "league", "season", "name", "team", "type_ko", "similarity", "type_overlap",
            "profile_cos", "value600", "value_pct", "stat_line"]
    picks = pd.concat(all_picks, ignore_index=True)
    item_cols = [c for c in ITEMS["hitter"] + ITEMS["pitcher"] if c in picks.columns]
    pk = picks[keep + item_cols].copy()
    pk[item_cols] = pk[item_cols] * 5 + 0.5   # 백분위를 설문 점수 눈금(1~5)으로 바꿔 부원 점수와 나란히 본다
    pk.round(3).to_csv(OUT / "role_models.csv", index=False, encoding="utf-8-sig")
    dev = pd.concat(all_dev, ignore_index=True)
    dev.round(3).to_csv(OUT / "development.csv", index=False, encoding="utf-8-sig")
    gt = pd.concat(growth, ignore_index=True)
    gt.round(3).to_csv(OUT / "growth_model.csv", index=False, encoding="utf-8-sig")
    (OUT / "run_values.json").write_text(json.dumps({**dict(zip(["K", "BB_HBP", "1B", "2B", "3B", "HR", "OIP"], rv.round(4).tolist())),
                                                     **{k: round(v, 4) for k, v in steal.items()}}, ensure_ascii=False), encoding="utf-8")
    print(gt.round(2).to_string(index=False))
    for code in members["code"]:
        p = pk[pk["code"] == code]
        d = dev[dev["code"] == code].head(2)
        print(f"\n[{code}] {p['member_type'].iloc[0]}")
        for _, rr in p.iterrows():
            print(f"  {rr['kind']}: {rr['league']} {rr['season']} {rr['name']}({rr['team']}) {rr['type_ko']} 비슷함 {rr['similarity']:.2f} 가치 상위 {max(1 - rr['value_pct'], 0.01):.0%} | {rr['stat_line']}")
        d = d[d["priority"] > 0]
        print("  발전: " + ", ".join(f"{x.item_ko} {x.current_score:.1f}→{x.target_score:.1f}" for x in d.itertuples()))


if __name__ == "__main__":
    main()
