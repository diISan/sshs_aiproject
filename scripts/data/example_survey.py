"""예시 설문: 실제 야구부 설문을 받기 전에 전체 흐름을 돌려 보기 위한 가상 야구부의 설문 응답을 만든다.

실제 부원이 아니다. 타자 12명과 투수 5명에게 의도한 능력 수준(문항별 백분위)을 정해 두고, 모델 B와 같은 평가자 오차
(mid: 인식 오차 σ = 0.6, 자기평가 +0.3)로 자기평가 1명과 동료평가 2명의 1~5점 응답을 만든다. 의도한 수준은 따로 저장해,
흐름이 그 수준을 얼마나 되찾는지 확인하는 데 쓴다.

사용법 (저장소 루트에서)
  python scripts/data/example_survey.py
출력
  data/example/school_survey_example.csv   평가자별 응답 (model_b.py predict 입력 형식)
  data/example/school_roster_truth.csv     부원별 의도한 백분위와 역할 설명
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/example"
SEED = 2026
SIGMA, BIAS_SELF, BIAS_PEER = 0.6, 0.3, 0.0
N_PEERS = 2

H_ITEMS = ["s_contact", "s_eye", "s_power", "s_hit", "s_speed", "s_aggr", "s_patience"]
P_ITEMS = ["s_stuff", "s_control", "s_stamina", "s_count"]

# 타자: 컨택, 선구안, 장타력, 안타 생산, 주력, 초구 공략, 공을 오래 봄 (팀 안에서가 아니라 상대 팀들 기준 백분위)
HITTERS = {
    "H01": ([.75, .65, .20, .60, .90, .30, .70], "발 빠르고 공을 잘 보는 타자"),
    "H02": ([.80, .55, .35, .70, .60, .50, .55], "잘 맞히는 타자"),
    "H03": ([.65, .60, .70, .65, .50, .50, .60], "고르게 잘하는 타자"),
    "H04": ([.25, .60, .90, .50, .30, .45, .65], "삼진이 많지만 장타가 있는 타자"),
    "H05": ([.40, .30, .70, .55, .40, .85, .25], "초구부터 크게 치는 타자"),
    "H06": ([.55, .85, .45, .45, .45, .20, .85], "볼넷을 많이 고르는 타자"),
    "H07": ([.50, .50, .50, .50, .50, .50, .50], "평균적인 타자"),
    "H08": ([.45, .35, .15, .40, .80, .60, .35], "수비 위주의 빠른 타자"),
    "H09": ([.30, .25, .30, .35, .40, .75, .30], "경험이 적고 적극적인 타자"),
    "H10": ([.20, .70, .55, .40, .35, .25, .75], "기다리다 삼진이 많은 타자"),
    "H11": ([.70, .40, .20, .55, .65, .65, .40], "단타를 많이 치는 타자"),
    "H12": ([.25, .30, .20, .30, .30, .50, .40], "타격이 약한 타자"),
}
# 투수: 구위, 제구, 체력, 3볼 카운트에 몰림
PITCHERS = {
    "P01": ([.80, .65, .80, .35], "구위와 체력이 좋은 선발"),
    "P02": ([.45, .80, .70, .20], "제구로 버티는 선발"),
    "P03": ([.80, .25, .40, .80], "공은 빠르지만 볼이 많은 투수"),
    "P04": ([.40, .70, .25, .30], "짧게 던지는 맞혀 잡는 투수"),
    "P05": ([.50, .45, .55, .55], "평균적인 투수"),
}


def rater(p, bias, rng):
    """모델 B의 평가자와 같다. 정규 점수에 인식 오차와 과대 경향을 더한 값의 백분위를 5등분해 1~5점으로 답한다."""
    z = norm.ppf(np.clip(p, 1e-3, 1 - 1e-3))
    return np.clip(np.ceil(norm.cdf(z + rng.normal(0, SIGMA, z.shape) + bias) * 5), 1, 5).astype(int)


def main():
    rng = np.random.default_rng(SEED)
    rows, truth = [], []
    for group, roster, items in [("hitter", HITTERS, H_ITEMS), ("pitcher", PITCHERS, P_ITEMS)]:
        for code, (pct, role) in roster.items():
            p = np.array(pct)
            truth.append({"code": code, "group": group, "role": role, **dict(zip(items, p))})
            for r in range(1 + N_PEERS):
                ans = rater(p, BIAS_SELF if r == 0 else BIAS_PEER, rng)
                rows.append({"code": code, "group": group, "rater": "self" if r == 0 else f"peer{r}", **dict(zip(items, ans))})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "school_survey_example.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(truth).to_csv(OUT / "school_roster_truth.csv", index=False, encoding="utf-8-sig")
    print(f"응답 {len(rows)}행, 부원 {len(truth)}명 → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
