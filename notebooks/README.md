# 노트북

Colab에서 구글 드라이브를 마운트해 실행한다. 단계 번호 순서대로 앞 노트북의 출력이 다음 노트북의 입력이 된다.

| 노트북 | 내용 | 담당 | 상태 (2026-11-25 오후) |
| --- | --- | --- | --- |
| `01_pro_data.ipynb` | 정리된 피처 표를 읽어 모델 A 입력(B6, S, F)을 만들고 점검 | 윤이산 | 새 피처 표 기준으로 다시 씀(미실행) |
| `02_model_a_player_types.ipynb` | 기저(PCA, 오토인코더) + 거리(K-평균)로 유형 분류, 유형 수는 규칙으로 선택, 두 단계 분할, 버전 비교, 분류 후 분석 | 윤이산 | `scripts/models/model_a.py` 결과를 읽도록 다시 씀(미실행). `RERUN = True`면 다시 돌림 |
| `03_model_b_survey_link.ipynb` | 가상 설문(평가자 오차·자기평가 과대), 문항 묶음 비교, 모델 비교와 온도 보정, 타석 결과 설명력, 적용 예시 | 윤이산 | `scripts/models/model_b.py` 결과를 읽도록 다시 씀(미실행). `RERUN = True`면 다시 돌림 |
| `04_simulator.ipynb` | 몬테카를로 경기 시뮬레이터, 진루 규칙 추정·검증 | 이찬율 | |
| `05_branch1_team_type.ipynb` | 팀 유형 지도와 우리 팀 진단 | 이찬율 | |
| `06_branch2_scenarios.ipynb` | 선수·타순·작전 시나리오, 설문 잡음 실험 | 이찬율 | |
| `07_final_direction.ipynb` | 종합 방향 정리와 발표용 그림 | 공통 | |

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

## 다음 작업

1. 로컬에서 KBO 2026 기록실 표를 다시 받고 `build_features.py`를 다시 돌린다(파크팩터 축소 수정 반영). 그 뒤 `check_features.py`와 모델 A를 다시 돌린다.
2. 설문 문항 추가 여부를 정한다(`docs/model_b.md`의 '결정이 필요한 것').
3. 노트북 01~03은 마지막에 한 번 실행해 결과를 담는다.
