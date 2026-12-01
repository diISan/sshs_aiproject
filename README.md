# 설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI

2026학년도 2학기 인공지능 프로젝트 (주제 '나')
팀원: 2612 윤이산(팀장), 2711 이찬율

학교 야구부는 경기 기록이 거의 없다. 그래서 프로 선수 기록에서 선수 유형과 유형별 특성을 배우고, 부원 설문을 그 유형에 연결해 부원 개인의 발전 방향과 팀의 타순, 훈련 우선순위, 작전 성향을 정한다.

## 구성

| 단계 | 내용 | 코드 | 문서 |
| --- | --- | --- | --- |
| 데이터 | KBO, MLB 선수-시즌 피처 표(파크팩터와 리그, 시즌 대비 보정) | `scripts/data/` | `docs/features.md` |
| 선수 유형 모델 (모델 A) | PCA, 오토인코더 기저 + K-평균, 유형 수는 미리 정한 규칙으로 선택. 타자 4유형, 투수 5유형 | `scripts/models/model_a.py` | `docs/model_a.md` |
| 설문 연결 모델 (모델 B) | 평가자 오차를 넣은 가상 설문으로 학습해 설문(1~5점)을 유형 확률로 변환 | `scripts/models/model_b.py` | `docs/model_b.md` |
| 롤모델과 발전 방향 | 부원과 유형, 스타일이 비슷하면서 성적이 상위 20%인 프로 선수-시즌과 키울 문항 | `scripts/models/role_model.py` | `docs/role_model.md` |
| 경기 시뮬레이터, 갈래 1, 2 | KBO 플레이 기록의 진루 규칙으로 경기를 반복해 기대 득점, 팀 유형, 타순, 작전, 훈련 우선순위 계산 | `scripts/sim/` | `docs/simulator.md` |
| 기본 방법 비교 | 모델마다 널리 쓰이는 방법(GMM, Ward, kNN, Runs Created, BaseRuns 등)과 비교 | `scripts/models/baselines.py` | `docs/final/model_evaluation.md` |
| 발표 데모 | 설문 점수를 바꾸면 유형 확률, 닮은 목표 시즌, 발전 방향이 바뀌는 화면 | `demo/`, `scripts/demo/` | `docs/demo.md` |

모델별 시도와 평가 결과는 `docs/final/model_evaluation.md`에 모았다.

## 실행

Python 3.11 이상에서 저장소 루트를 기준으로 실행한다.

```
pip install -r requirements.txt
```

노트북은 `notebooks/01`~`07`을 번호 순서로 연다. Colab에서는 구글 드라이브의 `MyDrive/dilSan_sshs_aiproject`에 이 폴더를 두고 열면 첫 셀이 드라이브를 마운트한다. 로컬에서는 저장소 루트나 `notebooks/`에서 연다. 노트북은 아래 스크립트가 저장한 결과를 읽고, 각 노트북의 `RERUN = True`로 다시 계산할 수 있다.

```
python scripts/models/model_a.py run --group hitter --version F    # 선수 유형 (버전, 그룹마다)
python scripts/models/model_a.py finalize
python scripts/models/model_b.py run --seeds 10                     # 설문 연결 모델 평가
python scripts/models/model_b.py final
python scripts/sim/simulator.py rules                               # 진루 규칙
python scripts/sim/simulator.py validate                            # 시뮬레이터 검증
python scripts/models/role_model.py run                             # 롤모델과 발전 방향
python scripts/models/baselines.py runs                             # 기본 방법 비교 (model_a, model_b, runs, comparables)
```

발표 데모는 `demo/index.html`을 브라우저로 열면 된다(서버, 인터넷 불필요).

피처 표를 처음부터 다시 만들려면 MLB 원본(약 1.4GB)이 필요하다. `python scripts/data/fetch_mlb.py`로 받은 뒤 `python scripts/data/build_features.py`를 실행한다. 제출 파일에는 가공된 표(`data/processed/`)가 들어 있어 이 단계 없이 모든 모델을 돌릴 수 있다.

## 폴더

```
data/processed/   가공 결과: KBO 경기, 선수, 플레이 기록, 피처 표, 모델 출력, 진루 규칙
data/example/     예시 설문 (실제 부원이 아닌 가상 야구부, 흐름 확인용)
scripts/          data/(수집, 가공), models/(모델 A, B, 롤모델, 기본 방법 비교), sim/(시뮬레이터, 갈래 1, 2), demo/
notebooks/        Colab 노트북 01~07
results/          그림과 표
docs/             단계별 방법과 결과, survey/(설문 문항과 대응표), final/(모델 평가, 발표 자료)
demo/             발표 데모 화면
supplementary/    보조 실험 (DeepAA 비교, 6개 피처 기준선 잠재공간 그림)
archive/          방향을 바꾸기 전 산출물 (NBA 모델 A, 선수 유형 4유형 시험판)
```

## 역할

| 이름 | 맡은 부분 |
| --- | --- |
| 윤이산 | 데이터 수집과 가공, 피처 표, 선수 유형 모델, 설문 연결 모델, 롤모델과 발전 방향 |
| 이찬율 | 경기 시뮬레이터, 갈래 1(팀 유형 진단), 갈래 2(시나리오 비교), NBA 선수 유형 모델(방향 전환 전) |

## 데이터 출처

- KBO 경기 기록: KBO 게임센터, KBO 선수 시즌 기록: KBO 기록실(koreabaseball.com)
- KBO 플레이별 기록: Hugging Face `slothman3878/kbo_playbyplay` (CC BY 4.0)
- MLB 플레이별 기록: Retrosheet (retrosheet.org), MLB 시즌 기록: Lahman Baseball Database (SABR)

수집 방법과 범위는 `data/README.md`에 있다.

## 생성형 AI와 외부 자료 활용

- 코드 작성, 실험 설계 검토, 문서 정리에 Anthropic의 Claude(Claude Code)를 썼다. 모델링 원칙(비지도 유형 분류, 실행 전에 정한 선택 규칙)과 최종 결정은 팀이 정했다.
- 기본 방법 비교에 쓴 공식과 방법의 출처(Runs Created, BaseRuns, PECOTA 비교 대상, Deep Archetypal Analysis 등)는 `docs/final/model_evaluation.md` 6절에 있다.
