// 최종 발표 PPT를 만드는 스크립트다. 수치는 docs/의 결과 문서와 results/의 표에서 옮겼다.
// 실행: npm install pptxgenjs 후 저장소 루트에서 node docs/final/build_deck.js
// 슬라이드 구성과 코드 작성에 Claude Code(생성형 AI)의 도움을 받았다.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT = path.join(__dirname, "final_presentation.pptx");
const fig = (p) => path.join(ROOT, p);

const THEME = {
  name: "Diamond",
  headFontFace: "Malgun Gothic",
  bodyFontFace: "Malgun Gothic",
  colors: {
    dk1: "1B2A41", lt1: "FFFFFF", dk2: "56657A", lt2: "EEF2F6",
    accent1: "D9622B", accent2: "2F6E8E", accent3: "3E7C59",
    accent4: "8A94A6", accent5: "E9B44C", accent6: "7A4E9E",
    hlink: "2F6E8E", folHlink: "7A4E9E",
  },
};
const HEX = THEME.colors;
// 모델 A 그림(matplotlib 기본색)과 같은 유형 색
const TYPE_COLORS = ["1F77B4", "FF7F0E", "2CA02C", "D62728"];

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.title = "설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI";
pres.author = "2612 윤이산, 2711 이찬율";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;
const M = 0.6;

// 레이아웃: 어두운 표지, 밝은 본문, 어두운 본문
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.9, w: 8.0, h: 2.2, fontSize: 36, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.35, w: 8.0, h: 1.6, fontSize: 16, color: "C9D3E0", valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.4, 0.6, 0.5, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.85, fontSize: 28, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "설문 기반 선수 유형 분석 · 2612 윤이산 · 2711 이찬율", options: { x: M, y: 7.05, w: 7, h: 0.3, fontSize: 10, color: C.text2, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: C.text2, align: "right" },
});
pres.defineSlideMaster({
  title: "CONTENT_DARK",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.85, fontSize: 28, bold: true, color: C.background1, valign: "middle", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: "C9D3E0", align: "right" },
});

// 반복해서 쓰는 도형
let objId = 0;
const nm = (s) => `${s}_${++objId}`;
function text(slide, str, o) {
  slide.addText(str, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top", objectName: nm("text") }, o));
}
function card(slide, x, y, w, h, fill) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 }, line: { type: "none" }, objectName: nm("card") });
}
// 야구 베이스 모양의 마름모. 단계 번호와 표지 장식에 쓴다
function diamond(slide, x, y, s, fill, label, labelColor) {
  slide.addShape(pres.shapes.DIAMOND, { x, y, w: s, h: s, fill: { color: fill }, line: { type: "none" }, objectName: nm("diamond") });
  if (label !== undefined) {
    slide.addText(String(label), { isTextBox: true, x, y, w: s, h: s, align: "center", valign: "middle", fontSize: Math.round(s * 26), bold: true, color: labelColor || C.background1, margin: 0, objectName: nm("diamond_label") });
  }
}
function arrow(slide, x1, y1, x2, y2, color) {
  slide.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1, line: { color: color || HEX.accent4, width: 1.75, endArrowType: "triangle" }, objectName: nm("arrow") });
}
function image(slide, file, x, y, w, pxW, pxH, alt) {
  const h = (w * pxH) / pxW;
  slide.addImage({ path: fig(file), x, y, w, h, altText: alt, objectName: nm("figure") });
  return h;
}
function stat(slide, x, y, w, big, label, color, bigSize) {
  text(slide, big, { x, y, w, h: 0.75, fontSize: bigSize || 36, bold: true, color: color || C.accent1, valign: "bottom" });
  text(slide, label, { x, y: y + 0.8, w, h: 0.75, fontSize: 12, color: C.text2 });
}
function badge(slide, x, y, w, str, fill) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.32, rectRadius: 0.16, fill: { color: fill }, line: { type: "none" }, objectName: nm("badge") });
  slide.addText(str, { isTextBox: true, x, y, w, h: 0.32, fontSize: 11, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, objectName: nm("badge_text") });
}
const axisFont = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt" };

// 1. 표지
pres.addSection({ title: "도입" });
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "도입" });
  s.addText("설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI", { placeholder: "title" });
  s.addText([
    { text: "2026학년도 2학기 인공지능 프로젝트 · 주제 '나'", options: { breakLine: true } },
    { text: "2612 윤이산(팀장) · 2711 이찬율", options: { breakLine: true } },
    { text: "2026. 12. 1" },
  ], { placeholder: "body" });
  // 내야 다이아몬드: 홈·1루·2루·3루
  s.addShape(pres.shapes.DIAMOND, { x: 9.35, y: 1.6, w: 3.4, h: 3.4, fill: { color: HEX.dk1 }, line: { color: "3C5070", width: 2 }, objectName: "infield" });
  diamond(s, 10.85, 1.45, 0.4, HEX.lt1);
  diamond(s, 12.55, 3.1, 0.4, HEX.lt1);
  diamond(s, 9.15, 3.1, 0.4, HEX.lt1);
  diamond(s, 10.85, 4.75, 0.4, HEX.accent1);
  text(s, "설문 → 선수 유형 → 시뮬레이션 → 팀 방향", { x: 9.0, y: 5.55, w: 4.1, h: 0.4, fontSize: 13, color: "C9D3E0", align: "center" });
  s.addNotes("안녕하세요. 2612 윤이산, 2711 이찬율 팀입니다. 저희는 부원 설문으로 선수 유형을 정하고, 프로 선수 기록에서 배운 유형별 특성을 연결해 학교 야구부의 타순, 훈련 우선순위, 작전 성향을 정하는 AI를 만들었습니다.");
}

// 2. 문제 정의
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "도입" });
  s.addText("기록이 거의 없는 우리 야구부의 방향을 근거로 정한다", { placeholder: "title" });
  card(s, M, 1.45, 5.85, 3.05);
  text(s, "문제", { x: M + 0.35, y: 1.7, w: 5, h: 0.4, fontSize: 18, bold: true, color: C.accent1 });
  text(s, [
    { text: "경기 기록지가 많아야 1~2경기라 타율·출루율 같은 지표를 계산할 수 없다", options: { bullet: true, breakLine: true } },
    { text: "타순과 훈련 방향을 감으로 정해 왔다", options: { bullet: true, breakLine: true } },
    { text: "부원들은 서로가 잘 맞히는지, 공을 잘 고르는지, 발이 빠른지 알지만 정리된 적이 없다", options: { bullet: true } },
  ], { x: M + 0.35, y: 2.2, w: 5.2, h: 2.4, fontSize: 15, paraSpaceAfter: 8 });
  card(s, 6.9, 1.45, 5.83, 3.05);
  text(s, "해결 방법", { x: 7.25, y: 1.7, w: 5, h: 0.4, fontSize: 18, bold: true, color: C.accent2 });
  text(s, [
    { text: "부원이 아는 것을 1~5점 설문으로 수치화한다", options: { bullet: true, breakLine: true } },
    { text: "프로 선수 기록에서 선수 유형과 유형별 타석 결과를 배운다", options: { bullet: true, breakLine: true } },
    { text: "둘을 연결해 우리 팀의 타순, 훈련 우선순위, 작전 성향을 정한다", options: { bullet: true } },
  ], { x: 7.25, y: 2.2, w: 5.2, h: 2.4, fontSize: 15, paraSpaceAfter: 8 });
  // 방향 수정 과정
  text(s, "주제 수정 과정", { x: M, y: 5.0, w: 4, h: 0.35, fontSize: 14, bold: true, color: C.text2 });
  const steps = [
    ["11/04 계획서 v1", "NBA·KBO·MLB 승패 예측, 승리 요인 선수, 고연봉 저효율 선수"],
    ["선생님 피드백", "'나'와의 연관성이 약하고 구현이 어렵다"],
    ["11/11 수정안 v2", "분석 대상을 학교 야구부로, 야구 한 종목으로 좁힘"],
  ];
  steps.forEach(([h, b], i) => {
    const x = M + i * 4.1;
    card(s, x, 5.4, 3.7, 1.35, i === 2 ? "FBE9E0" : C.background2);
    text(s, h, { x: x + 0.25, y: 5.52, w: 3.3, h: 0.35, fontSize: 14, bold: true });
    text(s, b, { x: x + 0.25, y: 5.9, w: 3.3, h: 0.8, fontSize: 12, color: C.text2 });
    if (i < 2) arrow(s, x + 3.75, 6.07, x + 4.05, 6.07);
  });
  s.addNotes("처음 계획은 세 리그의 승패를 예측하는 것이었는데, 선생님께서 '나'와의 연관성이 약하다는 피드백을 주셨습니다. 그래서 분석 대상을 우리 학교 야구부로 바꿨습니다. 야구부는 기록지가 한두 경기뿐이라 기록으로는 아무것도 계산할 수 없습니다. 대신 부원들이 서로에 대해 아는 것을 설문으로 수치화하고, 프로 선수 기록에서 배운 관계를 우리 팀에 옮겨 적용합니다.");
}

// 3. 전체 구조
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "도입" });
  s.addText("프로 기록으로 배우고, 설문으로 우리 팀에 옮긴다", { placeholder: "title" });
  const box = (x, y, w, h, head, sub, fill, headColor) => {
    card(s, x, y, w, h, fill);
    text(s, head, { x: x + 0.15, y: y + 0.18, w: w - 0.3, h: 0.4, fontSize: 15, bold: true, align: "center", color: headColor || C.text1 });
    text(s, sub, { x: x + 0.15, y: y + 0.62, w: w - 0.3, h: h - 0.7, fontSize: 11, align: "center", color: C.text2 });
  };
  text(s, "프로 데이터 (학습)", { x: M, y: 1.4, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent2 });
  box(M, 1.8, 2.6, 1.3, "프로 기록", "KBO 2010~2026\nMLB 2015~2025");
  box(3.7, 1.8, 2.6, 1.3, "피처 표", "파크·리그·시즌 보정\n선수-시즌 백분위");
  box(6.8, 1.8, 2.9, 1.3, "선수 유형 모델 (A)", "비지도 분류\n타자 4유형, 투수 5유형", "DCE9F0", C.accent2);
  arrow(s, 3.25, 2.45, 3.65, 2.45);
  arrow(s, 6.35, 2.45, 6.75, 2.45);
  text(s, "우리 야구부 (적용)", { x: M, y: 3.9, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent1 });
  box(M, 4.3, 2.6, 1.3, "부원 설문", "자기평가 + 동료평가\n문항당 1~5점");
  box(3.7, 4.3, 2.6, 1.3, "설문 연결 모델 (B)", "설문 → 유형 확률", "DCE9F0", C.accent2);
  box(6.8, 4.3, 2.9, 1.3, "경기 시뮬레이터", "유형별 타석 결과로\n9이닝 기대 득점");
  box(10.2, 4.3, 2.53, 1.3, "팀 방향", "팀 유형, 타순,\n작전, 훈련", "FBE9E0", C.accent1);
  arrow(s, 3.25, 4.95, 3.65, 4.95);
  arrow(s, 6.35, 4.95, 6.75, 4.95);
  arrow(s, 9.75, 4.95, 10.15, 4.95);
  // 모델 A가 아래 두 단계에 넘기는 것
  arrow(s, 7.3, 3.15, 5.0, 4.25, HEX.accent2);
  text(s, "가상 설문으로 학습", { x: 4.5, y: 3.45, w: 2.2, h: 0.3, fontSize: 11, color: C.accent2 });
  arrow(s, 8.25, 3.15, 8.25, 4.25, HEX.accent2);
  text(s, "유형별 타석 결과 분포", { x: 8.4, y: 3.5, w: 2.6, h: 0.3, fontSize: 11, color: C.accent2 });
  box(10.2, 1.8, 2.53, 1.3, "개인 롤모델", "비슷한 프로 선수와\n발전 방향 (시연)", "FBE9E0", C.accent1);
  arrow(s, 9.75, 2.45, 10.15, 2.45);
  // 담당
  text(s, [
    { text: "윤이산  ", options: { bold: true, color: C.text1 } },
    { text: "데이터 수집·가공, 선수 유형 모델, 설문 연결 모델, 롤모델     ", options: { color: C.text2 } },
    { text: "이찬율  ", options: { bold: true, color: C.text1 } },
    { text: "시뮬레이터, 팀 유형 진단(갈래 1), 시나리오 비교(갈래 2), 종합", options: { color: C.text2 } },
  ], { x: M, y: 6.1, w: W - 2 * M, h: 0.5, fontSize: 12 });
  s.addNotes("전체 구조입니다. 위쪽은 프로 데이터로 배우는 부분입니다. 프로 기록을 보정한 피처 표로 선수 유형 모델이 유형을 나눕니다. 아래쪽은 우리 팀에 적용하는 부분입니다. 부원 설문을 설문 연결 모델이 유형 확률로 바꾸고, 시뮬레이터가 유형별 타석 결과로 경기를 반복해 기대 득점을 계산한 뒤 팀 방향을 냅니다. 개인 단위로는 비슷한 프로 선수를 롤모델로 보여 줍니다.");
}

// 4. 데이터 수집
pres.addSection({ title: "데이터" });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "데이터" });
  s.addText("두 리그의 경기·선수·투구 기록을 직접 모았다", { placeholder: "title" });
  const stats = [
    ["11,388", "KBO 정규시즌 경기\n2010~2026, 이닝별 점수·구장"],
    ["206,583", "KBO 플레이별 타석\n2023~2026 (2026은 7/26까지)"],
    ["190만", "MLB 플레이별 타석\n2015~2025 Retrosheet"],
    ["34,601", "선수-시즌 행\n타자 21,389 + 투수 13,212"],
  ];
  stats.forEach(([b, l], i) => {
    const x = M + i * 3.07;
    card(s, x, 1.45, 2.85, 1.95);
    stat(s, x + 0.25, 1.5, 2.4, b, l, i % 2 ? HEX.accent2 : HEX.accent1, 34);
  });
  // 출처 표
  const hdr = { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: 12 };
  const rows = [
    [{ text: "데이터", options: hdr }, { text: "출처 / 수집 방법", options: hdr }, { text: "쓰임", options: hdr }],
    ["KBO 경기·선수 시즌 기록", "KBO GameCenter API, KBO 기록실 (스크립트로 수집)", "파크팩터, 시즌 합계 피처"],
    ["KBO 플레이별 기록", "Hugging Face slothman3878/kbo_playbyplay", "투구 피처, 시뮬레이터 진루 규칙"],
    ["MLB 플레이별 기록", "Retrosheet plays", "투구 피처, 파크팩터"],
    ["MLB 시즌 기록", "Lahman Database (Batting, Pitching, People)", "시즌 합계 피처, 합계 대조"],
  ];
  s.addTable(rows, { x: M, y: 3.7, w: W - 2 * M, colW: [3.0, 5.6, 3.53], fontSize: 12, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "D5DCE5" }, fill: { color: HEX.lt1 }, rowH: 0.42, margin: [0.04, 0.12, 0.04, 0.12], objectName: "source_table" });
  text(s, "두 층으로 나눴다: 시즌 합계 층(KBO 2010~2026, MLB 2015~2025)과 플레이·투구 층(KBO 2023~2026, MLB 2015~2025). 규정은 타자 200타석, 투수 상대 타자 150명이다.", { x: M, y: 6.0, w: W - 2 * M, h: 0.7, fontSize: 13, color: C.text2 });
  s.addNotes("데이터는 두 리그에서 직접 모았습니다. KBO 경기 기록 11,388경기, KBO 플레이별 기록 20만 타석, MLB 플레이별 기록 190만 타석입니다. 이걸로 선수-시즌 단위 피처 표를 만들었고, 시즌 합계 층과 스윙률 같은 투구 층 두 층으로 나눴습니다.");
}

// 5. 전처리와 검증
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "데이터" });
  s.addText("구장과 시즌의 차이를 지우고, 검증으로 오류 두 개를 찾았다", { placeholder: "title" });
  // 왼쪽: 보정 단계
  const steps = [
    ["파크팩터", "구장별 사건 비율을 3년 묶음으로 세고 경험적 베이즈로 축소"],
    ["선수에게 적용", "팀이 경기한 구장을 경기 수로, 옮긴 팀을 타석 수로 가중"],
    ["리그·시즌 대비", "규정 선수 안 백분위(0~1)로 바꿔 리그 수준 차이를 지움"],
  ];
  steps.forEach(([h, b], i) => {
    const y = 1.5 + i * 0.95;
    diamond(s, M, y, 0.55, HEX.accent2, i + 1);
    text(s, h, { x: M + 0.75, y: y - 0.02, w: 3.3, h: 0.32, fontSize: 15, bold: true });
    text(s, b, { x: M + 0.75, y: y + 0.32, w: 3.4, h: 0.55, fontSize: 12, color: C.text2 });
  });
  // KBO 2024 홈런 파크팩터 (data/processed/features/park_factors.csv, 3년 축소값)
  s.addChart(pres.charts.BAR, [{ name: "HR park factor", labels: ["대구", "문학", "창원", "수원", "한밭", "광주", "고척", "사직", "잠실"], values: [1.56, 1.5, 1.16, 1.01, 0.95, 0.93, 0.82, 0.7, 0.7] }], Object.assign({
    x: M, y: 4.35, w: 4.3, h: 2.55, barDir: "col", chartColors: [HEX.accent2],
    showTitle: true, title: "KBO 2024 홈런 파크팩터 (1 = 평균)", titleFontSize: 12, titleColor: HEX.dk1,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 9, dataLabelColor: HEX.dk2, dataLabelFormatCode: "0.00",
    catAxisLabelColor: HEX.dk2, catAxisLabelFontSize: 10, valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 1.8,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, objectName: "park_chart",
  }, axisFont));
  // 오른쪽: 검증에서 찾은 것
  const checks = [
    ["버그 발견 · 파크팩터 축소", "구장 간 분산을 추정할 때 한두 경기만 열린 특별 경기 구장이 평균을 끌어올려 MLB 홈런 파크팩터가 모두 1이 되었다.", "고친 뒤 다음 시즌 예측 상관 0.47 → 0.59", HEX.accent1],
    ["데이터 오염 · KBO 2026 시즌 표", "2026으로 받은 페이지에 2023~2025 페이지가 섞여 타석 합계가 69,119였다(다른 시즌 약 56,000).", "다시 수집해 56,732, 중복 0", HEX.accent1],
    ["합계 대조", "플레이 기록에서 센 합계를 기록실·Lahman과 비교했다.", "MLB 리그 합계 차이 0.11% 이내", HEX.accent3],
  ];
  checks.forEach(([h, b, r, col], i) => {
    const y = 1.45 + i * 1.82;
    card(s, 5.4, y, 7.33, 1.65);
    text(s, h, { x: 5.7, y: y + 0.15, w: 6.8, h: 0.35, fontSize: 15, bold: true, color: col });
    text(s, b, { x: 5.7, y: y + 0.52, w: 6.8, h: 0.65, fontSize: 12, color: C.text2 });
    text(s, r, { x: 5.7, y: y + 1.18, w: 6.8, h: 0.35, fontSize: 13, bold: true });
  });
  s.addNotes("구장마다 홈런이 나오는 정도가 다르기 때문에 모든 피처에 파크팩터와 리그·시즌 보정을 했습니다. KBO 2024년을 보면 대구는 평균보다 홈런이 1.56배, 잠실은 0.7배 나옵니다. 검증 과정에서 두 가지 문제를 찾았습니다. 하나는 파크팩터 축소 계산의 버그로 MLB 홈런 파크팩터가 모두 1이 되어 있었습니다. 고친 뒤 다음 시즌 예측력이 올랐습니다. 다른 하나는 KBO 2026 시즌 표에 다른 시즌 페이지가 섞여 있던 것으로, 다시 수집했습니다.");
}

// 6. 모델 A 방법
pres.addSection({ title: "선수 유형 모델" });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "선수 유형 모델" });
  s.addText("선수 유형 모델: 유형의 수와 이름을 정하지 않고 나눈다", { placeholder: "title" });
  const flow = [
    ["입력", "선수-시즌 백분위\n타자 26축, 투수 21축"],
    ["기저", "PCA와 오토인코더\n복원 R²로 차원 비교"],
    ["군집", "4개 표현 공간 ×\nk = 2~10 K-평균"],
    ["평가", "네 지표로\n후보마다 측정"],
    ["하위 분할", "나뉜 유형마다\n같은 규칙 (2단계)"],
  ];
  flow.forEach(([h, b], i) => {
    const x = M + i * 2.47;
    card(s, x, 1.5, 2.2, 1.55, i === 3 ? "DCE9F0" : C.background2);
    text(s, h, { x: x + 0.1, y: 1.65, w: 2.0, h: 0.35, fontSize: 15, bold: true, align: "center" });
    text(s, b, { x: x + 0.1, y: 2.05, w: 2.0, h: 0.9, fontSize: 12, align: "center", color: C.text2 });
    if (i < 4) arrow(s, x + 2.22, 2.27, x + 2.45, 2.27);
  });
  const metrics = [
    ["실루엣", "군집이 얼마나 뚜렷한가"],
    ["귀무 대비 차이", "축마다 값을 섞어 관계를 없앤 데이터보다 뚜렷한가"],
    ["부트스트랩 ARI", "표본을 바꿔도 같은 군집이 나오는가"],
    ["시즌 분할 ARI", "홀수·짝수 시즌으로 따로 배워도 같은가"],
  ];
  text(s, "평가 지표", { x: M, y: 3.4, w: 5, h: 0.35, fontSize: 15, bold: true, color: C.accent2 });
  metrics.forEach(([h, b], i) => {
    const y = 3.85 + i * 0.62;
    diamond(s, M, y + 0.04, 0.32, HEX.accent2);
    text(s, h, { x: M + 0.5, y, w: 2.3, h: 0.4, fontSize: 14, bold: true, valign: "middle" });
    text(s, b, { x: M + 2.75, y, w: 3.6, h: 0.4, fontSize: 12, color: C.text2, valign: "middle" });
  });
  card(s, 7.15, 3.4, 5.58, 3.35, "FBE9E0");
  text(s, "유형 수 선택 규칙 (결과를 보기 전에 정함)", { x: 7.45, y: 3.6, w: 5.1, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
  text(s, [
    { text: "두 안정성(ARI)이 모두 0.7 이상", options: { bullet: true, breakLine: true } },
    { text: "귀무 대비 차이가 귀무 표준편차의 2배 초과", options: { bullet: true, breakLine: true } },
    { text: "통과한 후보 중 차이가 가장 큰 것, 0.01 안쪽이면 k가 작은 쪽", options: { bullet: true, breakLine: true } },
    { text: "정답 유형이 없으므로 결과를 보고 k를 고르면 원하는 결론에 끼워 맞추게 된다. 규칙은 한 번도 바꾸지 않았다.", options: { breakLine: false, color: C.text2, fontSize: 12 } },
  ], { x: 7.45, y: 4.1, w: 5.1, h: 2.5, fontSize: 14, paraSpaceAfter: 7 });
  s.addNotes("선수 유형 모델은 비지도 학습입니다. 유형을 몇 개로 나눌지, 이름이 무엇인지 미리 정하지 않았습니다. PCA와 오토인코더로 표현 공간을 만들고 K-평균으로 나눈 뒤 네 가지 지표로 평가합니다. 특히 축마다 값을 섞어 관계를 없앤 귀무 데이터보다 뚜렷한지를 봅니다. 유형 수는 결과를 보기 전에 정한 규칙으로만 골랐습니다.");
}

// 7. 모델 수정 과정
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "선수 유형 모델" });
  s.addText("모델 수정 과정: 근거 없는 4유형을 버리고 피처를 넓혔다", { placeholder: "title" });
  const tl = [
    ["11/18", "시험판", "6개 비율 → 오토인코더 → K-평균 4유형", "실루엣 0.38이 귀무 데이터보다 낮음 → 폐기", HEX.accent4],
    ["11/25", "6피처 기준선", "귀무·안정성 선택 규칙 도입", "k = 2 (장타·볼넷형 / 컨택·단타형)", HEX.accent2],
    ["11/25", "확장 피처 S·F", "S 14축(시즌 합계), F 26축(+투구), 파크 보정, 하위 분할", "두 버전을 같은 규칙으로 비교", HEX.accent2],
    ["11/26", "재실행·확정", "파크팩터 버그 수정, KBO 2026 재수집", "타자 F 4유형, 투수 F 5유형", HEX.accent1],
  ];
  tl.forEach(([d, h, b, r, col], i) => {
    const y = 1.45 + i * 1.33;
    diamond(s, M, y + 0.1, 0.5, col, i + 1);
    text(s, d, { x: M + 0.7, y: y + 0.0, w: 0.9, h: 0.35, fontSize: 12, color: C.text2 });
    text(s, h, { x: M + 1.5, y: y + 0.0, w: 4.2, h: 0.35, fontSize: 15, bold: true });
    text(s, b, { x: M + 0.7, y: y + 0.4, w: 5.3, h: 0.35, fontSize: 12, color: C.text2 });
    text(s, r, { x: M + 0.7, y: y + 0.75, w: 5.3, h: 0.35, fontSize: 13, bold: true, color: col === HEX.accent4 ? C.text2 : C.text1 });
  });
  // 최종 버전 선택: 다음 시즌 유지 카파 (results/model_a/comparison.csv)
  s.addChart(pres.charts.BAR, [
    { name: "타자", labels: ["B6 (6축)", "S (시즌 합계)", "F (+플레이·투구)"], values: [0.335, 0.532, 0.566] },
    { name: "투수", labels: ["B6 (6축)", "S (시즌 합계)", "F (+플레이·투구)"], values: [0.352, 0.394, 0.472] },
  ], Object.assign({
    x: 6.9, y: 1.4, w: 5.83, h: 3.9, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent2, HEX.accent1],
    showTitle: true, title: "다음 시즌에도 같은 유형일 카파 (우연 보정)", titleFontSize: 13, titleColor: HEX.dk1,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelColor: HEX.dk1, dataLabelFormatCode: "0.000",
    catAxisLabelColor: HEX.dk2, catAxisLabelFontSize: 11, valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 0.7,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: HEX.dk1, objectName: "kappa_chart",
  }, axisFont));
  text(s, "최종 버전 선택 규칙(실행 전에 정함): 첫 분할이 규칙을 통과한 버전 중 카파가 큰 쪽, 차이 0.02 안쪽이면 S. 타자·투수 모두 F가 선택되었다. 피처를 늘릴수록 유형이 시즌을 넘어 유지된다.", { x: 6.9, y: 5.5, w: 5.83, h: 1.2, fontSize: 12, color: C.text2 });
  s.addNotes("모델은 네 단계를 거쳤습니다. 처음 만든 4유형 시험판은 실루엣이 귀무 데이터보다 낮아 근거가 없다고 보고 버렸습니다. 그 뒤 선택 규칙을 도입한 6피처 기준선에서는 두 유형만 나왔고, 피처를 시즌 합계 14축과 투구 피처를 더한 26축으로 넓혀 두 버전을 비교했습니다. 오른쪽은 다음 시즌에도 같은 유형으로 분류될 정도를 우연을 보정해 잰 카파입니다. 피처를 늘린 F 버전이 타자와 투수 모두 가장 높아 최종으로 선택되었습니다.");
}

// 8. 모델 A 결과
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "선수 유형 모델" });
  s.addText("결과: 타자 4유형과 투수 5유형", { placeholder: "title" });
  image(s, "results/model_a/figures/type_map_hitter_F.png", M, 1.35, 4.9, 878, 717, "Hitter types on the first two principal components");
  const types = [
    ["적극 스윙형", "스윙·초구 스윙 많고 볼넷·투구 수 적음", "고명준, 손호영, 에레디아"],
    ["단타·주루형", "단타·번트·도루 많고 삼진·홈런 적음", "최지훈, 황성빈, 박해민"],
    ["장타·삼진형", "홈런·볼넷·삼진·헛스윙 모두 많음", "김재환, 페라자 / Aaron Judge"],
    ["선구형", "볼넷·투구 수 많고 스윙·헛스윙 적음", "권희동, 박성한, 안현민"],
  ];
  types.forEach(([h, b, ex], i) => {
    const y = 1.4 + i * 1.02;
    card(s, 5.85, y, 6.88, 0.9);
    diamond(s, 6.05, y + 0.27, 0.36, TYPE_COLORS[i], i, C.background1);
    text(s, h, { x: 6.6, y: y + 0.1, w: 2.0, h: 0.35, fontSize: 15, bold: true });
    text(s, b, { x: 8.55, y: y + 0.1, w: 4.05, h: 0.35, fontSize: 12, color: C.text2 });
    text(s, "예: " + ex, { x: 6.6, y: y + 0.5, w: 6.0, h: 0.32, fontSize: 12 });
  });
  card(s, 5.85, 5.55, 6.88, 1.3, "DCE9F0");
  text(s, "투수 5유형", { x: 6.1, y: 5.68, w: 3, h: 0.32, fontSize: 14, bold: true, color: C.accent2 });
  text(s, "선발: 볼넷 많은 형 · 맞혀 잡는 형(임찬규) · 삼진형 에이스(폰세, 앤더슨)\n불펜: 구위형(김서현) · 맞혀 잡는 형(김재윤)", { x: 6.1, y: 6.02, w: 6.5, h: 0.75, fontSize: 12 });
  text(s, "먼저 볼넷·투구 수가 적은 쪽과 많은 쪽으로 나뉘고, 각각이 스윙 성향으로 다시 나뉘었다. 이름은 분류가 끝난 뒤 유형별 백분위 프로필을 보고 붙였다.", { x: M, y: 5.5, w: 4.9, h: 1.3, fontSize: 12, color: C.text2 });
  s.addNotes("최종 결과입니다. 타자는 먼저 공을 많이 보는 쪽과 적게 보는 쪽으로 나뉘고, 각각 다시 나뉘어 적극 스윙형, 단타·주루형, 장타·삼진형, 선구형 네 유형이 되었습니다. 이름은 분류가 끝난 뒤 프로필을 보고 붙였습니다. 투수는 선발 셋, 불펜 둘의 다섯 유형입니다.");
}

// 9. 모델 B 방법
pres.addSection({ title: "설문 연결 모델" });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "설문 연결 모델" });
  s.addText("설문 연결 모델: 프로 선수에게 가상 설문을 만들어 학습한다", { placeholder: "title" });
  text(s, "프로 선수는 설문에 답한 적이 없다. 그래서 선수의 실제 백분위에서 평가자가 답했을 법한 점수를 만든다.", { x: M, y: 1.35, w: W - 2 * M, h: 0.4, fontSize: 14, color: C.text2 });
  const flow = [
    ["백분위", "컨택 0.83\n(삼진율 역순)"],
    ["인식 오차", "정규 점수 + N(0, σ²)\n+ 자기평가 과대 경향"],
    ["1~5점", "5등분해 점수로"],
    ["평균", "자기 1명 +\n동료 n−1명"],
  ];
  flow.forEach(([h, b], i) => {
    const x = M + i * 3.07;
    card(s, x, 1.95, 2.75, 1.35);
    text(s, h, { x: x + 0.1, y: 2.07, w: 2.55, h: 0.35, fontSize: 15, bold: true, align: "center" });
    text(s, b, { x: x + 0.1, y: 2.47, w: 2.55, h: 0.75, fontSize: 12, align: "center", color: C.text2 });
    if (i < 3) arrow(s, x + 2.78, 2.62, x + 3.04, 2.62);
  });
  // 잡음 수준
  const hdr = { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: 12 };
  s.addTable([
    [{ text: "잡음 수준", options: hdr }, { text: "σ", options: hdr }, { text: "자기 과대", options: hdr }, { text: "1점 이상 어긋남", options: hdr }],
    ["low", "0.3", "+0.2", "30~36%"],
    ["mid", "0.6", "+0.3", "49~52%"],
    ["high", "1.0", "+0.5", "59~61%"],
    ["lenient (평가만)", "0.6", "+0.8 (동료 +0.4)", "54~64%"],
  ], { x: M, y: 3.65, w: 5.9, colW: [1.7, 0.7, 1.75, 1.75], fontSize: 12, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "D5DCE5" }, rowH: 0.4, margin: [0.04, 0.1, 0.04, 0.1], objectName: "noise_table" });
  text(s, "학습은 none~high × 평가자 1·3·5명을 섞었다. lenient는 모두가 후하게 답하는 경우로, 학습에 없던 조건에서 버티는지 보려고 평가에만 썼다.", { x: M, y: 5.8, w: 5.9, h: 0.9, fontSize: 12, color: C.text2 });
  card(s, 6.9, 3.65, 5.83, 3.1);
  text(s, "비교한 모델 (모두 온도 보정)", { x: 7.2, y: 3.82, w: 5.3, h: 0.35, fontSize: 15, bold: true, color: C.accent2 });
  text(s, [
    { text: "유형 중심까지의 거리 (기준선)", options: { bullet: true, breakLine: true } },
    { text: "다항 로지스틱 회귀", options: { bullet: true, breakLine: true } },
    { text: "MLP, 깨끗한 설문으로만 학습", options: { bullet: true, breakLine: true } },
    { text: "MLP, 잡음 주입 설문 → 정수 유형", options: { bullet: true, breakLine: true } },
    { text: "MLP, 잡음 주입 설문 → 모델 A 확률", options: { bullet: true, breakLine: true } },
    { text: "학습 MLB 2015~2022, 평가 KBO·MLB 2023 이후. 시드 10개.", options: { color: C.text2, fontSize: 12 } },
  ], { x: 7.2, y: 4.25, w: 5.3, h: 2.4, fontSize: 14, paraSpaceAfter: 5 });
  s.addNotes("설문 연결 모델은 설문 점수를 유형 확률로 바꿉니다. 문제는 프로 선수가 설문에 답한 적이 없다는 것입니다. 그래서 선수의 실제 백분위에 평가자의 인식 오차와 자기평가를 후하게 하는 경향을 더해 가상 설문을 만들었습니다. 잡음 수준과 평가자 수를 바꿔 가며 다섯 모델을 비교했고, 모든 모델의 확률을 온도 보정으로 맞췄습니다.");
}

// 10. 모델 B 결과
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "설문 연결 모델" });
  s.addText("평가자 3명이면 타자 75%, 투수 74%를 맞힌다", { placeholder: "title" });
  image(s, "results/model_b/figures/item_sets.png", M, 1.35, 7.6, 2078, 1052, "Accuracy by survey item set, noise level and number of raters");
  text(s, "점선은 잡음 없는 백분위로 맞힐 수 있는 상한이다. 문항 묶음 H5(기본 5문항), H7(+초구 공략, 공을 오래 봄), P3(기본 3문항), P4(+3볼 카운트).", { x: M, y: 5.3, w: 7.6, h: 0.65, fontSize: 11, color: C.text2 });
  const st = [
    ["0.750", "타자 정확도 (H7, 평가자 3명, mid)\n다수 유형만 고르면 0.286", HEX.accent1],
    ["0.744", "투수 정확도 (P4, 평가자 3명, mid)\n다수 유형만 고르면 0.243", HEX.accent1],
    ["+0.073", "평가자 1명 → 3명 (타자 H5)\n3명 → 5명은 +0.019", HEX.accent2],
  ];
  st.forEach(([b, l, c], i) => {
    const y = 1.4 + i * 1.5;
    stat(s, 8.6, y, 4.1, b, l, c, 32);
  });
  card(s, M, 6.0, W - 2 * M, 0.85, C.background2);
  text(s, "모델 사이 정확도 차이는 0.016 이하라 선택 규칙(로그 손실 0.01 안쪽이면 단순한 모델)에 따라 로지스틱 회귀를 골랐다. 문항을 더하자 장타·삼진형과 선구형의 혼동이 0.19 → 0.16으로 줄었다. ECE 0.023~0.032.", { x: M + 0.25, y: 6.08, w: W - 2 * M - 0.5, h: 0.72, fontSize: 12, valign: "middle" });
  s.addNotes("결과입니다. 평가자를 자기 포함 세 명으로 하고 중간 정도의 잡음을 두면 타자는 75%, 투수는 74%의 정확도로 유형을 맞힙니다. 아무것도 모르고 가장 많은 유형을 고르면 30% 정도입니다. 평가자를 한 명에서 세 명으로 늘리면 정확도가 7%p 오르고, 세 명에서 다섯 명은 2%p 오릅니다. 복잡한 MLP와 단순한 로지스틱 회귀의 차이가 거의 없어 미리 정한 규칙대로 단순한 모델을 골랐습니다.");
}

// 11. 시뮬레이터
pres.addSection({ title: "시뮬레이터와 팀 방향" });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시뮬레이터와 팀 방향" });
  s.addText("시뮬레이터: 검증해 보니 유형만으로는 팀 득점을 구별하지 못했다", { placeholder: "title" });
  image(s, "results/simulator/figures/validation.png", M, 1.35, W - 2 * M, 1802, 423, "Simulator validation on KBO league and team-season runs");
  text(s, "KBO 플레이 기록 206,583타석에서 (타석 결과, 주자, 아웃)마다 다음 상태와 득점의 빈도를 세어 진루 규칙으로 쓰고, 9이닝 경기를 2만 번 반복한다.", { x: M, y: 4.4, w: W - 2 * M, h: 0.45, fontSize: 13, color: C.text2 });
  const st = [
    ["1.3%", "KBO 리그 9이닝 득점 재현 오차\n(2023~2026 시즌별)", HEX.accent3],
    ["−0.10", "유형 확률만으로 만든 타선과\n실제 팀 득점의 상관", HEX.accent4],
    ["0.47", "설문 문항 보정을 더한 뒤\n(선수의 실제 비율을 쓰면 0.84)", HEX.accent1],
  ];
  st.forEach(([b, l, c], i) => {
    const x = M + i * 4.1;
    card(s, x, 5.0, 3.85, 1.85);
    stat(s, x + 0.3, 5.0, 3.4, b, l, c, 32);
  });
  s.addNotes("시뮬레이터는 이찬율이 맡았습니다. KBO 플레이 기록에서 주자와 아웃 상황마다 다음 상태로 넘어가는 빈도를 세어 진루 규칙으로 쓰고, 경기를 2만 번 반복합니다. 리그 득점은 1.3% 안쪽으로 재현했습니다. 그런데 유형 확률만으로 만든 타선은 실제 팀 득점과 상관이 거의 없었습니다. 유형은 스타일을 담지만 같은 스타일 안의 실력 차이는 담지 못하기 때문입니다. 그래서 설문 문항 점수로 남는 차이를 보정하는 단계를 더했고 상관이 0.47로 올랐습니다.");
}

// 12. 예시 야구부 적용
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시뮬레이터와 팀 방향" });
  s.addText("예시 야구부에서 설문이 흔들려도 유지되는 결론만 방향으로 낸다", { placeholder: "title" });
  badge(s, M, 1.4, 4.2, "실제 설문 전 · 가상 야구부 (타자 12, 투수 5)", HEX.accent1);
  const rows = [
    ["팀 유형", "선구·장타형 타선 + 삼진형 선발 쪽 (프로 득점 1.04배 유형)", "90%"],
    ["선발 9명", "가치 상위 9명, 9이닝 기대 득점 8.78점", "93%"],
    ["작전 성향", "번트·도루를 늘리는 작전 야구가 기본보다 0.52점 낮음", "100%"],
    ["훈련 우선순위", "선구안과 컨택 (1점 올릴 때 +0.098점)", "98%"],
    ["투수 운용", "1선발 P01 (선발 삼진형 에이스)", "97%"],
  ];
  rows.forEach(([h, b, r], i) => {
    const y = 1.95 + i * 0.83;
    card(s, M, y, 7.2, 0.72);
    text(s, h, { x: M + 0.25, y: y + 0.08, w: 1.7, h: 0.56, fontSize: 14, bold: true, valign: "middle" });
    text(s, b, { x: M + 1.95, y: y + 0.08, w: 4.3, h: 0.56, fontSize: 12, color: C.text2, valign: "middle" });
    text(s, r, { x: M + 6.2, y: y + 0.08, w: 0.85, h: 0.56, fontSize: 16, bold: true, color: C.accent3, align: "right", valign: "middle" });
  });
  text(s, "타순의 세부 순서(유지 24~48%)는 후보 사이 차이가 0.1점 안쪽이라 참고로만 둔다.", { x: M, y: 6.15, w: 7.2, h: 0.6, fontSize: 12, color: C.text2 });
  // 유지율 차트 (results/scenarios/team_direction.md)
  const labels = ["작전 야구 열세", "훈련 상위 2능력", "1선발", "선발 9명", "팀 유형", "투수 훈련 문항", "1~4번 구성", "자리별 순서"];
  const vals = [100, 98, 97, 93, 90, 77, 48, 24];
  s.addChart(pres.charts.BAR, [
    { name: "방향 (80% 이상)", labels, values: vals.map((v) => (v >= 80 ? v : 0)) },
    { name: "참고", labels, values: vals.map((v) => (v < 80 ? v : 0)) },
  ], Object.assign({
    x: 8.1, y: 1.35, w: 4.63, h: 5.5, barDir: "bar", barGrouping: "stacked", chartColors: [HEX.accent3, HEX.accent4],
    showTitle: true, title: "±1점 잡음 설문 200개 중 같은 결론 (%)", titleFontSize: 12, titleColor: HEX.dk1,
    showValue: false, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 11, catAxisOrientation: "maxMin",
    valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20, valAxisLabelColor: HEX.dk2, valAxisLabelFontSize: 10,
    valGridLine: { color: "D5DCE5", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: HEX.dk1, objectName: "retention_chart",
  }, axisFont));
  s.addNotes("실제 설문을 아직 받지 못해 가상 야구부로 전체 흐름을 돌렸습니다. 응답 하나하나를 1점씩 흔든 설문 200개로 다시 계산해서, 80% 이상 같은 결론이 나오는 것만 방향으로 제시합니다. 이 예시에서는 팀 유형, 선발 9명, 작전 야구를 늘리지 않는 것, 선구안과 컨택 훈련, 1선발이 방향으로 남았습니다. 타순의 세부 순서는 후보 사이 차이가 작아 참고로만 둡니다.");
}

// 13. 롤모델
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시뮬레이터와 팀 방향" });
  s.addText("개인 단위: 비슷한 프로 선수를 롤모델로 보여 준다", { placeholder: "title" });
  text(s, "부원과 같은 유형이면서 리그·시즌 가치 상위 20%인 프로 선수-시즌 중, 유형 겹침과 문항 강점·약점 모양이 가장 비슷한 선수를 고른다. 발전 방향은 연속 시즌 쌍으로 배운 '그 유형에서 문항 1점의 가치'로 정한다(교차 검증 R² 타자 0.78~0.83).", { x: M, y: 1.35, w: W - 2 * M, h: 0.8, fontSize: 13, color: C.text2 });
  const cards = [
    ["단타·주루형", "박민우(NC 2023)\n김혜성(키움 2024)\nJose Altuve", "안타 생산, 컨택", 1],
    ["선구형", "안현민(KT 2025)\n박성한(SSG 2026)\n권희동(NC 2024)", "선구안, 컨택", 3],
    ["장타·삼진형", "김재환(두산 2024)\nKyle Schwarber", "선구안", 2],
    ["적극 스윙형", "에레디아(SSG 2025)\n손호영(롯데 2024)\n박준순(두산 2026)", "장타력, 안타 생산", 0],
  ];
  cards.forEach(([h, rm, dev, t], i) => {
    const x = M + i * 3.07;
    card(s, x, 2.35, 2.85, 3.35);
    diamond(s, x + 0.25, 2.55, 0.36, TYPE_COLORS[t], t, C.background1);
    text(s, h, { x: x + 0.75, y: 2.55, w: 2.0, h: 0.36, fontSize: 15, bold: true, valign: "middle" });
    text(s, "롤모델", { x: x + 0.25, y: 3.15, w: 2.4, h: 0.3, fontSize: 11, color: C.text2 });
    text(s, rm, { x: x + 0.25, y: 3.45, w: 2.45, h: 1.15, fontSize: 13 });
    text(s, "키울 능력", { x: x + 0.25, y: 4.7, w: 2.4, h: 0.3, fontSize: 11, color: C.text2 });
    text(s, dev, { x: x + 0.25, y: 5.0, w: 2.45, h: 0.5, fontSize: 14, bold: true, color: C.accent1 });
  });
  text(s, "시연 흐름", { x: M, y: 6.0, w: 1.6, h: 0.4, fontSize: 14, bold: true, color: C.accent2, valign: "middle" });
  const demo = ["부원 선택", "유형 확률", "롤모델 카드", "발전 방향"];
  demo.forEach((d, i) => {
    const x = 2.3 + i * 2.6;
    card(s, x, 6.0, 2.1, 0.45, "DCE9F0");
    text(s, d, { x, y: 6.0, w: 2.1, h: 0.45, fontSize: 13, align: "center", valign: "middle" });
    if (i < 3) arrow(s, x + 2.13, 6.22, x + 2.55, 6.22);
  });
  s.addNotes("발표 시연은 개인 단위 결과로 합니다. 부원마다 같은 유형이면서 리그 상위 20%인 프로 선수 중 스타일이 가장 비슷한 선수를 롤모델로 고르고, 그 유형에서 1점 올렸을 때 가치가 큰 능력을 발전 방향으로 보여 줍니다. 예를 들어 예시 설문의 단타·주루형 부원에게는 박민우, 김혜성이 롤모델로 나오고 안타 생산과 컨택을 키우라는 방향이 나옵니다.");
}

// 14. 한계와 남은 일
pres.addSection({ title: "정리" });
{
  const s = pres.addSlide({ masterName: "CONTENT_DARK", sectionTitle: "정리" });
  s.addText("한계와 남은 일", { placeholder: "title" });
  const cols = [
    ["한계", HEX.accent5, [
      "실제 부원 설문을 아직 받지 못해 결론은 가상 야구부의 예시다",
      "설문 3점 = 프로 리그 중간이라는 대응을 전제로 한다",
      "학교 수준(볼넷 ×1.5, 홈런 ×0.35 등)은 가정값이고, 프로 수준으로 돌리면 훈련 우선순위가 장타력으로 바뀐다",
      "유형 + 문항 보정의 팀 득점 상관(0.47)은 실제 비율(0.84)보다 낮다",
    ]],
    ["남은 일", HEX.accent1, [
      "설문 실시: 추가 문항(H7·P4) 포함, 평가자 자기 포함 3명 이상",
      "자기평가와 동료평가의 차이로 실제 과대 경향을 추정해 가상 설문 가정과 비교",
      "기록지 1~2경기로 학교 수준 가정을 맞춤",
      "시연 화면 완성",
    ]],
  ];
  cols.forEach(([h, col, items], i) => {
    const x = M + i * 6.17;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.5, w: 5.9, h: 4.6, rectRadius: 0.08, fill: { color: "26395A" }, line: { type: "none" }, objectName: nm("dark_card") });
    diamond(s, x + 0.3, 1.75, 0.42, col);
    text(s, h, { x: x + 0.9, y: 1.75, w: 4.5, h: 0.42, fontSize: 18, bold: true, color: C.background1, valign: "middle" });
    text(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.35, y: 2.45, w: 5.25, h: 3.9, fontSize: 15, color: "E3E9F1", paraSpaceAfter: 12 });
  });
  text(s, "모든 결론은 '설문 점수와 프로 백분위의 대응이 맞다면'이라는 조건과 순위 유지율을 함께 적는다.", { x: M, y: 6.65, w: W - 2 * M - 1, h: 0.35, fontSize: 12, color: "C9D3E0" });
  s.addNotes("한계입니다. 가장 큰 것은 아직 실제 부원 설문을 받지 못했다는 점입니다. 또 설문 점수를 프로 리그 백분위에 대응시킨다는 전제와 학교 수준 가정이 들어 있습니다. 실제 설문을 받으면 같은 명령에 파일만 바꿔 넣어 바로 결과를 낼 수 있도록 만들어 두었습니다.");
}

// 15. 역할 분담과 출처
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "정리" });
  s.addText("역할 분담, 출처, 윤리 점검", { placeholder: "title" });
  const roles = [
    ["윤이산 (팀장)", "KBO·MLB 데이터 수집과 피처 표·파크팩터, 피처 검증, 선수 유형 모델, 설문 연결 모델, 롤모델·발전 방향 (노트북 01~03)"],
    ["이찬율", "시뮬레이터와 진루 규칙, 팀 유형 진단(갈래 1), 선수·타순·작전 시나리오와 잡음 실험(갈래 2), 종합 방향 (노트북 04~07)"],
  ];
  roles.forEach(([h, b], i) => {
    const y = 1.45 + i * 1.3;
    card(s, M, y, 6.0, 1.15);
    text(s, h, { x: M + 0.25, y: y + 0.12, w: 5.5, h: 0.35, fontSize: 15, bold: true });
    text(s, b, { x: M + 0.25, y: y + 0.5, w: 5.55, h: 0.6, fontSize: 12, color: C.text2 });
  });
  card(s, M, 4.15, 6.0, 2.7, "DCE9F0");
  text(s, "윤리 점검", { x: M + 0.25, y: 4.3, w: 5.5, h: 0.35, fontSize: 15, bold: true, color: C.accent2 });
  text(s, [
    { text: "설문 응답은 이름 대신 익명 코드로 받고, 원본과 이름 대응표는 저장소에 올리지 않는다", options: { bullet: true, breakLine: true } },
    { text: "예시 설문은 실제 부원이 아닌 가상 부원(H01, P01 등 코드)으로 만들었다", options: { bullet: true, breakLine: true } },
    { text: "혐오·비하·차별 요소 없음", options: { bullet: true } },
  ], { x: M + 0.25, y: 4.75, w: 5.5, h: 2.0, fontSize: 13, paraSpaceAfter: 6 });
  card(s, 6.9, 1.45, 5.83, 5.4);
  text(s, "데이터 출처", { x: 7.15, y: 1.6, w: 5.3, h: 0.35, fontSize: 15, bold: true, color: C.accent1 });
  text(s, [
    { text: "KBO GameCenter·기록실 (koreabaseball.com)", options: { bullet: true, breakLine: true } },
    { text: "Hugging Face slothman3878/kbo_playbyplay", options: { bullet: true, breakLine: true } },
    { text: "Lahman Baseball Database (SABR)", options: { bullet: true, breakLine: true } },
    { text: "Retrosheet: The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at www.retrosheet.org.", options: { bullet: true } },
  ], { x: 7.15, y: 2.0, w: 5.35, h: 2.55, fontSize: 11, paraSpaceAfter: 4 });
  text(s, "생성형 AI 활용", { x: 7.15, y: 4.65, w: 5.3, h: 0.35, fontSize: 15, bold: true, color: C.accent1 });
  text(s, [
    { text: "Claude(Claude Code): 수집·가공·모델 코드 작성과 오류 수정 보조, 결과 문서와 발표 자료 초안", options: { bullet: true, breakLine: true } },
    { text: "활용한 부분은 코드 주석과 보고서에 표시했다", options: { bullet: true } },
  ], { x: 7.15, y: 5.05, w: 5.35, h: 1.65, fontSize: 12, paraSpaceAfter: 4 });
  s.addNotes("역할 분담과 출처입니다. 윤이산은 데이터 수집과 선수 유형 모델, 설문 연결 모델을, 이찬율은 시뮬레이터와 갈래 1, 2를 맡았습니다. 데이터 출처와 생성형 AI 활용 범위는 코드 주석과 보고서에 적었습니다. 감사합니다.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.APPLY_THEME);
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})();
