"""모델 B: 야구부 설문(1~5점)을 모델 A의 유형 확률로 바꾼다.

프로 선수에게는 설문이 없으므로, 리그·시즌 안 백분위에서 평가자 오차가 들어간 가상 설문을 만들어 학습한다.
2022년 이전 시즌으로 학습하고 2023년 이후 시즌으로 평가한다. 방법과 결과는 docs/model_b.md에 있다.

사용법 (저장소 루트에서)
  python scripts/models/model_b.py run              # 문항 묶음 × 모델 × 시드 평가, results/model_b/에 저장
  python scripts/models/model_b.py figures          # 그림
  python scripts/models/model_b.py final            # 모든 시즌으로 다시 학습해 results/models/model_b.joblib 저장
  python scripts/models/model_b.py predict --survey data/raw/school/survey.csv   # 실제 설문을 유형 확률로 변환

설문 파일 형식(predict): 한 행이 평가자 한 명의 응답이다. 열은 code(익명 코드), group(hitter/pitcher), rater(self/peer/coach)와 문항 열
(타자 s_contact, s_eye, s_power, s_hit, s_speed[, s_aggr, s_patience], 투수 s_stuff, s_control, s_stamina[, s_count]).
"""
import argparse
import copy
import json
import os
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from joblib import Parallel, delayed
from scipy.optimize import minimize_scalar
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "data/processed/model"
FEAT = ROOT / "data/processed/features"
OUT = ROOT / "results/model_b"
TEST_FROM = 2023
SEED = 0
warnings.filterwarnings("ignore", category=UserWarning)

# 설문 문항. 기본 문항은 모델 A의 finalize가 만든 s_* 열(docs/survey/README.md 대응표)이다.
# 추가 후보 문항은 스윙 성향(타자)과 볼카운트(투수)로, 기본 문항으로 갈리지 않는 유형 쌍을 가르는 축에서 골랐다(docs/model_b.md 1절).
BASE = {"hitter": ["s_contact", "s_eye", "s_power", "s_hit", "s_speed"], "pitcher": ["s_stuff", "s_control", "s_stamina"]}
EXTRA = {"hitter": {"s_aggr": "first_swing_pct", "s_patience": "pitches_pa_pct"}, "pitcher": {"s_count": "three_ball_pct"}}
ITEM_SETS = {
    "hitter": {"H5": BASE["hitter"], "H6": BASE["hitter"] + ["s_aggr"], "H7": BASE["hitter"] + ["s_aggr", "s_patience"]},
    "pitcher": {"P3": BASE["pitcher"], "P4": BASE["pitcher"] + ["s_count"]},
}
ITEM_LABEL = {"s_contact": "contact", "s_eye": "plate discipline", "s_power": "power", "s_hit": "hard contact", "s_speed": "speed",
              "s_aggr": "early-count aggression", "s_patience": "sees many pitches", "s_stuff": "stuff", "s_control": "control",
              "s_stamina": "stamina", "s_count": "falls behind 3-ball"}

# 평가자 오차 (σ, 자기평가 과대 b_self, 동료 과대 b_peer). lenient는 학습에 넣지 않고 평가에만 쓰는 조건으로,
# 모두가 후하게 답하는 경우(자기 +0.8, 동료 +0.4 표준편차)다.
NOISE = {"none": (0.0, 0.0, 0.0), "low": (0.3, 0.2, 0.0), "mid": (0.6, 0.3, 0.0), "high": (1.0, 0.5, 0.0)}
TEST_NOISE = {**NOISE, "lenient": (0.6, 0.8, 0.4)}
RATERS = (1, 3, 5)
MODELS = ["centroid", "logit", "mlp_clean", "mlp_hard", "mlp_soft"]
# 최종 모델 선택 순서(단순한 것부터). mlp_clean은 잡음 주입의 효과를 보는 비교 기준이라 후보에서 뺀다.
SIMPLE_ORDER = ["centroid", "logit", "mlp_hard", "mlp_soft"]
SELECT_AT, SELECT_TOL = ("mid", 3), 0.01


def load(group):
    """모델 A 최종 유형 표에 추가 후보 문항 백분위를 붙이고, 선수별 실제 타석 결과 비율을 붙인다."""
    df = pd.read_csv(MODEL_DIR / f"{group}_types.csv", dtype={"player_id": str, "type_path": str})
    g = [df["league"], df["season"]]
    for item, col in EXTRA[group].items():
        df[item] = df[col].groupby(g).rank(pct=True)
    K = df["type"].nunique()
    probs = df[[f"prob_{k}" for k in range(K)]].to_numpy()
    feat = pd.read_csv(FEAT / f"{group}_season.csv", dtype={"player_id": str}, low_memory=False)
    df = df.merge(feat[["league", "season", "player_id"] + count_cols(group)], on=["league", "season", "player_id"], how="left")
    return df, K, probs


def count_cols(group):
    if group == "hitter":
        return ["n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "n_double", "n_triple", "n_hr"]
    return ["n_so", "n_ubb", "n_ibb", "n_hbp", "n_single", "double", "triple", "n_hr"]


def actual_rates(df, group):
    """선수-시즌의 실제 타석 결과 비율. 모델 A 결과 분포 표와 같은 범주(원 카운트, 파크 보정 없음)."""
    n = df["PA"] if group == "hitter" else df["TBF"]
    r = pd.DataFrame({"K": df["n_so"], "BB_HBP": df["n_ubb"] + df["n_ibb"] + df["n_hbp"], "1B": df["n_single"]})
    if group == "hitter":
        r["2B"], r["3B"] = df["n_double"], df["n_triple"]
    else:
        r["2B_3B"] = df["double"] + df["triple"]
    r["HR"] = df["n_hr"]
    r = r.div(n, axis=0)
    r["out_in_play"] = 1 - r.sum(axis=1)
    return r


def outcome_table(group):
    """리그별 유형별 결과 분포(모델 A 출력). 시뮬레이터가 유형 확률로 가중해 쓰는 표와 같다."""
    t = pd.read_csv(MODEL_DIR / f"{group}_type_outcomes.csv")
    cats = ["K", "BB_HBP", "1B", "2B", "3B", "HR", "out_in_play"] if group == "hitter" else ["K", "BB_HBP", "1B", "2B_3B", "HR", "out_in_play"]
    return {lg: g.sort_values("type")[cats].to_numpy() for lg, g in t.groupby("league")}, cats


def one_rater(z, sigma, bias, rng):
    """평가자 한 명의 답. 정규 점수에 인식 오차와 과대 경향을 더한 값의 백분위를 5등분해 1~5점으로 답한다."""
    return np.clip(np.ceil(norm.cdf(z + rng.normal(0, sigma, z.shape) + bias) * 5), 1, 5)


def simulate_survey(P, level, n_raters, rng, noise=TEST_NOISE):
    """백분위 행렬 P(선수 × 문항)에서 자기평가 1명 + 동료 n_raters-1명의 평균 점수를 만든다."""
    sigma, b_self, b_peer = noise[level]
    z = norm.ppf(np.clip(P, 1e-3, 1 - 1e-3))
    return sum(one_rater(z, sigma, b_self if r == 0 else b_peer, rng) for r in range(n_raters)) / n_raters


def rater_error_table(df, group, items, rng):
    """평가자 한 명의 답이 실제 등급(백분위 5등분)에서 얼마나 벗어나는지."""
    P = df[items].to_numpy()
    true = np.clip(np.ceil(P * 5), 1, 5)
    rows = []
    z = norm.ppf(np.clip(P, 1e-3, 1 - 1e-3))
    for lv, (sigma, b_self, b_peer) in TEST_NOISE.items():
        one, peer = one_rater(z, sigma, b_self, rng), one_rater(z, sigma, b_peer, rng)
        rows.append({"group": group, "noise": lv, "self_exact": (one == true).mean(), "self_off1+": (one != true).mean(),
                     "peer_exact": (peer == true).mean(), "peer_off1+": (peer != true).mean(),
                     "peer_off2+": (np.abs(peer - true) >= 2).mean(), "self_mean_shift": (one - true).mean()})
    return pd.DataFrame(rows)


def augment(P, rng, reps, levels=NOISE):
    """잡음 주입 학습 데이터: 잡음 수준 × 평가자 수(1, 3, 5명)마다 설문을 reps번 만든다. 행마다 원래 선수 번호를 함께 돌려준다."""
    Xs = [simulate_survey(P, lv, n, rng) for _ in range(reps) for lv in levels for n in RATERS]
    return np.vstack(Xs).astype(np.float32), np.tile(np.arange(len(P)), len(Xs))


# 작은 MLP (문항 → 64 → 32 → 유형). 전체 배치 Adam으로 학습하고, 검증 손실이 patience회 동안 줄지 않으면 멈춘 뒤
# 가장 좋았던 가중치를 쓴다. 목표는 정수 유형(hard) 또는 모델 A의 소속 확률(soft)이다.
class MLP:
    def __init__(self, K, seed, hidden=(64, 32), lr=1e-2, wd=1e-4, max_epochs=3000, patience=100):
        self.K, self.seed, self.hidden, self.lr, self.wd, self.max_epochs, self.patience = K, seed, hidden, lr, wd, max_epochs, patience

    def fit(self, X, T, Xv, Tv):
        torch.manual_seed(self.seed)
        layers, d = [], X.shape[1]
        for h in self.hidden:
            layers += [torch.nn.Linear(d, h), torch.nn.ReLU()]
            d = h
        self.net = torch.nn.Sequential(*layers, torch.nn.Linear(d, self.K))
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        X, Xv = self._t(X), self._t(Xv)
        T, Tv = self._target(T), self._target(Tv)
        opt = torch.optim.Adam(self.net.parameters(), lr=self.lr, weight_decay=self.wd)
        best, best_state, wait = np.inf, None, 0
        for ep in range(self.max_epochs):
            self.net.train()
            opt.zero_grad()
            loss = torch.nn.functional.cross_entropy(self.net(X), T)
            loss.backward()
            opt.step()
            self.net.eval()
            with torch.no_grad():
                v = torch.nn.functional.cross_entropy(self.net(Xv), Tv).item()
            if v < best - 1e-5:
                best, best_state, wait = v, copy.deepcopy(self.net.state_dict()), 0
            else:
                wait += 1
                if wait >= self.patience:
                    break
        self.net.load_state_dict(best_state)
        self.epochs, self.val_loss = ep + 1, best
        return self

    def _t(self, X):
        return torch.tensor((np.asarray(X, dtype=np.float32) - self.mu) / self.sd, dtype=torch.float32)

    def _target(self, T):
        return torch.tensor(T, dtype=torch.long) if T.ndim == 1 else torch.tensor(T, dtype=torch.float32)

    def logits(self, X):
        with torch.no_grad():
            return self.net(self._t(X)).numpy().astype(np.float64)


class Logit:
    def __init__(self, seed):
        self.m = LogisticRegression(max_iter=3000, C=1.0, random_state=seed)

    def fit(self, X, y):
        self.m.fit(X, y)
        return self

    def logits(self, X):
        return self.m.decision_function(X)


class Centroid:
    """계획서의 기준선. 유형마다 깨끗한 설문 점수의 평균을 중심으로 두고, 거리 제곱의 음수를 로짓으로 쓴다."""
    def fit(self, X, y, K):
        self.c = np.array([X[y == k].mean(0) for k in range(K)])
        return self

    def logits(self, X):
        return -((X[:, None, :] - self.c[None]) ** 2).sum(-1)


def softmax(L):
    L = L - L.max(1, keepdims=True)
    e = np.exp(L)
    return e / e.sum(1, keepdims=True)


class Calibrated:
    """온도 보정. 잡음 섞인 검증 설문에서 정수 유형에 대한 로그 손실이 가장 작은 온도 하나로 로짓을 나눈다.
    모든 모델이 같은 목표(정수 유형의 확률)를 내도록 soft 학습 모델도 정수 유형에 맞춰 보정한다."""
    def __init__(self, base, Xv, yv):
        self.base = base
        L = base.logits(Xv)
        nll = lambda logT: -np.log(softmax(L / np.exp(logT))[np.arange(len(yv)), yv] + 1e-12).mean()
        self.T = float(np.exp(minimize_scalar(nll, bounds=(-5, 5), method="bounded").x))

    def predict_proba(self, X):
        return softmax(self.base.logits(np.asarray(X, dtype=np.float64)) / self.T)


def split_players(df, frac=0.15, seed=SEED):
    """학습 시즌 선수를 선수 단위로 나눠 검증(조기 종료·온도 보정)용을 뗀다. 같은 선수의 다른 시즌이 양쪽에 들어가지 않는다."""
    ids = df["league"] + ":" + df["player_id"]
    u = np.sort(ids.unique())
    val_ids = set(np.random.default_rng(seed).choice(u, int(len(u) * frac), replace=False))
    return ~ids.isin(val_ids).to_numpy()


def fit_all(P, y, Y, K, seed, reps, only=None):
    """한 시드에서 다섯 모델(only를 주면 그 모델만)을 학습한다. P, y, Y는 학습 시즌 선수의 문항 백분위, 정수 유형, 모델 A 소속 확률."""
    torch.set_num_threads(1)
    rng = np.random.default_rng(seed)
    tr = P["_tr"]
    Pa, ya, Ya = P["X"][tr], y[tr], Y[tr]
    Pv, yv, Yv = P["X"][~tr], y[~tr], Y[~tr]
    Xn, idx = augment(Pa, rng, reps)
    Xvn, vidx = augment(Pv, rng, max(1, reps // 2))
    yn, Yn, yvn, Yvn = ya[idx], Ya[idx], yv[vidx], Yv[vidx]
    Xc = simulate_survey(Pa, "none", 1, rng)
    Xvc = simulate_survey(Pv, "none", 1, rng)
    fits = {
        "centroid": lambda: Centroid().fit(Xc, ya, K),
        "logit": lambda: Logit(seed).fit(Xn, yn),
        "mlp_clean": lambda: MLP(K, seed).fit(Xc, ya, Xvc, yv),
        "mlp_hard": lambda: MLP(K, seed).fit(Xn, yn, Xvn, yvn),
        "mlp_soft": lambda: MLP(K, seed).fit(Xn, Yn, Xvn, Yvn),
    }
    models = {name: Calibrated(f(), Xvn, yvn) for name, f in fits.items() if only is None or name == only}
    return models


def ece(prob, y, bins=10):
    conf, pred = prob.max(1), prob.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs((pred[m] == y[m]).mean() - conf[m].mean())
    return e


def metrics(prob, y, K, mix, actual, base):
    """유형 지표와 타석 결과 지표. mix는 선수 리그의 유형별 결과 분포(선수 × 유형 × 범주), actual은 실제 비율, base는 리그 평균 비율.
    outcome_R2는 범주마다 리그 평균 대비 실제 비율의 변동 중 예측 비율이 설명한 몫을 구해 범주 평균을 낸 값이다."""
    pred = prob.argmax(1)
    top2 = np.argsort(-prob, 1)[:, :2]
    pred_rates = np.einsum("nk,nkc->nc", prob, mix)
    return {"accuracy": (pred == y).mean(), "macro_F1": f1_score(y, pred, average="macro", labels=range(K)),
            "top2": (top2 == y[:, None]).any(1).mean(),
            "log_loss": -np.log(prob[np.arange(len(y)), y] + 1e-12).mean(), "ECE": ece(prob, y),
            "outcome_TV": 0.5 * np.abs(pred_rates - actual).sum(1).mean(),
            "outcome_R2": (1 - ((actual - pred_rates) ** 2).sum(0) / ((actual - base) ** 2).sum(0)).mean()}


def league_base(te, actual):
    """평가 표본 안의 리그별 평균 실제 비율(선수 단순 평균)."""
    return pd.DataFrame(actual).groupby(te["league"].to_numpy()).transform("mean").to_numpy()


def reference_rows(te, y, K, probs_a, mix, actual):
    base = league_base(te, actual)
    """비교 기준: 유형을 모를 때(리그별 유형 비율), 정수 유형을 알 때, 모델 A 확률을 알 때의 타석 결과 오차."""
    rows = []
    for lg, m in [("all", np.ones(len(te), bool)), ("KBO", (te["league"] == "KBO").to_numpy()), ("MLB", (te["league"] == "MLB").to_numpy())]:
        prior = np.zeros((m.sum(), K))
        for l in te.loc[m, "league"].unique():
            mm = (te.loc[m, "league"] == l).to_numpy()
            prior[mm] = np.bincount(y[m][mm], minlength=K) / mm.sum()
        for name, p in [("prior", prior), ("type_known", np.eye(K)[y[m]]), ("modelA_prob", probs_a[m])]:
            r = metrics(p, y[m], K, mix[m], actual[m], base[m])
            rows.append({"reference": name, "league": lg, **r})
    return rows


def run_one(group, set_name, seed, reps, draws):
    df, K, probs_a = load(group)
    items = ITEM_SETS[group][set_name]
    trm = (df["season"] < TEST_FROM).to_numpy()
    tr, te = df[trm].reset_index(drop=True), df[~trm].reset_index(drop=True)
    P = {"X": tr[items].to_numpy(), "_tr": split_players(tr)}
    t0 = time.time()
    models = fit_all(P, tr["type"].to_numpy(), probs_a[trm], K, seed, reps)
    fit_time = time.time() - t0
    table, cats = outcome_table(group)
    mix = np.stack([table[lg] for lg in te["league"]])
    actual = actual_rates(te, group)[cats].to_numpy()
    base = league_base(te, actual)
    y = te["type"].to_numpy()
    rng = np.random.default_rng(seed + 1)
    rows = []
    masks = {"all": np.ones(len(te), bool), "KBO": (te["league"] == "KBO").to_numpy(), "MLB": (te["league"] == "MLB").to_numpy()}
    for lv in TEST_NOISE:
        for n in RATERS:
            for d in range(draws):
                X = simulate_survey(te[items].to_numpy(), lv, n, rng)
                for name, m in models.items():
                    prob = m.predict_proba(X)
                    for lg, mk in masks.items():
                        rows.append({"group": group, "items": set_name, "seed": seed, "model": name, "noise": lv, "raters": n,
                                     "draw": d, "league": lg, **metrics(prob[mk], y[mk], K, mix[mk], actual[mk], base[mk])})
    # 상한: 잡음도 5등분도 없는 백분위 그대로를 넣은 MLP
    ceil = MLP(K, seed).fit(P["X"][P["_tr"]], tr["type"].to_numpy()[P["_tr"]], P["X"][~P["_tr"]], tr["type"].to_numpy()[~P["_tr"]])
    cprob = Calibrated(ceil, P["X"][~P["_tr"]], tr["type"].to_numpy()[~P["_tr"]]).predict_proba(te[items].to_numpy())
    for lg, mk in masks.items():
        rows.append({"group": group, "items": set_name, "seed": seed, "model": "ceiling", "noise": "exact", "raters": 0, "draw": 0,
                     "league": lg, **metrics(cprob[mk], y[mk], K, mix[mk], actual[mk], base[mk])})
    info = {"group": group, "items": set_name, "seed": seed, "fit_sec": round(fit_time, 1),
            "temperature": {k: round(m.T, 3) for k, m in models.items()},
            "epochs": {k: m.base.epochs for k, m in models.items() if isinstance(m.base, MLP)}}
    return rows, info


def select(summary):
    """최종 모델 선택 규칙(실행 전에 정함): 평가자 3명·mid 잡음에서 전체 평가 표본의 로그 손실(시드·추출 평균)이
    가장 작은 모델. 가장 작은 값과 0.01 안쪽이면 더 단순한 모델(centroid < logit < mlp_hard < mlp_soft)을 고른다."""
    lv, n = SELECT_AT
    s = summary[(summary["noise"] == lv) & (summary["raters"] == n) & (summary["league"] == "all") & summary["model"].isin(SIMPLE_ORDER)]
    out = {}
    for (g, it), sub in s.groupby(["group", "items"]):
        ll = sub.set_index("model")["log_loss"]
        ok = [m for m in SIMPLE_ORDER if ll[m] <= ll.min() + SELECT_TOL]
        out[f"{g}/{it}"] = ok[0]
    return out


def run(cfg):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(g, s, SEED + i) for g in ITEM_SETS for s in ITEM_SETS[g] for i in range(cfg.seeds)]
    t0 = time.time()
    res = Parallel(n_jobs=cfg.jobs, backend="loky")(delayed(run_one)(g, s, sd, cfg.reps, cfg.draws) for g, s, sd in jobs)
    rows = [r for rr, _ in res for r in rr]
    infos = [i for _, i in res]
    raw = pd.DataFrame(rows)
    raw.round(4).to_csv(OUT / "eval_raw.csv", index=False)
    keys = ["group", "items", "model", "noise", "raters", "league"]
    cols = ["accuracy", "macro_F1", "top2", "log_loss", "ECE", "outcome_TV", "outcome_R2"]
    summ = raw.groupby(keys, sort=False)[cols].mean()
    summ["acc_sd"] = raw.groupby(keys, sort=False)["accuracy"].std()
    summ = summ.reset_index()
    summ.round(4).to_csv(OUT / "eval_summary.csv", index=False)

    refs = []
    for g in ITEM_SETS:
        df, K, probs_a = load(g)
        te_m = (df["season"] >= TEST_FROM).to_numpy()
        te = df[te_m].reset_index(drop=True)
        table, cats = outcome_table(g)
        mix = np.stack([table[lg] for lg in te["league"]])
        for r in reference_rows(te, te["type"].to_numpy(), K, probs_a[te_m], mix, actual_rates(te, g)[cats].to_numpy()):
            refs.append({"group": g, **r})
        rng = np.random.default_rng(SEED)
        pd.concat([rater_error_table(df, g, ITEM_SETS[g][list(ITEM_SETS[g])[-1]], rng)]).to_csv(OUT / f"rater_error_{g}.csv", index=False)
    pd.DataFrame(refs).round(4).to_csv(OUT / "references.csv", index=False)
    chosen = select(summ)
    meta = {"seeds": cfg.seeds, "reps": cfg.reps, "draws": cfg.draws, "test_from": TEST_FROM, "minutes": round((time.time() - t0) / 60, 1),
            "chosen_model": chosen, "fits": infos}
    (OUT / "summary.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("선택:", chosen, "| 실행", meta["minutes"], "분")
    show = summ[(summ["noise"] == "mid") & (summ["raters"] == 3) & (summ["league"] == "all")]
    print(show[["group", "items", "model", "accuracy", "macro_F1", "log_loss", "ECE", "outcome_R2"]].round(3).to_string(index=False))


def final(cfg):
    """모든 시즌으로 다시 학습한다. 문항 묶음마다 선택 규칙이 고른 모델을 저장해, 실제 설문이 어떤 문항으로 실시되든 쓸 수 있게 한다."""
    chosen = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))["chosen_model"]

    def one(g, s):
        df, K, probs_a = load(g)
        items = ITEM_SETS[g][s]
        P = {"X": df[items].to_numpy(), "_tr": split_players(df)}
        m = fit_all(P, df["type"].to_numpy(), probs_a, K, SEED, cfg.reps, only=chosen[f"{g}/{s}"])[chosen[f"{g}/{s}"]]
        return f"{g}/{s}", {"group": g, "items": items, "model_name": chosen[f"{g}/{s}"], "model": m, "K": K,
                            "noise": NOISE, "raters": RATERS, "trained_on": "all seasons"}

    keys = [(g, s) for g in ITEM_SETS for s in ITEM_SETS[g]]
    bundle = dict(Parallel(n_jobs=cfg.jobs, backend="loky")(delayed(one)(g, s) for g, s in keys))
    for k, b in bundle.items():
        print(k, b["model_name"], "T =", round(b["model"].T, 3))
    path = ROOT / "results/models/model_b.joblib"
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path)
    print("저장:", path.relative_to(ROOT))


def predict(survey, bundle=None):
    """평가자별 응답 표를 부원별 평균 점수로 묶어 유형 확률로 바꾼다. 응답에 있는 문항으로 가장 넓은 문항 묶음을 고른다."""
    bundle = bundle or joblib.load(ROOT / "results/models/model_b.joblib")
    out = []
    for g, sub in survey.groupby("group"):
        sets = [k for k, v in bundle.items() if v["group"] == g and all(c in sub.columns and sub[c].notna().all() for c in v["items"])]
        key = max(sets, key=lambda k: len(bundle[k]["items"]))
        b = bundle[key]
        mean = sub.groupby("code")[b["items"]].mean()
        prob = b["model"].predict_proba(mean.to_numpy())
        res = mean.copy()
        res.insert(0, "group", g)
        res.insert(1, "item_set", key.split("/")[1])
        res["n_raters"] = sub.groupby("code").size()
        for k in range(b["K"]):
            res[f"prob_{k}"] = prob[:, k]
        res["type"] = prob.argmax(1)
        out.append(res.reset_index())
    return pd.concat(out, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--seeds", type=int, default=3)
    r.add_argument("--reps", type=int, default=4)
    r.add_argument("--draws", type=int, default=5)
    r.add_argument("--jobs", type=int, default=os.cpu_count())
    sub.add_parser("figures")
    f = sub.add_parser("final")
    f.add_argument("--reps", type=int, default=4)
    f.add_argument("--jobs", type=int, default=os.cpu_count())
    p = sub.add_parser("predict")
    p.add_argument("--survey", required=True)
    p.add_argument("--out", default=str(MODEL_DIR / "school_type_probs.csv"))
    a = ap.parse_args()
    if a.cmd == "run":
        run(a)
    elif a.cmd == "figures":
        import model_b_figures
        model_b_figures.main()
    elif a.cmd == "final":
        final(a)
    else:
        res = predict(pd.read_csv(a.survey))
        res.to_csv(a.out, index=False, encoding="utf-8-sig")
        print(res.round(3).to_string(index=False))


if __name__ == "__main__":
    # 저장되는 모델 객체가 __main__이 아니라 model_b 모듈의 클래스로 기록되도록 모듈로 다시 불러 실행한다.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import model_b
    model_b.main()
