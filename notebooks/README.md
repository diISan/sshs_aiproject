# 노트북

Colab에서 구글 드라이브를 마운트해 실행한다. 단계 번호 순서대로 앞 노트북의 출력이 다음 노트북의 입력이 된다.

| 노트북 | 내용 | 담당 | 상태 (2026-12-01) |
| --- | --- | --- | --- |
| `01_pro_data.ipynb` | 정리된 피처 표를 읽어 모델 A 입력(B6, S, F)을 만들고 점검 | 윤이산 | 실행 완료 |
| `02_model_a_player_types.ipynb` | 기저(PCA, 오토인코더) + 거리(K-평균)로 유형 분류, 유형 수는 규칙으로 선택, 두 단계 분할, 버전 비교, 분류 후 분석 | 윤이산 | 실행 완료. `RERUN = True`면 다시 돌림 |
| `03_model_b_survey_link.ipynb` | 가상 설문(평가자 오차·자기평가 과대), 문항 묶음 비교, 모델 비교와 온도 보정, 타석 결과 설명력, 적용 예시 | 윤이산 | 실행 완료. `RERUN = True`면 다시 돌림 |
| `04_simulator.ipynb` | 몬테카를로 경기 시뮬레이터, KBO 상태 전이표, 리그·팀 득점 재현 검증, 문항 보정, 학교 수준 가정 | 윤이산(12/1, 이찬율 담당분 대신 작성) | 실행 완료 |
| `05_branch1_team_type.ipynb` | 프로 팀-시즌 유형 구성으로 팀 유형 지도, 야구부 로스터 진단 | 윤이산(12/1) | 실행 완료(예시 설문) |
| `06_branch2_scenarios.ipynb` | 타순, 작전 성향, 훈련 우선순위, 투수 운용, 설문 잡음 순위 유지율 | 윤이산(12/1) | 실행 완료(예시 설문) |
| `07_final_direction.ipynb` | 종합 방향 한 장, 근거 수치, 한계 | 공통 | 실행 완료(예시 설문) |

## 실험 스크립트

노트북은 아래 스크립트의 함수를 불러 결과를 담는다. 실험은 스크립트로 먼저 돌린다.

| 스크립트 | 내용 | 결과 |
| --- | --- | --- |
| `scripts/data/build_features.py` | 피처 표 만들기 | `data/processed/features/` |
| `scripts/data/check_features.py` | 피처 표 검증 다섯 가지 | `results/feature_checks/` |
| `scripts/models/model_a.py` | 모델 A 실행(`run`), 버전 비교와 최종 유형 출력(`finalize`) | `results/model_a/`, `data/processed/model/` |
| `scripts/models/model_a_figures.py` | 모델 A 그림 | `results/model_a/figures/` |
| `scripts/models/model_b.py` | 모델 B 평가(`run`), 배포 모델(`final`), 실제 설문 변환(`predict`) | `results/model_b/`, `results/models/model_b.joblib` |
| `scripts/models/model_b_figures.py` | 모델 B 그림 | `results/model_b/figures/` |
| `scripts/data/example_survey.py` | 예시 설문(가상 야구부) | `data/example/` |
| `scripts/sim/simulator.py` | 상태 전이표(`rules`), 검증과 문항 보정(`validate`) | `data/processed/sim/`, `results/simulator/` |
| `scripts/sim/team_map.py` | 갈래 1 팀 유형 지도 | `results/team_map/` |
| `scripts/sim/scenarios.py` | 갈래 2와 종합, 순위 유지율(`run`), 요약 다시 쓰기(`report`) | `results/scenarios/` |
| `scripts/sim/sim_figures.py` | 시뮬레이터·갈래 1·2 그림 | `results/*/figures/` |

## 다음 작업

1. 실제 설문을 받으면 `python scripts/sim/scenarios.py run --survey <파일>`과 `team_map.py run --survey <유형 확률 파일>`로 다시 돌리고 05~07을 다시 실행한다.
2. Colab에서 드라이브 마운트로 실행되는지 확인한다(12/1 실행은 로컬 경로).
