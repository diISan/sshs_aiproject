// 최종 보고서 겸 발표 자료(docs/final/final_presentation.pptx)를 만든다.
// 흰 바탕, 검은 글씨, 나눔고딕의 간단한 양식이며 수치는 저장소의 결과 표에서 옮겼다.
// 실행: 저장소 루트에서 NODE_PATH=<pptxgenjs가 설치된 node_modules> node docs/final/build_deck.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const OUT = path.join(__dirname, "final_presentation.pptx");
const FONT = "나눔고딕";
const BLACK = "000000", GRAY = "595959", LIGHT = "F2F2F2", LINE = "BFBFBF";

// 결과 표를 읽는 작은 CSV 파서(따옴표 안의 쉼표는 이 표들에 없다).
function readCsv(rel) {
  const p = path.join(ROOT, rel);
  if (!fs.existsSync(p)) return null;
  const [head, ...rows] = fs.readFileSync(p, "utf8").replace(/^﻿/, "").trim().split("\n").map((l) => l.split(","));
  return rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.title = "설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI";
pres.author = "2612 윤이산, 2711 이찬율";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

// 표지와 본문 두 가지 레이아웃이며, 본문 제목은 모든 장에서 같은 자리에 둔다.
pres.defineSlideMaster({
  title: "COVER", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.7, w: 8.8, h: 1.3, fontFace: FONT, fontSize: 26, bold: true, color: BLACK, valign: "top", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 4.3, w: 8.8, h: 0.8, fontFace: FONT, fontSize: 12, color: GRAY, valign: "top", align: "left" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.55, fontFace: FONT, fontSize: 20, bold: true, color: BLACK, valign: "middle", align: "left" }, text: "" } },
  ],
  slideNumber: { x: 9.2, y: 5.25, w: 0.4, h: 0.25, fontFace: FONT, fontSize: 9, color: GRAY },
});

// 글머리표 목록, 표, 상자 같은 반복 요소를 같은 모양으로 그리는 도구다.
function bullets(slide, items, opt) {
  const runs = items.map((t, i) => {
    const sub = typeof t === "object" && t.sub;
    const text = typeof t === "object" ? t.text : t;
    return { text, options: { bullet: sub ? { indent: 14 } : true, indentLevel: sub ? 1 : 0, fontSize: sub ? 12 : 13,
      color: sub ? GRAY : BLACK, breakLine: i < items.length - 1, paraSpaceAfter: 5 } };
  });
  slide.addText(runs, { x: 0.5, y: 1.0, w: 9.0, h: 4.1, valign: "top", fontFace: FONT, isTextBox: true, ...opt });
}
function table(slide, rows, opt) {
  const body = rows.map((r, i) => r.map((c) => ({ text: String(c), options: {
    bold: i === 0, fill: { color: i === 0 ? LIGHT : "FFFFFF" }, color: BLACK, fontFace: FONT, fontSize: opt.fontSize || 11,
    border: { type: "solid", pt: 0.75, color: LINE }, valign: "middle", margin: 0.05 } })));
  slide.addTable(body, { x: opt.x ?? 0.5, y: opt.y ?? 1.0, w: opt.w ?? 9.0, colW: opt.colW, rowH: opt.rowH ?? 0.3 });
}
function box(slide, x, y, w, h, text, sub) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: "FFFFFF" }, line: { color: BLACK, width: 1 } });
  const runs = [{ text, options: { bold: true, fontSize: 12, color: BLACK, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: 10, color: GRAY } });
  slide.addText(runs, { x, y, w, h, align: "center", valign: "middle", fontFace: FONT, isTextBox: true, margin: 0.05 });
}
function arrow(slide, x1, y1, x2, y2) {
  slide.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipV: y2 < y1, line: { color: BLACK, width: 1, endArrowType: "triangle" } });
}
function content(title, section) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}
// 그래프는 회색조로 두고 강조할 막대만 검게 칠하며, 글꼴과 크기는 모든 그래프에서 같게 둔다.
function chartOpts(title, extra) {
  return { showTitle: true, title, titleFontFace: FONT, titleFontSize: 11, titleColor: BLACK,
    catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
    catAxisLabelColor: BLACK, valAxisLabelColor: GRAY, dataLabelFontFace: FONT, dataLabelFontSize: 9, dataLabelColor: BLACK,
    valGridLine: { color: "E0E0E0", size: 0.5 }, catGridLine: { style: "none" }, showValue: true, dataLabelPosition: "outEnd",
    legendFontFace: FONT, legendFontSize: 9, ...extra };
}

// 1. 표지
pres.addSection({ title: "도입" });
let s = pres.addSlide({ masterName: "COVER", sectionTitle: "도입" });
s.addText("설문 기반 선수 유형 분석으로\n학교 야구부의 팀 방향을 정하는 AI", { placeholder: "title" });
s.addText("2026학년도 2학기 인공지능 프로젝트 (주제 '나')\n2612 윤이산 (팀장), 2711 이찬율", { placeholder: "body" });
s.addNotes("설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI를 발표하겠습니다.");

// 2. 문제
s = content("문제: 기록이 없는 우리 학교 야구부", "도입");
bullets(s, [
  "우리 학교 야구부는 경기 기록지가 한두 경기뿐이라, 타순과 훈련 방향을 감으로 정해 왔다",
  "기록은 없어도 부원들은 서로가 잘 맞히는지, 공을 잘 고르는지, 발이 빠른지는 안다",
  "그래서 부원 설문(1~5점)을 데이터로 삼고, 기록이 많은 프로 선수에게서 선수 유형과 유형별 특성을 배워 둘을 연결한다",
  "목표",
  { text: "부원 한 명마다: 비슷한 유형의 잘하는 프로 선수(롤모델)와 키울 능력", sub: true },
  { text: "팀 전체: 9이닝 기대 득점으로 비교한 타순, 작전, 훈련 우선순위", sub: true },
], { w: 5.6 });
box(s, 6.5, 1.2, 3.0, 0.8, "부원 설문", "자기평가 + 동료평가, 1~5점");
box(s, 6.5, 2.5, 3.0, 0.8, "프로 선수 기록", "KBO, MLB 선수-시즌 34,601개");
box(s, 6.5, 3.8, 3.0, 0.8, "선수 유형으로 연결", "롤모델, 발전 방향, 팀 방향");
arrow(s, 8.0, 2.0, 8.0, 2.5); arrow(s, 8.0, 3.3, 8.0, 3.8);
s.addNotes("야구부는 기록이 거의 없어 타순과 훈련을 감으로 정해 왔습니다. 대신 부원들이 서로를 아는 정보를 설문으로 받고, 프로 선수 기록에서 배운 유형에 연결합니다.");

// 3. 전체 구조
s = content("전체 구조", "도입");
box(s, 0.5, 1.2, 1.9, 0.9, "프로 기록 수집", "KBO, MLB 2010~2026");
box(s, 2.8, 1.2, 1.9, 0.9, "피처 표", "구장, 리그 보정 후 백분위");
box(s, 5.1, 1.2, 1.9, 0.9, "선수 유형 모델", "비지도 분류, 타자 4, 투수 5");
box(s, 7.4, 1.2, 2.1, 0.9, "유형별 특성", "타석 결과 분포, 성적 상위 선수");
arrow(s, 2.4, 1.65, 2.8, 1.65); arrow(s, 4.7, 1.65, 5.1, 1.65); arrow(s, 7.0, 1.65, 7.4, 1.65);
box(s, 2.8, 3.0, 1.9, 0.9, "부원 설문", "1~5점, 평가자 3명");
box(s, 5.1, 3.0, 1.9, 0.9, "설문 연결 모델", "설문 → 유형 확률");
arrow(s, 4.7, 3.45, 5.1, 3.45); arrow(s, 6.05, 2.1, 6.05, 3.0);
box(s, 7.4, 2.6, 2.1, 0.8, "롤모델과 발전 방향", "개인 단위, 시연");
box(s, 7.4, 3.65, 2.1, 0.8, "경기 시뮬레이터", "팀 단위, 기대 득점");
arrow(s, 7.0, 3.3, 7.4, 3.0); arrow(s, 7.0, 3.6, 7.4, 4.05);
s.addText("윗줄은 프로 데이터로 배우는 부분, 아랫줄은 우리 야구부에 적용하는 부분이다.", { x: 0.5, y: 4.75, w: 9.0, h: 0.35, fontFace: FONT, fontSize: 11, color: GRAY, isTextBox: true });
s.addNotes("윗줄에서 프로 기록으로 선수 유형을 배우고, 아랫줄에서 설문을 그 유형에 연결합니다. 결과는 개인 단위 롤모델과 팀 단위 시뮬레이터 두 갈래로 냅니다.");

// 4. 데이터 수집
pres.addSection({ title: "데이터" });
s = content("데이터 수집", "데이터");
table(s, [
  ["데이터", "범위", "수집 방법"],
  ["KBO 경기 기록", "2010~2026, 11,388경기, 이닝별 점수와 구장", "KBO 게임센터 API (직접 작성한 수집 코드)"],
  ["KBO 선수 시즌 기록", "2010~2026 타격, 주루, 투구, 수비", "KBO 기록실 웹 폼 요청 (직접 작성)"],
  ["KBO 플레이별 기록", "2023~2026, 206,583타석", "Hugging Face 공개 데이터 (CC BY 4.0)"],
  ["MLB 플레이별 기록", "2015~2025, 1,904,877타석", "Retrosheet"],
  ["MLB 선수 시즌 기록", "2015~2025", "Lahman Baseball Database"],
], { colW: [2.1, 3.5, 3.4], rowH: 0.36 });
bullets(s, [
  "정리 결과: 타자-시즌 21,389행(규정 200타석 이상 5,490), 투수-시즌 13,212행(규정 상대 타자 150명 이상 6,667)",
  "기록 단위는 선수 한 명의 한 시즌(선수-시즌)이다",
], { y: 3.45, h: 1.4 });
s.addNotes("KBO는 게임센터 API와 기록실을 직접 수집했고, 플레이별 기록은 공개 데이터, MLB는 Retrosheet와 Lahman을 썼습니다.");

// 5. 데이터 처리
s = content("데이터 처리: 구장과 리그 차이 빼기", "데이터");
bullets(s, [
  "파크팩터: 같은 팀이 그 구장과 다른 구장에서 낸 기록을 비교해, 구장마다 홈런, 안타가 얼마나 더 나오는지 계산한다(3년 묶음, 경기가 적은 구장은 1 쪽으로 줄임)",
  "선수 기록을 파크팩터로 나눠 구장 효과를 뺀다",
  "같은 리그, 시즌 안의 백분위(0~1)로 바꿔 KBO와 MLB, 해마다 다른 수준을 맞춘다",
  "피처 두 묶음: S(시즌 합계 14개), F(S + 스윙, 헛스윙 같은 투구 기록, 타자 26개)",
  "검증하며 고친 것",
  { text: "계산 오류로 MLB 파크팩터가 모두 1 → 고친 뒤 다음 시즌 예측 상관 0.47 → 0.59", sub: true },
  { text: "KBO 2026 기록에 다른 시즌 페이지가 섞인 것을 발견해 다시 수집", sub: true },
  { text: "플레이 기록 합계와 공식 시즌 기록의 차이 0.11% 안쪽(MLB)", sub: true },
], { w: 5.3 });
const pf = (readCsv("data/processed/features/park_factors.csv") || [])
  .filter((r) => r.league === "KBO" && r.season === "2024" && r.event === "hr" && r.level === "pa" && r.window === "three_year" && +r.games >= 20)
  .sort((a, b) => +b.pf - +a.pf);
s.addChart(pres.charts.BAR, [{ name: "HR park factor", labels: pf.map((r) => r.park), values: pf.map((r) => +(+r.pf).toFixed(2)) }],
  { x: 6.0, y: 1.0, w: 3.6, h: 3.9, barDir: "bar", chartColors: ["7F7F7F"], valAxisMinVal: 0, valAxisMaxVal: 1.8,
    ...chartOpts("KBO 2024 홈런 파크팩터 (1 = 평균)", { showLegend: false, dataLabelFormatCode: "0.00", catAxisOrientation: "maxMin" }) });
s.addNotes("구장마다 홈런이 나오는 정도가 다르므로 파크팩터로 빼고, 리그와 시즌 안 백분위로 바꿔 수준 차이를 맞췄습니다. 대구와 문학은 홈런이 평균보다 50% 많이 나오는 구장입니다.");

// 6. 지표 풀이
s = content("이 발표에서 쓰는 지표", "데이터");
table(s, [
  ["지표", "뜻", "좋은 쪽"],
  ["실루엣", "같은 유형끼리는 가깝고 다른 유형과는 먼 정도 (−1~1)", "클수록"],
  ["귀무 대비 차이", "피처 사이 관계를 일부러 없앤 가짜 데이터의 실루엣을 뺀 값. 0보다 커야 진짜 구조", "클수록"],
  ["부트스트랩 ARI", "선수를 다시 뽑아 나눠도 같은 유형이 나오는 정도 (0~1)", "1에 가까울수록"],
  ["시즌 분할 ARI", "홀수 해와 짝수 해로 따로 나눠도 같은 유형이 나오는 정도 (0~1)", "1에 가까울수록"],
  ["카파", "다음 시즌에도 같은 유형인 비율에서 우연히 같을 몫을 뺀 값 (0 = 우연)", "클수록"],
  ["정확도, 로그 손실", "유형을 맞힌 비율 / 맞힌 유형에 얼마나 높은 확률을 줬는지", "정확도 클수록, 손실 작을수록"],
  ["ECE", "모델이 70%라고 한 경우 실제로 70% 맞는지의 어긋남", "작을수록"],
  ["상관, RMSE, MAE", "예측과 실제가 함께 움직이는 정도 / 예측 오차의 크기", "상관 클수록, 오차 작을수록"],
  ["득점 가치 (RE24)", "주자, 아웃 상황마다 그 이닝에 앞으로 날 것으로 기대되는 득점", ""],
], { colW: [1.9, 5.3, 1.8], rowH: 0.38, fontSize: 10.5 });
s.addNotes("뒤에서 나오는 지표를 미리 풀어 둡니다. 유형이 진짜 구조인지는 가짜 데이터와 비교한 차이로, 믿을 만한지는 다시 뽑아도 같은지로 봅니다.");

// 7. 선수 유형 모델: 수정 과정
pres.addSection({ title: "선수 유형 모델" });
s = content("선수 유형 모델: 수정 과정", "선수 유형 모델");
table(s, [
  ["단계", "방법", "결과", "판단"],
  ["계획 (11/11)", "6개 비율 → 오토인코더 → K-평균, 유형 수를 미리 정함", "", "유형 수를 미리 정하지 않기로 바꿈"],
  ["시험판 (11/18)", "오토인코더 2차원, K-평균 4유형", "실루엣 0.38", "가짜 데이터보다 낮아 폐기"],
  ["기준선 (11/25)", "6개 비율, 표현 공간 4개 × 유형 수 2~10, 선택 규칙", "타자, 투수 모두 2유형", "3개 이상은 근거 부족"],
  ["최종 (11/26)", "피처 26개(타자), 21개(투수), 같은 규칙으로 두 단계 분할", "타자 4유형, 투수 5유형", "채택"],
], { colW: [1.4, 3.6, 1.9, 2.1], rowH: 0.45 });
bullets(s, [
  "표현 공간: 원래 피처, PCA(주성분), 오토인코더 2, 3차원 잠재 공간",
  "선택 규칙(결과를 보기 전에 정함): 두 ARI가 모두 0.7 이상이고 귀무 대비 차이가 가짜 데이터 흔들림의 2배를 넘는 후보 중 차이가 가장 큰 것",
  "나뉜 유형마다 같은 규칙을 다시 적용해 한 번 더 나눈다(두 단계까지)",
], { y: 3.55, h: 1.5 });
s.addNotes("처음에는 유형 수를 미리 정했지만, 근거 없이 유형을 만들지 않으려고 규칙을 먼저 정하고 그 규칙을 통과한 만큼만 나눴습니다.");

// 8. 선수 유형 결과
s = content("선수 유형 모델: 결과", "선수 유형 모델");
bullets(s, [
  "타자 4유형",
  { text: "적극 스윙형 (에레디아, 손호영), 단타·주루형 (박해민, 황성빈)", sub: true },
  { text: "장타·삼진형 (김재환, 페라자), 선구형 (권희동, 박성한)", sub: true },
  "투수 5유형",
  { text: "선발: 볼넷 많은 형, 맞혀 잡는 형, 삼진형 에이스 (앤더슨, 폰세)", sub: true },
  { text: "불펜: 구위형 (김서현), 맞혀 잡는 형 (김재윤)", sub: true },
  "다음 시즌에도 같은 유형인 정도 (카파)",
  { text: "타자 0.57, 투수 0.47 (6개 피처 기준선 0.34, 0.35)", sub: true },
  "유형 이름은 분류가 끝난 뒤 오른쪽 프로필을 보고 붙였다",
], { w: 4.4 });
s.addImage({ path: path.join(ROOT, "results/final_figures/type_profiles.png"), x: 5.0, y: 0.95, w: 4.6, h: 4.09 });
s.addNotes("타자는 4유형, 투수는 5유형으로 나뉘었습니다. 오른쪽 그림은 유형마다 리그 백분위의 평균으로, 빨간색은 높고 파란색은 낮습니다.");

// 9. 선수 유형 평가
s = content("선수 유형 모델: 기본 방법과 비교", "선수 유형 모델");
const ma = readCsv("results/baselines/model_a_baselines.csv") || [];
const f3 = (v) => (v === undefined || v === "" ? "" : (+v).toFixed(2));
const label = { kmeans: "K-평균", ward: "Ward 계층 군집", gmm: "가우스 혼합(GMM)" };
const rowsA = [["대상", "방법", "유형 수", "귀무 대비 차이", "부트스트랩 ARI", "시즌 분할 ARI", "카파"]];
for (const g of ["hitter", "pitcher"]) {
  const gk = g === "hitter" ? "타자" : "투수";
  for (const r of ma.filter((x) => x.group === g)) {
    if (r.method.startsWith("final")) { rowsA.push([gk, "최종: 두 단계 분할", r.k, "단계마다 통과", "단계마다 0.7 이상", "단계마다 0.7 이상", f3(r.kappa_next)]); continue; }
    if (r.note === "first split only") continue;
    const name = label[r.method] + (r.note.startsWith("k by BIC") ? " (BIC로 유형 수 선택)" : "");
    rowsA.push([gk, name, r.k, f3(r.null_gap), f3(r.boot_ARI), f3(r.season_ARI), f3(r.kappa_next)]);
  }
  const da = (readCsv("results/deepaa/tables/summary.csv") || []).find((x) => x.group === g && x.version === "F");
  if (da) rowsA.push([gk, "DeepAA (원형 분석, 수업 밖)", String(da.k_selected).includes("없음") ? `통과 없음 (${String(da.k_selected).match(/k=(\d+)/)[1]})` : da.k_selected, f3(da.gap) + " (R²)", f3(da.boot_ARI), f3(da.season_ARI), f3((da.same_dominant - da.chance) / (1 - da.chance))]);
}
table(s, rowsA, { colW: [0.6, 2.7, 1.0, 1.25, 1.25, 1.2, 1.0], rowH: 0.27, fontSize: 9.5 });
s.addText("같은 유형 수로 한 번에 나누면 다시 뽑을 때 경계가 흔들리고(ARI 0.7 미만), GMM은 유형 수를 2로 고르지만 가짜 데이터보다 구조가 약하다. DeepAA는 어느 유형 수에서도 안정성 기준을 넘지 못했다.",
  { x: 0.5, y: 4.75, w: 9.0, h: 0.45, fontFace: FONT, fontSize: 11, color: BLACK, isTextBox: true });
s.addNotes("널리 쓰이는 군집 방법과 같은 지표로 비교했습니다. 최종 방법만 매 단계에서 안정성 기준을 넘었습니다. DeepAA는 선수를 극단 원형의 혼합으로 보는 수업 밖 방법이고, 귀무 대비 차이는 실루엣 대신 복원 R²로 쟀습니다.");

// 10. 설문 연결 모델: 방법
pres.addSection({ title: "설문 연결 모델" });
s = content("설문 연결 모델: 가상 설문으로 학습", "설문 연결 모델");
box(s, 0.5, 1.15, 2.0, 0.85, "프로 선수 백분위", "삼진, 볼넷, 장타 등");
box(s, 2.85, 1.15, 2.0, 0.85, "평가자 오차 더하기", "잘못 봄 + 자기 후하게");
box(s, 5.2, 1.15, 2.0, 0.85, "1~5점 가상 설문", "자기 1명 + 동료 2명");
box(s, 7.55, 1.15, 1.95, 0.85, "유형 맞히기 학습", "유형 확률 출력");
arrow(s, 2.5, 1.57, 2.85, 1.57); arrow(s, 4.85, 1.57, 5.2, 1.57); arrow(s, 7.2, 1.57, 7.55, 1.57);
bullets(s, [
  "프로 선수에게는 설문이 없으므로, 기록의 백분위로 \"평가자가 이렇게 답했을 것\"을 만든다",
  "문항: 타자 기본 5개(컨택, 선구안, 장타력, 안타 생산, 주력) + 스윙 성향 2개, 투수 기본 3개(구위, 제구, 체력) + 3볼 카운트",
  "학습 2015~2022 MLB, 평가 2023년 이후 KBO와 MLB (평가 선수는 학습에 쓰지 않음)",
  "비교한 모델: 다수 유형 찍기, kNN, 그래디언트 부스팅, 유형 중심 거리(계획서 기준선), 로지스틱 회귀, MLP(잡음을 넣어 학습)",
  "선택 규칙(실행 전에 정함): 평가자 3명, 보통 잡음에서 로그 손실이 가장 작은 모델, 0.01 안쪽이면 단순한 모델",
], { y: 2.3, h: 2.8 });
s.addNotes("프로 선수의 기록을 평가자가 보고 답한 것처럼 바꿔 가상 설문을 만들고, 그 설문으로 유형을 맞히도록 학습했습니다.");

// 11. 설문 연결 모델: 결과
s = content("설문 연결 모델: 결과", "설문 연결 모델");
const mb = readCsv("results/baselines/model_b_baselines.csv") || [];
const sets = ["H5", "H7", "P3", "P4"];
const setLabel = { H5: "타자 기본", H7: "타자 +스윙", P3: "투수 기본", P4: "투수 +3볼" };
const pick = (m) => sets.map((it) => { const r = mb.find((x) => x.items === it && x.model.replace(" (chosen)", "") === m); return r ? +(+r.accuracy).toFixed(2) : 0; });
s.addChart(pres.charts.BAR, [
  { name: "다수 유형", labels: sets.map((x) => setLabel[x]), values: pick("majority") },
  { name: "kNN", labels: sets.map((x) => setLabel[x]), values: pick("knn (k=50)") },
  { name: "그래디언트 부스팅", labels: sets.map((x) => setLabel[x]), values: pick("gradient boosting") },
  { name: "로지스틱 회귀 (선택)", labels: sets.map((x) => setLabel[x]), values: pick("logit") },
], { x: 0.4, y: 0.95, w: 5.3, h: 4.1, barDir: "col", barGrouping: "clustered", chartColors: ["D9D9D9", "A6A6A6", "7F7F7F", "262626"],
  valAxisMinVal: 0, valAxisMaxVal: 1, ...chartOpts("평가자 3명, 보통 잡음에서 유형 정확도", { showLegend: true, legendPos: "b", showValue: false }) });
bullets(s, [
  "로지스틱 회귀(검은 막대)가 선택되었다. 정확도 타자 기본 0.64, +스윙 0.75, 투수 기본 0.69, +3볼 0.74",
  "모델 사이 차이는 0.02 안쪽이다",
  "가장 많은 유형만 찍으면 0.28(타자), 0.24(투수)",
  "평가자 1, 3, 5명: 타자 0.57, 0.64, 0.66",
  "확률 보정 오차(ECE) 0.02~0.03",
  "설문 오차가 없을 때의 상한(0.69~0.84)보다 0.05~0.10 낮다",
], { x: 5.9, w: 3.7 });
s.addNotes("선택된 로지스틱 회귀는 찍기보다 두 배 넘게 정확했고, 스윙 성향 문항을 더하면 타자 정확도가 0.75까지 올랐습니다. 평가자가 많을수록 정확해집니다.");

// 12. 롤모델과 발전 방향
pres.addSection({ title: "롤모델과 시뮬레이터" });
s = content("롤모델과 발전 방향", "롤모델과 시뮬레이터");
bullets(s, [
  "1. 설문으로 부원에게 가장 가까운 유형을 정한다",
  "2. 그 유형 안에서 성적(600타석당 평균보다 더 낸 득점)이 상위 20%인 프로 시즌을 후보로 둔다",
  "3. 후보 중 설문 문항이 가장 가까운 시즌 3개를 롤모델로 보여 준다",
  "4. 가장 가까운 롤모델과 문항별 차이가 큰 능력을 \"키울 능력\"으로 제시한다",
  "평가: 비슷한 선수 20명의 다음 시즌 변화로 그 선수의 다음 시즌 성적을 예측해 봤다(PECOTA 방식)",
], { w: 5.0 });
const cp = readCsv("results/baselines/comparables.csv") || [];
const cpName = { "regression to mean": "평균으로의 회귀", "random same type": "같은 유형 무작위", "type overlap + profile shape (earlier role model)": "이전 방식 (유형 겹침 + 모양)",
  "item distance within type (final role model)": "최종 방식 (같은 유형 + 문항 거리)" };
const cpRows = [["방법", "타자 RMSE", "투수 RMSE"]];
for (const m of Object.keys(cpName)) {
  const h = cp.find((x) => x.group === "hitter" && x.method === m), p = cp.find((x) => x.group === "pitcher" && x.method === m);
  if (h && p) cpRows.push([cpName[m], (+h.RMSE_next_value).toFixed(2), (+p.RMSE_next_value).toFixed(2)]);
}
table(s, cpRows, { x: 5.7, y: 1.1, w: 3.9, colW: [2.1, 0.9, 0.9], rowH: 0.38, fontSize: 10 });
s.addText("타자는 최종 방식이 가장 정확하다(작을수록 좋음). 투수는 해마다 성적 변동이 커서 차이가 거의 없다.",
  { x: 5.7, y: 3.25, w: 3.9, h: 0.8, fontFace: FONT, fontSize: 11, color: BLACK, isTextBox: true, valign: "top" });
s.addNotes("롤모델은 같은 유형 안에서 성적이 좋은 선수 가운데 문항이 가장 가까운 선수를 고릅니다. 비슷한 선수의 정보가 쓸모 있는지는 다음 시즌 예측으로 확인했습니다. 시연에서 이 화면을 보여 드립니다.");

// 13. 경기 시뮬레이터
s = content("경기 시뮬레이터: 팀 단위 계산", "롤모델과 시뮬레이터");
bullets(s, [
  "타자 9명의 타석 결과 확률로 경기를 수만 번 반복해 9이닝 기대 득점을 구한다. 주자가 몇 루까지 가는지는 KBO 플레이 기록 206,583타석의 상황별 빈도를 그대로 쓴다",
  "검증: KBO 리그 9이닝 득점을 시즌마다 오차 1.3% 안쪽으로 재현, 상황별 기대 득점이 KBO 실측과 일치",
  "수정: 유형 확률만 넣으면 팀 득점과의 상관이 −0.10이었다(유형은 스타일은 담지만 실력 수준은 덜 담음) → 설문 문항으로 수준을 보정해 0.47",
], { h: 2.0 });
s.addImage({ path: path.join(ROOT, "results/simulator/figures/validation.png"), x: 0.5, y: 3.0, w: 9.0, h: 2.11 });
s.addNotes("시뮬레이터는 타순과 작전처럼 주자 상황에 따라 달라지는 질문을 계산하는 도구입니다. 처음에는 유형만으로 팀 득점을 구별하지 못해 설문 문항 보정을 더했습니다.");

// 14. 시뮬레이터 평가
s = content("경기 시뮬레이터: 기존 득점 공식과 비교", "롤모델과 시뮬레이터");
const re = readCsv("results/baselines/runs_estimators.csv") || [];
const reName = { RC: "Runs Created", BaseRuns: "BaseRuns", Simulator: "시뮬레이터", LinearWeights: "선형 가중치*" };
const reOrder = ["RC", "BaseRuns", "Simulator", "LinearWeights"].map((k) => re.find((x) => x.estimator === k)).filter(Boolean);
s.addChart(pres.charts.BAR, [{ name: "MAE %", labels: reOrder.map((r) => reName[r.estimator]), values: reOrder.map((r) => +(+r.MAE_pct).toFixed(1)) }],
  { x: 0.4, y: 0.95, w: 5.0, h: 4.0, barDir: "col", chartColors: ["A6A6A6", "A6A6A6", "262626", "D9D9D9"], valAxisMinVal: 0,
    ...chartOpts("팀-시즌 152개, 경기당 득점 오차 (%)", { showLegend: false, dataLabelFormatCode: "0.0" }) });
bullets(s, [
  "Runs Created(Bill James), BaseRuns(David Smyth)는 팀 기록으로 득점을 추정하는 대표 공식이다",
  "시뮬레이터는 실제 득점에 맞추지 않고도 평균 오차 3.1%로 두 공식(5.2%, 5.1%)보다 정확했다",
  "* 선형 가중치(2.5%)는 시즌마다 리그 평균 득점에 맞춘 값이라 직접 비교가 어렵다",
  "평가 중 경기 기록에 취소된 경기가 0점으로 들어 있는 것을 찾아 걸러냈다",
], { x: 5.6, w: 4.0 });
s.addNotes("야구에서 널리 쓰는 득점 공식과 비교했습니다. 시뮬레이터는 따로 맞추지 않고도 오차가 3.1%로 두 공식보다 작았습니다.");

// 15. 정리
pres.addSection({ title: "정리" });
s = content("정리: 제출 전 확인 사항에 대한 답", "정리");
table(s, [
  ["확인 사항", "이 프로젝트"],
  ["본인과 관련된 문제인가", "기록이 없는 우리 학교 야구부의 타순, 훈련, 부원별 발전 방향을 설문으로 정한다"],
  ["데이터를 주체적으로 수집, 처리했는가", "API와 기록실 수집 코드를 직접 작성, 구장과 리그 보정, 검증 중 오류 두 건을 찾아 고침"],
  ["모델링을 직접 했는가", "오토인코더와 군집 선택 규칙, 가상 설문 학습, 경기 시뮬레이터, 롤모델을 직접 구현하고 기본 방법과 비교"],
  ["모델이 문제를 해결하는가", "설문 → 유형(정확도 0.64~0.75) → 롤모델과 키울 능력, 팀 득점 계산(오차 3.1%)"],
  ["핵심 기능에 주석을 달았는가", "모든 코드 단락에 역할을 한 문장으로 적음"],
], { colW: [2.8, 6.2], rowH: 0.55, fontSize: 11 });
s.addNotes("수업에서 안내한 확인 사항에 맞춰 정리했습니다.");

// 16. 한계
s = content("한계와 다음 단계", "정리");
bullets(s, [
  "실제 부원 설문은 아직 받지 못했다. 설문 파일만 넣으면 같은 코드로 바로 적용된다(모든 모델은 프로 데이터로 평가했다)",
  "설문 점수가 프로 리그 백분위와 같은 뜻이라는 전제가 있다",
  "학교 야구의 수준(볼넷, 실책 빈도)은 기록지가 없어 가정값을 썼다. 기록지 한두 경기를 받으면 맞출 수 있다",
  "투수는 비슷한 선수의 정보로 다음 시즌 예측이 나아지지 않았다",
  "\"1점 올리기\"에 드는 노력은 능력마다 다르지만 반영하지 않았다",
]);
s.addNotes("가장 큰 한계는 실제 설문을 아직 받지 못한 점입니다. 설문을 받으면 같은 코드로 바로 적용할 수 있습니다.");

// 17. 출처와 역할
s = content("출처와 역할 분담", "정리");
bullets(s, [
  "데이터: KBO 게임센터, KBO 기록실(koreabaseball.com), Hugging Face slothman3878/kbo_playbyplay, Retrosheet, Lahman Baseball Database(SABR)",
  "방법: Bill James, Runs Created / David Smyth, BaseRuns / Baseball Prospectus, PECOTA 비교 대상 / Keller et al. (2019), Deep Archetypal Analysis",
  "코드와 노트북: 프로젝트 파일(scripts/, notebooks/), 모델별 상세 평가: docs/final/model_evaluation.md",
], { h: 2.2 });
table(s, [
  ["이름", "맡은 부분"],
  ["2612 윤이산", "데이터 수집과 가공, 선수 유형 모델, 설문 연결 모델, 롤모델과 발전 방향"],
  ["2711 이찬율", "경기 시뮬레이터, 팀 유형 진단, 시나리오 비교, NBA 선수 유형 모델(방향 전환 전)"],
], { y: 2.7, colW: [1.6, 7.4], rowH: 0.4 });
s.addNotes("데이터와 방법의 출처, 역할 분담입니다.");

pres.writeFile({ fileName: OUT }).then((f) => console.log("저장:", path.relative(ROOT, f)));
