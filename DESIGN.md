---
name: 선수 유형 분석 발표 데모
description: 발표 데모 화면(demo/index.html) 한 장에만 적용하는 기록 사이트식 표준 데이터 화면 체계. 보고서, PPT 등 다른 화면의 규칙이 아니다.
colors:
  bar: "#18212c"
  bar-ink: "#ffffff"
  bar-ink-2: "#aeb8c5"
  bar-example: "#f3c969"
  example-ink: "#7a5600"
  changed: "#fff0b3"
  page: "#ffffff"
  head: "#eef0f3"
  head-2: "#f6f7f9"
  ink: "#141a22"
  ink-2: "#3c4552"
  ink-3: "#5a6472"
  line: "#cfd4db"
  line-2: "#e3e6ea"
  hover: "#f1f3f6"
  track: "#e4e7eb"
  fill: "#5a6472"
  fill-top: "#18212c"
  select: "#18212c"
  select-ink: "#ffffff"
  focus: "#1f5bd8"
  pct-low: "#5684d6"
  pct-mid: "#f7f7f8"
  pct-high: "#de6256"
  pct-style: "#aab1bb"
typography:
  display:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.55rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
  headline:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.3rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
  title:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 700
    lineHeight: 1.45
    fontFeature: "tnum"
  body:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  body-sm:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "0.92rem"
    fontWeight: 400
    lineHeight: 1.35
    fontFeature: "tnum"
  label:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 500
    lineHeight: 1.45
    fontFeature: "tnum"
rounded:
  cell: "3px"
  control: "4px"
spacing:
  cell-y: "0.3rem"
  cell-x: "0.55rem"
  block: "0.85rem"
  panel: "1rem"
  gutter: "1.5rem"
  column: "2rem"
components:
  topbar:
    backgroundColor: "{colors.bar}"
    textColor: "{colors.bar-ink}"
    height: "3rem"
    padding: "0 1.5rem"
  tab:
    textColor: "{colors.bar-ink-2}"
    typography: "{typography.title}"
    padding: "0 1.1rem"
  tab-selected:
    textColor: "{colors.bar-ink}"
  segmented-option:
    backgroundColor: "{colors.page}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.3rem 0.9rem"
  segmented-option-hover:
    backgroundColor: "{colors.hover}"
  segmented-option-selected:
    backgroundColor: "{colors.select}"
    textColor: "{colors.select-ink}"
  roster-button:
    backgroundColor: "{colors.page}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.25rem 0.5rem"
    width: "3.3rem"
  roster-button-selected:
    backgroundColor: "{colors.select}"
    textColor: "{colors.select-ink}"
  score-button:
    backgroundColor: "{colors.page}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    width: "2.6rem"
    height: "2.2rem"
  score-button-selected:
    backgroundColor: "{colors.select}"
    textColor: "{colors.select-ink}"
  table-header:
    backgroundColor: "{colors.head}"
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    padding: "0.3rem 0.55rem"
  table-cell:
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    padding: "0.28rem 0.55rem"
  percentile-cell:
    textColor: "{colors.ink}"
    rounded: "{rounded.cell}"
    padding: "0 0.6rem"
    height: "1.95rem"
  link-button:
    textColor: "{colors.ink-2}"
    typography: "{typography.body-sm}"
    padding: "0.25rem 0"
  prob-track:
    backgroundColor: "{colors.track}"
    height: "0.6rem"
  prob-fill:
    backgroundColor: "{colors.fill}"
  prob-fill-top:
    backgroundColor: "{colors.fill-top}"
---

# Design System: 선수 유형 분석 발표 데모

## Overview

**Creative North Star: "기록실의 선수 페이지"**

**적용 범위.** 이 문서는 발표 데모 화면(`demo/index.html`, `demo/style.css`, `demo/app.js`) 한 장의 시각 체계를 기록한다. 사용자가 데모 화면에 야구 기록 사이트의 표준 데이터 화면 형식을 쓰기로 정했다(12/1). 보고서, 발표 PPT 등 다른 화면은 이 문서를 프로젝트 전체 규칙으로 받아 쓰지 않는다. 다른 화면이 이 체계를 빌려 쓰려면 그때 사용자의 확인을 받는다.

화면은 스탯티즈, KBO 기록실, FanGraphs의 선수 페이지와 팀 페이지 형식을 따른다. 짙은 먹색 상단 막대 아래 흰 본문이 있고, 내용은 거의 모두 표다. 표 머리 행은 회색 바탕에 위쪽 2px 먹색 선을 두고, 행 사이는 1px 선으로 나눈다. 버튼은 흰 바탕에 1px 선, 선택되면 먹색으로 채운다. 화면 틀에는 색을 쓰지 않는다.

색은 백분위가 나오는 칸에 쓴다. 기록 사이트 관례대로 나쁨은 파랑, 중간은 거의 흰색, 좋음은 빨강이고, 그 사이는 연속으로 섞는다. 낮을수록 좋은 문항은 뒤집어 칠하고, 좋고 나쁨이 없는 성향 문항은 흰색에서 회색으로만 진해진다. 이 밖의 유채색은 예시 표시 황색과, 점수를 고친 직후 바뀐 값에 잠깐 깔리는 옅은 황색 두 가지뿐이다. 선수 유형은 이름으로만 구분한다. 두 화면(개인 결과, 팀 방향)은 상단 막대의 탭으로 오가고, 둘 다 1280×720에서 스크롤 없이 한 화면에 들어간다.

**Key Characteristics:**
- 먹색 상단 막대, 흰 본문, 회색 표 머리 행과 1px 선으로 된 평평한 화면
- 색은 백분위 칸의 나쁨-중간-좋음(파랑-흰색-빨강) 연속 색과 그 범례에 있고, 예외는 예시 표시와 바뀐 값 표시뿐이다
- 선택은 먹색 채움, 포커스는 3px 파랑 윤곽선
- Noto Sans KR 한 가족, 모든 숫자는 표 숫자
- 모든 크기를 rem으로 적고 루트 크기 하나로 화면 전체를 맞춘다

## Colors

먹색과 회색 단계가 화면 틀을 맡고, 유채색은 백분위 칸, 포커스 윤곽선, 예시 표시, 바뀐 값 표시 네 곳에만 있다.

### Primary
- **나쁨 파랑** (pct-low): 좋음 척도의 0 쪽 끝. 설문 표의 점수 칸과 평균 칸, 발전 방향 표의 '나', '목표' 칸 바탕에 쓴다.
- **중간 흰색** (pct-mid): 백분위 50. 순수한 흰색보다 아주 조금 어두워 흰 본문 위에서도 칸의 경계가 남는다. 두 척도의 공통 출발점이다.
- **좋음 빨강** (pct-high): 좋음 척도의 100 쪽 끝.
- **성향 회색** (pct-style): 성향 척도의 끝(`rgb(170, 177, 187)`). 좋고 나쁨이 없는 문항(better = 0: 초구 공략, 공을 오래 봄)은 백분위 0의 pct-mid에서 100의 pct-style까지 RGB로 직선 보간한다.

좋음 척도는 세 점 사이를 RGB로 직선 보간한다(0~0.5는 파랑과 흰색, 0.5~1은 흰색과 빨강). 색은 문항의 방향을 따른다. 높을수록 좋은 문항(better = 1)은 백분위를 그대로, 낮을수록 좋은 문항(better = −1: 3볼 카운트)은 `1 − 백분위`로 올린다. 설문 점수는 5등분 구간의 가운데 백분위 `(점수 − 0.5) / 5`로 읽어 같은 척도에 올린다(1점 0.1, 3점 0.5, 5점 0.9). 칸 위 글자는 언제나 먹색이며, 양 끝 색 위에서도 대비가 4.7:1 이상이다.

### Secondary
- **포커스 파랑** (focus): 키보드 포커스 윤곽선(3px, 2px 간격). 후보 시즌 링크와 팀 화면 부원 코드 링크의 마우스 오버 글자에도 쓰인다. 글자 선택 바탕은 포커스 파랑 22%를 흰 본문에 섞은 값이다(`color-mix(in srgb, var(--focus) 22%, var(--page))`).

### Tertiary
- **예시 표시 황색** (bar-example): 상단 막대 오른쪽의 "예시 설문 · 가상 부원 17명" 글자.
- **예시 표시 진황색** (example-ink): 예비 토큰. 지금 화면에서는 쓰지 않는다("예시 응답" 꼬리표를 없앴다).
- **바뀐 값 황색** (changed): 설문이나 기록을 고친 직후, 또는 판정 자료를 바꾼 직후 결과에서 달라진 글자 값(정보표의 유형, 목표 시즌 선수 이름, 유형 확률 값)의 바탕. 백분위 칸에는 쓰지 않는다. 처음 0.96초(40%)는 그대로 두었다가 2.4초에 걸쳐 투명해진다.

### Neutral
- **먹색 막대** (bar): 상단 막대 바탕. 선택 채움(select)과 1위 막대 채움(fill-top)도 같은 값이다.
- **막대 흰 글자, 막대 회색 글자** (bar-ink, bar-ink-2): 상단 막대의 제목과 선택된 탭, 부제와 선택되지 않은 탭.
- **흰 본문** (page): 본문과 버튼 바탕.
- **표 머리 회색** (head): 표 머리 행 바탕, 설문 표에서 고른 행의 문항 이름 칸 바탕.
- **보조 줄 회색** (head-2): 개인 결과 화면의 부원 선택 줄 바탕.
- **먹색** (ink): 본문 글자, 표 머리 행 위쪽 2px 선, 수정 줄 위쪽 2px 선, 고른 칸의 2px 테두리.
- **진회색** (ink-2): 표 머리 글자, 정보표의 항목 칸, 목표 시즌 부가 줄, 판단 열.
- **회색** (ink-3): 점수 기준, 범례, 참고 행, 비활성 링크 버튼(불투명도 0.6). 흰 본문 대비 6.0:1, 보조 줄 대비 5.6:1.
- **선** (line): 버튼 테두리, 표 머리 행 아래선, 영역을 나누는 1px 선.
- **옅은 선** (line-2): 표 본문 행 사이 선.
- **마우스 오버 회색** (hover): 버튼의 마우스 오버 바탕.
- **막대 홈, 막대 채움** (track, fill, fill-top): 유형 확률 막대와 훈련 효과 막대. 채움은 회색이고 1위 행만 먹색이다.

### Named Rules
**The Percentile-Only Color Rule.** 유채색 바탕은 백분위 칸과 그 범례 막대에만 쓴다. 예외는 예시 표시 황색과 바뀐 값 황색 두 가지다. 탭, 버튼, 제목, 선, 막대 채움, 유형 이름에는 색을 쓰지 않는다.

**The Goodness Direction Rule.** 백분위 칸의 빨강은 좋음, 파랑은 나쁨을 뜻한다. 낮을수록 좋은 문항은 뒤집어 칠하고, 좋고 나쁨이 없는 성향 문항은 흰색-회색 척도로 칠한다. 범례는 '나쁨'과 '좋음'으로 적는다.

**The Name-Not-Hue Rule.** 선수 유형은 이름으로 구분한다. 유형마다 색을 정하지 않는다.

**The Example Marker Rule.** 황색(bar-example, example-ink)은 보이는 값이 예시라는 표시에만 쓴다. 경고나 강조로 넓히지 않는다.

**The Changed-Value Rule.** 바뀐 값 황색(changed)과 백분위 칸의 2px 먹색 밑줄은 점수를 고친 직후 달라진 값에만 2.4초 동안 두고 사라지게 한다. 계속 남는 강조로 쓰지 않는다. 백분위 칸은 바탕색이 곧 값이므로 바탕을 덮지 않고 밑줄만 더한다.

## Typography

**Body Font:** Noto Sans KR 400·500·700 (Apple SD Gothic Neo, Malgun Gothic, sans-serif 대체). 한글 음절과 라틴 범위로 줄인 woff2를 `demo/assets/fonts/`에 두어 네트워크 없이도 같은 글꼴로 보인다.

**Character:** 글꼴은 하나만 쓰고 크기 여섯 단계와 굵기 세 단계로 위계를 만든다. 모든 숫자는 표 숫자(`font-variant-numeric: tabular-nums`)이고 값 열은 오른쪽 정렬한다.

### Hierarchy
루트 글자 크기는 `clamp(12px, min(1.25vw, 2.2222vh), 24px)`이고 1280×720에서 16px이다. 아래 rem 값은 모두 이 루트를 기준으로 한다.
- **Display** (700, 1.55rem, 줄 간격 1.2): 부원 코드 제목 한 곳(H01).
- **Headline** (700, 1.3rem, 줄 간격 1.25): 목표 시즌의 선수 이름.
- **Title** (700, 1.05rem): 블록 제목(목표 시즌, 발전 방향, 추천 타순 등), 상단 막대 제목. 같은 크기를 500으로 탭에, 500·700으로 설문 칸 값과 점수 버튼에 쓴다.
- **Body** (400, 1rem, 줄 간격 1.45): 기본 본문, 표 본문, 분할 버튼, 부원 버튼, 유형 확률.
- **Body-sm** (400, 0.92rem, 줄 간격 1.35): "3점 = 리그 평균" 줄, 정보표 항목 칸, 목표 시즌 부가 줄, 작은 분할 버튼, 상단 막대 예시 표시(500).
- **Label** (500, 0.85rem): 표 머리 글자, 범례. 화면에서 가장 작은 글자다.

### Named Rules
**The Six-Step Rule.** 글자 크기는 0.85, 0.92, 1, 1.05, 1.3, 1.55rem 여섯 단계만 쓴다. 0.85rem보다 작게 쓰지 않는다.

**The Projector Scale Rule.** 글자, 간격, 막대 크기는 모두 rem으로 적는다. px는 1~3px 선과 3~4px 모서리에만 쓴다.

**The Noun-Phrase Rule.** 화면 글은 기록 사이트처럼 낱말과 명사구로만 적는다("단타·주루형", "적은 삼진, 많은 단타·도루·번트", "보강", "기본 대비 −0.42점"). 서술 문장, 한 문장짜리 각주, 조작 안내, 결론을 풀어 쓴 제목, 표 아래 설명 줄은 두지 않는다. 정의가 필요한 표 머리는 마우스 오버 설명(title)으로만 둔다(12/1 사용자 결정).

## Layout

화면은 세로 flex로 상단 막대(3rem), 화면별 머리 줄, 남은 높이를 채우는 본문 격자로 이루어진다. 좌우 바깥 여백은 1.5rem, 본문 열 사이 간격은 2rem, 블록 사이는 0.85rem 안팎이다.

- **상단 막대:** 왼쪽 제목과 부제, 가운데 탭, 오른쪽 예시 표시의 `1fr auto 1fr` 세 칸 격자.
- **개인 결과:** 보조 줄(타자/투수 분할 버튼, 부원 코드 버튼, 되돌리기 링크) 아래 37:63 두 열. 왼쪽은 판정 자료 분할 버튼(설문/기록/설문+기록)과 범례를 양 끝에 둔 머리 줄, 그 아래 설문 점수표와 수정 줄, 또는 기록 한 줄 입력표와 문항 환산표다. 오른쪽은 위에 부원 코드 제목과 선수 정보표(유형, 특징, 판정 자료, 정확도, 고친 부원이면 처음 값)와 유형 확률(1.12:0.88), 1px 선 아래에 목표 시즌과 발전 방향(1:1.15).
- **팀 방향:** 머리말 없이 1.45:0.85:1 세 열. 첫 열은 결론(항목, 결론, 유지율, 판단)과 부원 유형 비율(가로 표 두 개), 둘째 열은 추천 타순과 훈련 효과, 셋째 열은 작전과 투수 운용이다.

화면 폭 900px 이하에서는 루트를 15px로 고정하고 모든 격자를 한 열로 쌓는다. 이 배치는 확인용이고 발표용이 아니다.

### Named Rules
**The One Screen Rule.** 1280×720에서 두 탭 모두 스크롤 없이 한 화면에 들어가야 한다. 내용을 더할 때는 이 조건을 먼저 확인한다.

## Elevation & Depth

그림자는 없다. 층은 상단 막대의 먹색, 표 머리와 보조 줄의 회색 바탕, 1px 선과 2px 먹색 선으로 나눈다. 2px 먹색 선은 표 머리 행 위쪽과 점수 수정 줄 위쪽에만 둔다.

### Named Rules
**The Rule-Line Rule.** 영역은 선과 바탕 명도로만 나눈다. 그림자, 흐림, 띄운 카드로 깊이를 만들지 않는다.

## Shapes

모서리는 거의 직각이다. 분할 버튼 틀, 부원 버튼, 점수 버튼은 4px, 설문 표의 점수 칸은 3px이다. 표, 막대, 상단 막대, 탭에는 모서리 반경이 없다. 원과 알약형은 쓰지 않는다.

## Components

컴포넌트는 기록 사이트의 기본 조작 요소 그대로다. 선택되지 않은 상태는 흰 바탕에 1px 선, 선택된 상태는 먹색 채움에 흰 글자다.

### 상단 막대와 탭
- **구조:** 먹색 막대 위 글자 탭 두 개(개인 결과, 팀 방향). `role="tablist"`.
- **상태:** 선택되지 않은 탭은 회색 글자 500, 마우스 오버에서 흰 글자. 선택된 탭은 흰 글자 700과 아래쪽 3px 흰 선. 포커스 윤곽선은 안쪽(−3px)으로 그린다.

### 분할 버튼 (타자/투수, 리그 필터)
- **구조:** 1px 선과 4px 모서리의 틀 안에 칸을 붙여 놓고 칸 사이를 1px 선으로 나눈다. `role="radiogroup"`.
- **크기:** 기본(1rem, 0.3rem 0.9rem)과 작은 것(0.92rem, 0.15rem 0.7rem).
- **상태:** 마우스 오버는 hover 바탕, 선택은 먹색 채움. 포커스 윤곽선은 안쪽으로 그린다.

### 부원 버튼과 점수 버튼
- **부원 버튼:** 최소 폭 3.3rem, 1px 선, 4px 모서리의 익명 코드 버튼. 응답을 고친 부원은 코드 뒤에 `*`를 붙인다.
- **점수 버튼:** 2.6rem × 2.2rem, 700, 1~5 다섯 개. 숫자 키로도 고른다.
- **상태:** 둘 다 선택되면 먹색 채움, 마우스 오버는 hover 바탕. 바뀜은 0.15초.

### 기록 표
- **머리 행:** 회색 바탕, 진회색 글자(Label), 위 2px 먹색 선, 아래 1px 선.
- **본문 행:** 행 사이 옅은 선, 값 열은 오른쪽 정렬. 결론 행은 700, 참고 행은 회색 글자.

### 백분위 칸 (signature)
- **설문 표:** 각 점수가 최소 높이 1.95rem의 버튼 칸이고 바탕이 그 점수의 좋음 색(성향 문항은 성향 회색)이다. 평균 칸도 같은 규칙으로 칠한다. 마우스 오버는 회색 1px 테두리, 고른 칸은 2px 먹색 테두리다. 고른 칸이 있는 행은 문항 이름을 700 먹색으로 쓰고 그 칸만 표 머리 회색(head) 바탕을 깐다. 밑줄은 긋지 않는다.
- **발전 방향 표:** '나'와 '목표' 두 열이 백분위 색 칸이고, 낮을수록 좋은 문항은 뒤집은 값으로, 성향 문항은 성향 회색으로 칠한다. 키울 능력 행은 문항과 판단을 700으로 쓴다.
- **범례:** 설문 표 머리 줄 오른쪽에 '나쁨' 5rem 색 막대 '좋음'을 두고, 타자일 때 성향 회색 칸과 '성향'을 덧붙인다. 색 막대는 좋음 척도의 세 점을 잇는 가로 그라데이션이다. 낮을수록 좋은 3볼 카운트 문항은 문항 이름의 마우스 오버 설명으로만 밝힌다.
- **바뀜:** 바탕색은 0.2~0.25초로 바뀐다. 점수를 고친 직후 값이 달라진 칸(발전 방향 표의 '나', '목표')은 바탕색을 그대로 두고 숫자 아래 2px 먹색 밑줄(간격 0.2em)을 2.4초에 걸쳐 지운다.

### 막대 행 (유형 확률, 훈련 효과)
- **구조:** 이름 열, 0.6rem 높이의 회색 홈, 값 열. 채움은 회색이고 1위 행만 먹색 채움과 700 글자다.
- **바뀜:** 폭은 0.25초 `cubic-bezier(0.16, 1, 0.3, 1)`로 옮긴다.

### 링크 버튼과 링크
- **링크 버튼:** 바탕 없이 밑줄 글자(Body-sm, 진회색). 마우스 오버에서 먹색, 비활성일 때 밑줄 없이 회색(ink-3) 글자에 불투명도 0.6.
- **후보 시즌 링크, 부원 코드 링크:** 목표 시즌의 다른 후보와 팀 화면 표의 부원 코드는 밑줄 먹색 글자이고 마우스 오버에서 포커스 파랑이 된다. 부원 코드를 누르면 그 부원의 개인 결과로 간다.
- 계속 남는 밑줄은 누를 수 있는 링크에만 쓴다. 선택을 밑줄로 표시하지 않는다. 바뀐 백분위 칸에 2.4초 동안 사라지는 밑줄이 유일한 예외다.

### 선수 정보표와 바뀐 값
- **선수 정보표:** 위 2px 먹색 선, 왼쪽 항목 칸(표 머리 회색 바탕, 진회색 0.92rem, 폭 5.6rem)과 오른쪽 값 칸의 두 열 표. 유형 칸은 1위가 50% 이상이면 유형 이름(700), 2위가 1위의 0.6배 이상이면 "유형 / 유형", 그 밖이면 "유형 (불확실)". 정확도 칸은 숫자만 두고 기준(설문 평가자 3명)은 마우스 오버 설명으로 둔다. 고친 부원은 마지막에 "처음 값" 행이 붙는다.
- **바뀐 값 표시:** 입력을 고치거나 판정 자료를 바꾸면 정보표의 유형, 목표 시즌 선수 이름, 유형 확률 값 중 달라진 것에 바뀐 값 황색 바탕을 깔고 2.4초에 걸쳐 지운다. 팀 방향은 고친 입력으로 다시 계산해 열 때, 처음 설문을 같은 방식으로 계산한 결과와 글자가 다른 표 칸에 같은 표시를 한다.

### 점수 수정 줄
- 1~5 점수 버튼 오른쪽에 진회색 Body-sm으로 "3점 = 리그 평균" 한 줄만 둔다. 점수별 행동 기준 문구는 화면에 두지 않는다(12/1 사용자 결정).

### 기록 입력
- **기록 한 줄:** 기록 사이트 기록표처럼 머리 행에 줄임말(타석, 타수, 안타, 2타, 3타, 홈런, 4사구, 삼진, 희비, 도루, 도실 / 경기, 이닝, 타자, 삼진, 4사구), 본문 행에 입력 칸을 둔다. 칸은 1px 선, 3px 모서리, 가운데 정렬 1rem 500 표 숫자이고, 마우스 오버에서 회색 테두리, 포커스에서 먹색 테두리와 포커스 파랑 윤곽선이다. 숫자만 받는다(이닝은 소수 한 자리).
- **문항 환산표:** 문항, 지표, 기록, 점수 네 열. 점수 칸은 설문 평균 칸과 같은 백분위 색과 700 글자다. 기록으로 못 재는 문항은 회색 글자 행으로 두고 지표 칸에 '설문'이라 적는다.

### 팀 화면의 표
- **다시 계산한 결과:** 결론 제목 오른쪽에 진회색 0.8125rem 400 글자로 '수정 반영'(계산 중에는 '계산 중')을 둔다. 유지율과 판단 칸은 '–'이고 행에 방향, 참고 구분을 두지 않는다.
- **부원 유형 비율:** 타자와 투수 각각 유형 이름을 머리 행으로 둔 가로 표 한 줄. 유형 이름이 길면 머리 칸 안에서 줄을 바꾸고, 첫 칸('타자', '투수', '비율')은 줄을 바꾸지 않는다.

### 움직임
- 상태 변화는 0.15초, 데이터 변화는 0.2~0.25초, 바뀐 값 표시는 2.4초 `cubic-bezier(0.16, 1, 0.3, 1)`다. `prefers-reduced-motion: reduce`에서는 바뀐 값 표시를 포함해 모든 전이와 애니메이션을 끈다.

## Do's and Don'ts

### Do:
- **Do** 백분위 값은 좋음 방향에 맞춰 pct-low → pct-mid → pct-high 연속 색 칸으로 보이고, 성향 문항은 pct-mid → pct-style로 보이며, 글자는 먹색으로 둔다.
- **Do** 사용자의 수정으로 값이 바뀌면 바뀐 값 표시로 잠깐 짚고, 처음 결과를 한 줄로 남긴다.
- **Do** 선택 상태는 먹색 채움, 포커스는 3px 포커스 파랑 윤곽선과 2px 간격으로 표시한다.
- **Do** 새 표는 회색 머리 행, 위 2px 먹색 선, 행 사이 1px 선 형식을 따른다.
- **Do** 새 요소의 크기를 rem으로 적어 루트 `clamp(12px, min(1.25vw, 2.2222vh), 24px)`를 따르게 한다.
- **Do** 예시 값이 보이는 자리에는 예시 표시를 함께 둔다.
- **Do** 1280×720에서 두 탭 모두 스크롤 없이 들어가는지 확인한다.

### Don't:
- **Don't** 이 문서를 데모 화면 밖(보고서, PPT 등)의 기본 규칙으로 쓰지 않는다.
- **Don't** 유형마다 색을 정하거나 탭, 버튼, 제목, 선, 막대 채움에 유채색을 쓰지 않는다.
- **Don't** 낮을수록 좋은 문항을 뒤집지 않고 칠하거나, 성향 문항에 파랑-빨강 척도를 쓰지 않는다.
- **Don't** 선택 상태나 계속 남는 강조에 밑줄을 쓰지 않는다. 밑줄은 링크 표시다.
- **Don't** 단계 표시, 알약, 배지, 색 띠, 둥근 카드 묶음을 더하지 않는다.
- **Don't** 그림자로 영역을 띄우지 않는다.
- **Don't** 0.85rem보다 작은 글자를 쓰지 않는다.
