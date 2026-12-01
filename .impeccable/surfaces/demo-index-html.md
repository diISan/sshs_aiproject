---
version: 1
slug: "demo-index-html"
primary_target: "demo/index.html"
related_targets: []
---

# Surface: 발표 데모 (demo/index.html)

Mode: Operate. 발표자가 3분 동안 조작하고 청중(선생님, 같은 반 학생)이 교실 프로젝터로 본다. 기준 크기 1280×720, 1920×1080에서도 같은 구성.

## Job and content
- 예시 부원 한 명을 골라 자기·동료 2명의 1~5점 설문을 보여 주고, 발표자가 점수를 바로 고칠 수 있다.
- 설문 평균 → 모델 B(파일 `demo/data/model_b.js`, kind linear/centroid/mlp 교체 가능) → 유형 확률(전체 유형).
- 같은 유형에서 성적 상위 20%인 프로 선수-시즌 중 문항 백분위가 가장 가까운 시즌을 '닮은 목표 시즌'으로 제시(리그 필터: 전체/KBO/MLB, 후보 3개).
- 발전 방향: 문항마다 나와 목표 시즌의 백분위 차이. 차이가 큰 문항이 '키울 능력', 이미 목표 이상인 문항이 '강점'.
- 근거와 조건: 모델 이름과 정확도(평가자 3명·보통 잡음), "설문 점수와 프로 백분위의 대응이 맞다면" 조건, 예시 설문 표시.
- 기록지 입력, 문항 1점 향상 효과 표시는 하지 않는다(사용자 결정, 12/1).

## Direction contract
THESIS: 우리 부원 한 명이 주어인 표준 모델 데모 화면. 왼쪽에서 설문을 고치면 오른쪽에서 유형 → 닮은 목표 시즌 → 발전 방향이 즉시 바뀐다. 장식, 표지 화면, 카드 격자를 쓰지 않는다.
OWN-WORLD: 밝고 차분한 작업 화면. 중성 바탕에 남색 계열 한 가지 강조색, 유형 색은 타자 4·투수 5개 범주색을 데이터에만 쓴다. 시스템 한국어 산세리프(Pretendard 계열 대체), 숫자는 표 숫자. 얇은 경계선과 넓은 여백, 백분위는 Baseball Savant식 가로 막대.
STORY: 청중은 "기록이 없는 우리 부원도 설문 세 장으로 유형을 알 수 있고, 같은 유형의 잘한 프로 시즌과 비교하면 무엇을 키울지 보인다"를 이해한다. 발표자는 부원을 바꾸고 점수를 고쳐 결과가 바뀌는 것을 보여 준다.
FIRST VIEWPORT: 상단 막대(제목, 타자/투수, 예시 표시, 모델 표시) 아래 한 줄 문제 문장과 ①설문 ②유형 ③목표 시즌·발전 방향 단계 표시. 왼쪽 38%: 부원 선택 칩과 문항 × 평가자 점수 표(1~5 선택 버튼, 평균 열). 오른쪽 62%: 유형 결과 문장과 전체 유형 확률 막대, 그 아래 목표 시즌 카드와 문항별 나 vs 목표 백분위 막대. 스크롤 없이 1280×720에 들어간다.
FORM: canon(일반 데모 대시보드, 사용자가 표준 형식 선택), 후보 목록 밖. seed:cdba5856e6824961 (방향 뽑기는 외부 서비스에 닿지 못해 후보 없이 진행). 완성도 기준: Baseball Savant 선수 페이지 백분위 막대, Hugging Face Spaces 입력·출력 두 패널.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Open decisions
- 프로젝트 이름(가제 변경 예정). 화면에는 주제명을 줄여 쓴다.
- 실제 설문이 들어오면 `demo/data/demo_data.js`의 roster만 바꾼다.
