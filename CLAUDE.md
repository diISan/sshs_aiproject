# 설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI

2026학년도 2학기 인공지능 수업 팀 프로젝트(주제 '나')다. 팀원은 2612 윤이산(팀장)과 2711 이찬율 두 명이다. 부원 설문으로 선수 유형을 정하고, 프로 선수 데이터에서 배운 유형별 특성을 연결해 학교 야구부의 타순, 훈련 우선순위, 작전 성향을 정한다.

진행 상황과 앞으로 할 일은 아래 문서에 따로 정리되어 있다. 작업을 시작하기 전에 먼저 읽는다.

@docs/HANDOFF.md

## 저장소

- GitHub: `diISan/sshs_aiproject` (Private). 계정 이름의 두 번째 글자는 대문자 I다.
- 로컬 경로: `/Users/youn-isan/Documents/GitHub/dilSan_sshs_aiproject` (로컬 폴더 이름은 저장소 이름이 바뀌기 전 이름 그대로다)
- 커밋과 푸시는 아래 '커밋 전 버전 확인' 절차를 거쳐 문제가 없을 때 직접 한다. 절차에서 걸리는 점이 있으면 커밋하지 않고 바뀐 파일 목록과 커밋 메시지 초안, 걸린 이유를 남긴다.
- 푸시는 지금 작업 중인 브랜치에만 하고, 강제 푸시와 이력 재작성(rebase, reset 뒤 푸시)은 하지 않는다. 클라우드 세션에서는 세션에 지정된 브랜치에 푸시한다.

### 커밋 전 버전 확인

커밋하기 전에는 작업을 시작할 때의 버전과 원격의 현재 버전을 비교해 문제가 없는지 확인한다. 푸시 직전에도 원격을 다시 받아 그 사이에 새 커밋이 생기지 않았는지 본다.

1. `git fetch origin`으로 원격을 받고, 현재 브랜치의 원격과 `origin/main`에 지금 HEAD에 없는 커밋이 있는지 본다.
2. 새 커밋이 있으면 `git diff HEAD...origin/<브랜치>`로 내용을 읽고 다음을 확인한다.
   - 이번 작업과 같은 파일을 고쳤는지
   - 이번 작업이 전제로 한 코드, 피처 정의, 열 이름, 데이터 파일이 바뀌거나 지워졌는지
   - 이찬율 담당 파일(04~07번 노트북, 시뮬레이터)이나 인터페이스 파일(`data/processed/model/` 등)이 바뀌어 이번 작업과 맞지 않게 되었는지
3. 같은 브랜치의 원격이 앞서 있으면 먼저 합치고(`git merge`), 충돌이 나면 해결한 뒤 다시 확인한다.
4. 문제가 없다고 판단되면 커밋하고, 확인한 원격 커밋과 판단 근거를 사용자에게 짧게 알린다. 판단이 서지 않거나 다른 사람의 작업과 겹치면 커밋하지 않고 사용자에게 묻는다.

이 확인은 `.claude/settings.json`의 훅(`.claude/hooks/commit-check.sh`)이 돕는다. 세션을 시작할 때 HEAD와 원격 위치를 `.git/claude-commit-check/`에 기록하고, `git commit`이 들어간 명령을 실행하기 전에 원격과 비교한다. 같은 브랜치의 원격이 앞서 있거나 원격의 새 커밋이 이번 작업과 같은 파일을 고쳤으면 커밋을 막고 내용을 보여 준다. 위 2번을 확인해 문제가 없다고 판단한 경우에만 별도 명령으로 `bash .claude/hooks/commit-check.sh --ack`를 실행한 뒤 다시 커밋한다. 훅이 통과시켜도 2번의 전제 확인은 직접 한다.

```
docs/plan/      계획서 v1(프로 리그안, 11-04), v2(야구부 수정안, 11-11)
docs/devlog/    개발로그 양식과 분담 기록
docs/survey/    설문 문항과 프로 지표 대응표
docs/features.md  정리된 피처 표의 정의, 보정 방법, 검증 결과
docs/model_a.md   모델 A 입력 버전, 방법, 선택 규칙, 결과
docs/model_b.md   모델 B 문항 묶음, 가상 설문, 모델 비교, 결과
docs/simulator.md 시뮬레이터, 갈래 1·2, 종합 방향, 순위 유지율 (보고서용)
docs/role_model.md 부원별 롤모델 프로 선수-시즌과 발전 방향 (시연용)
docs/demo.md      발표 데모 화면 구성, 계산, 데이터 파일 형식
docs/final/       모델별 시도와 평가(model_evaluation.md), 발표 PPT와 생성 스크립트, 데모 영상(demo_video.mp4)
data/           가공 결과와 KBO 원본 (MLB 원본·야구부 원본은 제외). example/은 예시 설문, processed/sim/은 진루 규칙
scripts/data/   수집·가공 스크립트, build_features.py, check_features.py(피처 검증), example_survey.py(예시 설문)
scripts/models/ model_a.py(모델 A 실행·최종 유형 출력), model_a_figures.py, model_b.py(모델 B 평가·배포·설문 변환), model_b_figures.py, role_model.py(롤모델·발전 방향), baselines.py(기본 방법 비교), deepaa.py·run_deepaa.py(DeepAA 비교 실험)
scripts/sim/    simulator.py(시뮬레이터·검증), team_map.py(갈래 1), scenarios.py(갈래 2·종합·순위 유지율), sim_figures.py
scripts/demo/   export_demo_data.py(데모 데이터 내보내기), record_demo_video.js(데모 영상 녹화)
scripts/final_figures.py  발표 자료용 유형 프로필 그림(results/final_figures/)
demo/           발표 데모 화면(정적 HTML/CSS/JS, data/는 내보낸 데이터). PRODUCT.md·DESIGN.md가 화면 기준
notebooks/      Colab 노트북 01~07 (01~03 윤이산, 04~06 이찬율, 07 공통)
results/        그림·표. model_a/·model_b/는 모델 결과, simulator/·team_map/·scenarios/는 시뮬레이터와 갈래 1·2, feature_checks/는 피처 검증, baselines/·deepaa/는 기본 방법 비교, baseline_6features/는 이전 기준선
supplementary/  다른 브랜치에서 옮긴 보조 자료(기준선 잠재공간 그림). scripts/make_supplementary_zip.py로 zip을 만든다
dist/           제출용 zip(scripts/make_submission_zip.py가 만든다, 저장소에 올리지 않음)
archive/        방향 전환 전 산출물(이찬율의 NBA 모델 A), 모델 A 4유형 시험판
```

## 데이터

가공 결과(`data/processed/`)와 KBO 원본(`data/raw/pro/kbo/`)은 저장소에 들어 있다. MLB 원본(`data/raw/pro/mlb/`, 약 1.4GB)과 야구부 원본(`data/raw/school/`)은 `.gitignore`로 제외되어 로컬 Mac 폴더에만 있다. 기준과 이유는 `data/README.md`의 '저장소에 올리는 데이터'에 있다.

- 모델 A·B 실행과 피처 검증 대부분은 저장소에 든 데이터만으로 된다.
- 피처 표를 다시 만들거나 Lahman과 합계를 대조하려면 MLB 원본이 필요하다. 클라우드 세션이라면 `python scripts/data/fetch_mlb.py`로 먼저 받는다(네트워크 허용 범위에 따라 막힐 수 있다).
- 새 데이터 파일을 추가할 때는 파일 하나를 100MB 아래로 유지하고, 설문 원본은 올리지 않는다.

클라우드 세션에는 torch와 scikit-learn이 설치되어 있지 않으므로 처음에 설치한다. 11/25 기준 클라우드 세션은 CPU 4개, 메모리 15GB였다.

모델은 `scripts/data/build_features.py`가 만드는 `data/processed/features/`의 표만 읽는다. 표를 다시 만들 때는 저장소 루트에서 실행한다.

```
python scripts/data/build_features.py
BUILD_CACHE=~/pa_cache.pkl python scripts/data/build_features.py   # 반복 실행 시 타석 표 재사용(약 3분 → 20초)
```

피처 정의와 보정 방식은 `docs/features.md`가 기준 문서다. 피처나 보정을 바꾸면 이 문서도 함께 고친다.

## 모델링 원칙 (사용자가 정한 것)

- 선수 유형은 비지도로 나눈다. 유형의 수와 이름을 미리 정하지 않고 기저벡터(PCA, 오토인코더 잠재축)와 거리만으로 분류하며, 유형의 의미는 분류가 끝난 뒤에 따로 해석한다. 계획서 v2의 "타자 5~6유형, 투수 3~4유형"은 이 원칙으로 대체되었다.
- 6~8개 피처보다 더 다양한 피처를 압축한다. 파크팩터와 리그·시즌 대비 보정은 모든 피처에 항상 적용한다.
- 세부 데이터 선택이 갈리는 부분은 두 버전을 모두 돌려 비교하고 검증한다. 현재 두 버전은 S(시즌 합계 피처)와 F(시즌 합계 + 플레이·투구 피처)다.
- 유형 수 선택 규칙은 결과를 보기 전에 정해 두고 바꾸지 않는다. 규칙을 바꿔야 하면 바꾼 이유와 이전 결과를 함께 기록한다.
- 세부 판단은 사용자에게 묻지 말고 진행한 뒤, 무엇을 어떻게 정했는지 결과 문서에 적는다. 되돌리기 어려운 결정만 먼저 묻는다.

## 실행 설정

- 작은 모델(오토인코더, MLP)은 전체 배치와 조기 종료로 학습한다.
- 실험은 먼저 시드 3개, 부트스트랩 50회로 돌리고 최종 표를 만들 때 늘린다.
- k 비교와 부트스트랩은 joblib으로 병렬 처리하고, 이때 `torch.set_num_threads(1)`을 함께 둔다.
- 실험은 `scripts/`의 파이썬 파일로 돌려 `results/`에 저장하고, 노트북은 마지막에 한 번만 실행해 결과를 담는다.
- 오토인코더를 반복 재학습하는 평가(귀무 데이터, 시즌 분할)가 실행 시간의 대부분을 차지한다. 학습된 모델을 캐시해 다시 쓰는 방법을 우선 검토한다.

## 노트북과 코드 작성 규칙

- 노트북은 Colab에서 구글 드라이브를 마운트해 실행한다. 기준 경로는 Colab에서 `/content/drive/MyDrive/dilSan_sshs_aiproject`, 로컬에서는 저장소 루트다. 01번 노트북의 SETUP 셀을 그대로 쓴다.
- 코드 셀은 절마다 2~3개로 두고, 주석은 코드 단락의 역할만 짚는 정도로 담백하게 쓴다.
- 주석에 `# -----` 같은 구분선이나 `[과제 1]` 같은 대괄호 라벨을 쓰지 않고 자연스러운 문장으로 쓴다.
- 그림의 축과 제목은 영어로, 마크다운 설명과 주석은 한국어로 쓴다.
- 04~07번 노트북과 시뮬레이터 코드(`scripts/sim/`)는 이찬율 담당이다. 수정이 필요하면 직접 고치지 말고 제안으로 남긴다.

## 글쓰기 규칙

- 한국어 문어체로 담백하게 쓴다. 이목을 끌려는 수사나 비유로 요약하는 마무리 문장은 쓰지 않는다.
- "A가 아니라 B다"처럼 대비되는 개념을 끌어오지 않고 B만 서술한다.
- 사용자가 직접 쓴 글을 다듬을 때는 문장 구조를 바꾸거나 연결어를 덜어내지 않고 어휘와 어미만 손본다.
- 클래스룸 개발로그에서는 "모델 A", "모델 B" 같은 표기 대신 "선수 유형 모델", "설문 연결 모델"이라고 쓴다. 두 사람의 개발로그는 팀 목표만 같게 쓰고 나머지 항목은 각자 맡은 파트로 겹치지 않게 쓴다.

## 혼동 주의

이 프로젝트는 '확률과 통계' 수업의 KBO 홈 어드밴티지·관중 프로젝트와 별개다. 관중 수는 이 프로젝트와 관계가 없다.
