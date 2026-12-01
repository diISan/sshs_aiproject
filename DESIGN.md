---
name: 선수 유형 분석 발표 데모
description: 발표 데모 화면(demo/index.html) 한 장에만 적용하는 밝은 작업 화면 체계. 팀 화면, 보고서 화면 등 다른 화면의 규칙이 아니다.
colors:
  bg: "#eef1f5"
  surface: "#ffffff"
  ink: "#141a24"
  ink-2: "#3f4858"
  ink-3: "#5d6677"
  line: "#d5dbe4"
  line-2: "#e6eaf0"
  track: "#e3e8ef"
  accent: "#1c4596"
  accent-ink: "#ffffff"
  accent-soft: "#e4ebf8"
  warn-bg: "#fff3d6"
  warn-ink: "#6b4a00"
  t0: "#c4520c"
  t1: "#0d8463"
  t2: "#7446b8"
  t3: "#b0306c"
  t4: "#9a6c12"
typography:
  display:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 700
    lineHeight: 1.45
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  headline:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.3rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
  title:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.15rem"
    fontWeight: 700
    lineHeight: 1.45
    fontFeature: "tnum"
  title-sm:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: 1.45
    fontFeature: "tnum"
  body-lg:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 400
    lineHeight: 1.4
    fontFeature: "tnum"
  body:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  body-sm:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  label:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 500
    lineHeight: 1.45
    fontFeature: "tnum"
  caption:
    fontFamily: "Noto Sans KR, Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    fontSize: "0.78rem"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
rounded:
  xs: "3px"
  sm: "4px"
  md: "6px"
  lg: "8px"
  pill: "999px"
spacing:
  xs: "0.35rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
components:
  panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    padding: "1rem 1.15rem"
  segmented-option:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    padding: "0.3rem 0.9rem"
  segmented-option-hover:
    backgroundColor: "{colors.line-2}"
  segmented-option-selected:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
  roster-chip:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0.3rem 0"
  roster-chip-selected:
    backgroundColor: "{colors.accent-soft}"
    textColor: "{colors.ink}"
  rater-tab:
    textColor: "{colors.ink-3}"
    typography: "{typography.label}"
    padding: "0.3rem 0.7rem 0.35rem"
  rater-tab-selected:
    textColor: "{colors.accent}"
  score-button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    width: "1.75rem"
    height: "1.6rem"
  score-button-selected:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
  button-quiet:
    textColor: "{colors.accent}"
    typography: "{typography.caption}"
    rounded: "{rounded.sm}"
    padding: "0.2rem 0.45rem"
  button-quiet-hover:
    backgroundColor: "{colors.accent-soft}"
  prob-track:
    backgroundColor: "{colors.track}"
    rounded: "{rounded.xs}"
    height: "0.7rem"
  target-band:
    textColor: "{colors.ink}"
    padding: "0.6rem 0.75rem"
  alt-pill:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.pill}"
    padding: "0.15rem 0.55rem"
  tag-example:
    backgroundColor: "{colors.warn-bg}"
    textColor: "{colors.warn-ink}"
    typography: "{typography.caption}"
    rounded: "{rounded.pill}"
    padding: "0.2rem 0.55rem"
  badge-grow:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.xs}"
    padding: "0.05rem 0.35rem"
  badge-strong:
    backgroundColor: "{colors.line-2}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.xs}"
    padding: "0.05rem 0.35rem"
  badge-style:
    textColor: "{colors.ink-3}"
    rounded: "{rounded.xs}"
    padding: "0.05rem 0.35rem"
---

# Design System: 선수 유형 분석 발표 데모

## Overview

**Creative North Star: "교실 프로젝터 위의 작업 화면"**

**적용 범위.** 이 문서는 발표 데모 화면(`demo/index.html`, `demo/style.css`, `demo/app.js`) 한 장의 시각 체계를 기록한다. 이 방향(일반적인 데모 대시보드 형식)은 사용자가 데모 화면에만 쓰기로 고른 것이다. 앞으로 만들 팀 화면, 보고서 화면 등 다른 화면은 이 문서를 프로젝트 전체 규칙으로 받아 쓰지 않고, 각자 방향을 따로 정한다. 다른 화면이 이 체계를 빌려 쓰려면 그때 사용자의 확인을 받는다.

화면은 발표자가 3분 동안 조작하고 청중이 교실 뒤쪽에서 함께 보는 작업 화면이다. 옅은 회청색 바탕 위에 흰 패널 두 개를 왼쪽(설문, 38%)과 오른쪽(결과, 62%)에 놓고, 그 위에 상단 막대와 한 줄 문제 문장을 둔다. 1280×720에서 스크롤 없이 한 화면에 들어가며, 루트 글자 크기가 화면 크기에 맞춰 함께 커지고 작아지므로 1920×1080에서도 같은 구성이 된다.

강조색은 남색 한 가지이고 선택, 조작, 진행 단계에만 쓴다. 유형을 나타내는 다섯 개 범주색은 데이터(유형 확률 막대, 부원 칩의 점, 목표 시즌 띠, 백분위 막대)와 유형 이름에만 쓴다. 깊이는 그림자 대신 1px 경계선과 바탕 명도 차이로 나타낸다. 장식, 표지 화면, 카드 격자는 쓰지 않는다.

**Key Characteristics:**
- 중성 바탕, 흰 패널, 1px 경계선으로 나눈 평평한 화면
- 남색 강조색 하나, 데이터에만 쓰는 유형 범주색 다섯 개
- 모든 크기를 rem으로 적고 루트 크기 하나로 화면 전체를 맞춘다
- 숫자는 모두 표 숫자(tabular-nums)
- 백분위는 Baseball Savant 선수 페이지와 같은 계열의 가로 막대 위 점으로 보인다

## Colors

차분한 회청색 중성색 위에 남색 하나가 조작을 맡고, 유형 범주색은 데이터만 맡는다.

### Primary
- **짙은 남색** (accent): 선택된 분할 버튼, 선택된 1~5 점수 버튼, 선택된 평가자 탭의 글자와 밑줄, 진행 단계 번호 원과 연결선, 조용한 버튼의 글자, 포커스 윤곽선(3px), '키울 능력' 배지 바탕. 텍스트 선택 영역 바탕에도 쓴다.
- **흰 글자** (accent-ink): 남색 바탕 위의 글자.
- **옅은 남색** (accent-soft): 문제 문장 줄의 바탕, 선택된 부원 칩의 바탕, 설문 표에서 마우스를 올린 문항 행의 바탕, 조용한 버튼의 마우스 오버 바탕.

### Tertiary (유형 범주색, 데이터 전용)
- **주황** (t0), **초록** (t1), **보라** (t2), **자홍** (t3), **황토** (t4): 유형 번호 0~4에 순서대로 대응한다. 타자는 t0~t3 네 개, 투수는 t0~t4 다섯 개를 쓴다. 코드에서는 `var(--t{k})`를 `--tc` 또는 `--dot` 변수로 넘겨 쓴다. 흰 바탕 위 대비는 4.6:1 이상이고, 글자로 쓸 때는 1.6rem 굵은 유형 이름처럼 큰 글자에만 쓴다.

### Neutral
- **회청색 바탕** (bg): 페이지 바탕. 패널과 상단 막대는 이 위에 흰색으로 놓인다.
- **흰 면** (surface): 상단 막대, 두 패널, 분할 버튼 틀, 후보 시즌 알약 버튼의 바탕.
- **먹색** (ink): 본문 글자, 유형 결과 문장, '나'를 나타내는 백분위 점.
- **진회색** (ink-2): 보조 본문, 선택되지 않은 버튼 글자, 문항 이름.
- **회색** (ink-3): 표 머리글, 힌트, 각주, 범례. 흰 바탕 대비 5.8:1로 작은 글자에도 쓴다.
- **경계선** (line): 패널 테두리, 상단 막대와 문제 줄의 아래선, 버튼 테두리, 백분위 막대의 50 기준선.
- **옅은 경계선** (line-2): 설문 표 행 사이 선, 마우스 오버 바탕, '강점' 배지 바탕.
- **막대 홈** (track): 유형 확률 막대와 백분위 막대의 빈 홈.
- **예시 표시 노랑** (warn-bg, warn-ink): 상단 막대의 "예시 설문 · 실제 부원 아님" 표시에만 쓴다.

### Named Rules
**The Data-Only Type Color Rule.** t0~t4는 유형 데이터와 유형 이름에만 쓴다. 버튼, 탭, 경계선, 제목 같은 화면 틀에는 쓰지 않으며, 유형 색이 나오는 자리에는 항상 유형 이름이 함께 있다.

**The One Navy Rule.** 조작할 수 있거나 지금 선택된 것은 남색 하나로 표시한다. 두 번째 강조색을 더하지 않는다.

**The Example Marker Rule.** 노랑(warn-bg, warn-ink)은 화면에 보이는 값이 예시라는 표시에만 쓴다. 경고나 강조 용도로 넓히지 않는다.

## Typography

**Body Font:** Noto Sans KR 400·500·700 (Apple SD Gothic Neo, Malgun Gothic, sans-serif 대체). 한글 음절과 라틴 범위로 줄인 woff2를 `demo/assets/fonts/`에 두어 오프라인에서도 같은 글꼴로 보인다.

**Character:** 글꼴은 하나만 쓰고 굵기(400, 500, 700)와 크기로 위계를 만든다. 숫자는 모두 표 숫자여서 점수와 백분위가 바뀌어도 열이 흔들리지 않는다. 한국어 줄바꿈은 어절 단위(`word-break: keep-all`)로 한다.

### Hierarchy
루트 글자 크기는 `clamp(12px, min(1.25vw, 2.2222vh), 24px)`이고 1280×720에서 16px이다. 아래 rem 값은 모두 이 루트를 기준으로 한다.
- **Display** (700, 1.6rem, 자간 -0.02em): 유형 결과 문장("…의 유형은 ○○형에 가깝다"). 유형 이름만 해당 유형 색으로 칠한다.
- **Headline** (700, 1.3rem, 줄 간격 1.2): 목표 시즌의 선수 이름과 시즌. 상단 막대 제목(1.25rem, 자간 -0.01em)도 같은 단계다.
- **Title** (700, 1.15rem): 패널 제목(설문). **Title-sm** (700, 1rem): 결과 패널의 소제목(닮은 목표 시즌, 발전 방향).
- **Body-lg** (400, 1.05rem, 줄 간격 1.4): 유형 설명과 발전 방향 요약 문장. 청중이 읽어야 하는 결론 문장이다.
- **Body** (400, 1rem, 줄 간격 1.45): 기본 본문, 분할 버튼(큰 것).
- **Body-sm** (400, 0.95rem): 문제 문장, 백분위 막대의 문항 이름, 목표 시즌 기록 숫자(700).
- **Label** (500, 0.85rem): 부원 칩, 평가자 탭, 설문 표 본문, 진행 단계, 유형 확률 막대의 이름과 값.
- **Caption** (400, 0.78rem): 힌트, 각주, 모델 이름, 예시 표시, 작은 분할 버튼, 배지. 화면에서 가장 작은 글자이며 이보다 작게 쓰지 않는다(범례와 표 머리글 0.75rem이 유일한 예외).

### Named Rules
**The Projector Scale Rule.** 글자, 간격, 막대 크기는 모두 rem으로 적는다. px는 1~3px 경계선과 작은 모서리 반경에만 쓴다. 그래야 루트 크기 하나로 1280×720과 1920×1080이 같은 구성이 된다.

**The Tabular Figures Rule.** 숫자가 나오는 모든 곳은 표 숫자로 쓰고, 값 열은 오른쪽 정렬한다.

## Layout

본문은 상단 막대, 문제 줄, 두 패널, 각주 네 줄의 격자(`grid-template-rows: auto auto 1fr auto`)다. 두 패널은 38:62 비율이고 사이 간격과 위 여백은 1rem, 좌우 바깥 여백은 1.5rem이다. 결과 패널 안에서는 유형 결과와 확률 막대가 위에 있고, 그 아래 1px 선으로 나눈 42:58 두 칸에 목표 시즌과 발전 방향이 놓인다(사이 1.25rem).

상단 막대는 왼쪽 제목, 가운데 타자/투수 분할 버튼, 오른쪽 예시 표시와 모델 이름의 세 칸 격자다. 문제 줄은 왼쪽에 문장, 오른쪽에 번호 원으로 된 진행 단계 세 개를 둔다.

간격은 큰 단위(1.5rem 바깥 여백, 1rem 패널 간격과 패널 안쪽 여백, 0.75rem 블록 사이)와 컴포넌트 안쪽의 작은 단위(0.2~0.6rem)로 나뉜다. 작은 단위는 고정된 단계가 없고 요소마다 조금씩 다르다.

화면 폭 900px 이하에서는 루트를 15px로 고정하고, 상단 막대와 두 패널, 결과 두 칸을 모두 한 열로 쌓는다. 부원 칩은 6열에서 4열로 줄고 설문 표의 '세 명' 열은 숨긴다. 이 배치는 발표용이 아니라 확인용이다.

### Named Rules
**The One Screen Rule.** 1280×720에서 스크롤 없이 설문 입력과 결과 전체가 한 화면에 보여야 한다. 내용을 더할 때는 이 조건을 먼저 확인한다.

## Elevation & Depth

그림자로 띄우지 않는다. 흰 패널과 회청색 바탕의 명도 차이, 1px 경계선(line), 행 사이의 옅은 선(line-2)으로 층을 나눈다. box-shadow는 선택된 부원 칩의 테두리를 2px로 보이게 하는 안쪽 1px 남색 선(`inset 0 0 0 1px`) 한 곳에만 있고, 이것은 선택 표시이지 높이 표현이 아니다.

### Named Rules
**The Hairline Rule.** 층은 1px 선과 바탕 명도로만 나눈다. 바깥 그림자, 흐림, 그라데이션으로 깊이를 만들지 않는다.

## Shapes

모서리는 작고 일정하다. 패널은 8px, 칩·분할 버튼 틀은 6px(`--r`), 분할 버튼 안쪽 칸·점수 버튼·조용한 버튼은 4px, 배지·막대 홈은 2~3px이다. 예시 표시와 후보 시즌 버튼은 완전한 알약형(999px)이다. 원은 진행 단계 번호, 부원 칩의 유형 점, 백분위 막대의 '나'와 '목표' 점에만 쓴다. 유형 확률 막대 앞의 유형 색 표시는 2px 모서리의 작은 사각형이다.

## Components

컴포넌트는 조용하고 촘촘하다. 선택되지 않은 상태는 흰 바탕에 1px 경계선, 선택된 상태는 남색으로 채운다.

### 분할 선택 버튼 (타자/투수, 리그 필터)
- **구조:** 1px 경계선과 6px 모서리의 흰 틀 안에 2px 간격으로 칸을 둔다. 실제 입력은 숨긴 라디오 버튼이고 `role="radiogroup"`으로 묶는다.
- **크기:** 큰 것(상단 막대, 1rem, 0.35rem 1.4rem)과 작은 것(리그 필터, 0.78rem, 0.15rem 0.6rem).
- **상태:** 마우스 오버는 옅은 경계선 바탕, 선택은 남색 바탕에 흰 글자, 키보드 포커스는 3px 남색 윤곽선. 바뀜은 160ms.

### 부원 선택 칩
- **구조:** 6열 격자(좁은 화면 4열)의 같은 폭 칩. 익명 코드 앞에 그 부원의 가장 가능성 높은 유형 색 점(0.55rem 원)을 둔다.
- **상태:** 선택된 칩은 남색 테두리 2px로 보이고 옅은 남색 바탕, 먹색 글자가 된다. 마우스 오버는 옅은 경계선 바탕.

### 평가자 탭
- **구조:** 아래 1px 선 위에 놓인 글자 탭(자기, 동료 1, 동료 2). `role="tablist"`.
- **상태:** 선택된 탭은 남색 글자와 3px 남색 밑줄. 나머지는 회색 글자, 마우스 오버에서 먹색.

### 1~5 점수 버튼
- **구조:** 문항마다 다섯 칸(1.75rem × 1.6rem, 4px 모서리, 3px 간격)의 숨긴 라디오 버튼.
- **상태:** 선택된 점수는 남색으로 채운다. 마우스 오버는 테두리만 남색. 바뀜은 140ms.
- **설문 표:** 문항, 점수, 세 명의 점수(회색, 작은 글자), 평균(700, 0.95rem) 열. 행 사이에 옅은 선을 두고, 마우스를 올린 문항 행은 옅은 남색으로 칠하고, 표 아래에 그 문항의 점수 기준을 보인다.

### 유형 확률 막대
- **구조:** 이름 열(8.5rem, 유형 색 사각형 + 이름), 막대, 값 열(3rem, 오른쪽 정렬). 전체 유형을 모두 보인다.
- **막대:** 0.7rem 높이의 홈(track, 3px 모서리) 안을 유형 색으로 채운다. 폭은 `transform: scaleX(var(--p))`로 바꾼다.
- **상태:** 가장 높은 유형 행은 이름과 값을 700으로 쓴다.

### 목표 시즌 띠
- **구조:** 위쪽 2px 유형 색 선과, 유형 색 7%를 흰색에 섞은 옅은 바탕(`color-mix(in srgb, var(--tc) 7%, var(--surface))`)의 띠. 카드처럼 테두리로 감싸지 않는다.
- **내용:** 선수 이름·시즌(Headline), 리그·팀(0.82rem), 순위 설명(0.78rem), 기록 4칸 격자(이름 0.8rem 회색, 값 0.95rem 700).
- **다른 후보:** 띠 아래 알약형 버튼(999px, 1px 경계선)으로 후보 시즌을 바꾼다. 마우스 오버에서 테두리 남색.

### 나 vs 목표 백분위 막대
- **구조:** 문항 이름 열(6.2rem), 막대, 값 열(5.6rem, "나 → 목표"). 막대는 0.3rem 높이의 홈 위에 50 지점의 1px 기준선을 둔다.
- **표시:** '나'는 먹색으로 채운 원(0.8rem), '목표'는 흰 바탕에 2px 유형 색 테두리 원(0.95rem). 두 점 사이 구간은 유형 색 45% 투명도로 칠한다.
- **상태:** 키울 능력 행은 문항 이름을 700 먹색으로 쓴다. 요약 문장 안의 문항 이름에는 유형 색 3px 밑줄을 긋는다.
- **범례:** 소제목 오른쪽에 같은 두 점 모양으로 '나', '목표 시즌'을 적는다.

### 배지
- **키울 능력:** 남색 바탕, 흰 글자, 700, 3px 모서리.
- **강점:** 옅은 경계선 바탕, 진회색 글자.
- **성향(높을수록 좋다고 정하지 않은 성향 문항):** 바탕 없이 1px 경계선, 회색 글자, 500.

### 조용한 버튼과 예시 표시
- **조용한 버튼:** "예시 응답으로 되돌리기"처럼 패널 머리의 보조 조작. 바탕 없이 남색 글자(0.78rem), 마우스 오버에서 옅은 남색 바탕, 비활성일 때 회색 글자.
- **예시 표시:** 상단 막대 오른쪽의 노란 알약(0.78rem, 500).

### 진행 단계
- 문제 줄 오른쪽의 세 단계(설문, 유형, 목표 시즌·발전 방향). 1.2rem 남색 원 안에 흰 번호를 CSS 카운터로 넣고, 단계 사이를 1rem 남색 선으로 잇는다.

### 움직임
- 데이터가 바뀔 때(확률 막대 폭, 백분위 점 위치, 두 점 사이 구간) 420ms `cubic-bezier(0.16, 1, 0.3, 1)`로 옮긴다. 조작 요소의 상태 변화는 140~160ms에 같은 곡선을 쓴다.
- `prefers-reduced-motion: reduce`에서는 모든 전이를 끈다.

## Do's and Don'ts

### Do:
- **Do** 새 요소의 크기를 rem으로 적어 루트 `clamp(12px, min(1.25vw, 2.2222vh), 24px)`를 따르게 한다.
- **Do** 유형 색을 쓸 때마다 유형 이름이나 번호를 같은 줄에 둔다.
- **Do** 선택과 조작 상태는 남색으로, 포커스는 3px 남색 윤곽선과 2px 간격으로 표시한다.
- **Do** 예시 값이 보이는 자리에는 예시 표시를 함께 둔다.
- **Do** 1280×720에서 스크롤 없이 들어가는지 확인한다.

### Don't:
- **Don't** 이 문서를 데모 화면 밖(팀 화면, 보고서 화면 등)의 기본 규칙으로 쓰지 않는다.
- **Don't** t0~t4를 버튼, 탭, 제목, 경계선 같은 화면 틀에 쓰지 않는다.
- **Don't** 바깥 그림자나 그라데이션으로 패널을 띄우지 않는다.
- **Don't** 0.75rem보다 작은 글자를 쓰지 않는다.
- **Don't** 데모 화면에 표지 화면, 장식 그림, 카드 격자를 더하지 않는다.
