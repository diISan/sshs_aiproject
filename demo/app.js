// 발표 데모 화면으로, 설문 점수나 기록을 모델 B 유형 확률, 같은 유형의 닮은 목표 시즌, 발전 방향으로 바꿔 보여 주고 팀 방향 결과를 함께 보여 준다.
// 서버 없이 열리도록 데이터는 data/ 폴더의 window 변수 파일(MODEL_B, DEMO_DATA)에서 읽는다.
(function () {
  "use strict";

  // 데이터, 평가자 이름, '보강' 기준(백분위 차 0.15)을 둔다.
  const MB = window.MODEL_B;
  const D = window.DEMO_DATA;
  const RATERS = [["self", "자기"], ["peer1", "동료1"], ["peer2", "동료2"]];
  // 3볼 카운트 문항은 낮을수록 좋아서 발전 방향에서는 뒤집어 '3볼 줄이기'로 부른다.
  const GOOD_LABEL = { s_count: "3볼 줄이기" };
  const GROW_MIN = 0.15;
  // 팀 유형 번호의 해석이며 scripts/sim/team_map.py 결과(docs/simulator.md)에서 옮겼다.
  const TEAM_TYPE = ["선구·장타 쪽", "적극·단타 쪽"];
  // 팀 방향을 다시 계산할 때의 경기 수다. scenarios.py와 같되 브라우저에서 1초 안팎이 되도록 타순 탐색만 줄였다.
  const TEAM_GAMES = { lineup: 4000, values: 4000, strategy: 20000, pitcher: 10000, passes: 2 };

  // 기록 입력 칸이다. 이닝은 12.1(12와 1/3)처럼 적는다.
  const REC_FIELDS = {
    hitter: [["PA", "타석"], ["AB", "타수"], ["H", "안타"], ["2B", "2타"], ["3B", "3타"], ["HR", "홈런"], ["BB", "4사구"], ["SO", "삼진"], ["SF", "희비"], ["SB", "도루"], ["CS", "도실"]],
    pitcher: [["G", "경기"], ["IP", "이닝"], ["TBF", "타자"], ["SO", "삼진"], ["BB", "4사구"]],
  };

  // 자주 쓰는 작은 도구 함수(요소 찾기, HTML 이스케이프, 백분율, 깊은 복사, 범위 자르기)다.
  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v) => Math.round(v * 100);
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  // 백분위를 기록 사이트 관례의 파랑(낮음), 흰색(중간), 빨강(높음) 연속 색으로 바꾼다.
  const LOW = [86, 132, 214], MID = [247, 247, 248], HIGH = [222, 98, 86];
  function pcColor(p) {
    const t = clamp(p, 0, 1);
    const [a, b, u] = t < 0.5 ? [LOW, MID, t / 0.5] : [MID, HIGH, (t - 0.5) / 0.5];
    const c = a.map((v, i) => Math.round(v + (b[i] - v) * u));
    return `rgb(${c.join(",")})`;
  }

  // 성향 문항은 좋고 나쁨이 없으므로 흰색에서 회색으로만 진해지는 중립 색을 쓴다.
  const GREY = [170, 177, 187];
  function neutralColor(p) {
    const t = clamp(p, 0, 1);
    return `rgb(${MID.map((v, i) => Math.round(v + (GREY[i] - v) * t)).join(",")})`;
  }
  // 문항의 방향에 맞춰 칸 색을 고르며, 낮을수록 좋은 문항은 뒤집어 칠한다.
  function itemColor(item, p) {
    const b = D.items[item].better;
    if (b === 0) return neutralColor(p);
    return pcColor(b === -1 ? 1 - p : p);
  }

  // 설문 점수를 5등분 구간의 가운데 백분위로 읽는다(1점 0.1, 3점 0.5, 5점 0.9). 백분위를 점수로 되돌릴 때는 1~5점으로 자른다.
  const toPct = (score) => (score - 0.5) / 5;
  const toScore = (p) => clamp(p * 5 + 0.5, 1, 5);

  // 처음 응답과 기록을 보관해 두고, 화면 상태를 한곳에 둔다.
  const original = {}, originalRec = {};
  D.roster.forEach((m) => { original[m.code] = clone(m.raters); originalRec[m.code] = clone(m.record); });

  const state = {
    view: "person",
    group: "hitter",
    source: "survey",
    code: { hitter: firstCode("hitter"), pitcher: firstCode("pitcher") },
    cell: { item: null, rater: 0 },
    league: "all",
    target: 0,
    answers: clone(original),
    records: clone(originalRec),
  };

  // 그룹의 첫 부원, 부원 정보, 처음 응답이나 기록에서 바뀌었는지를 찾는다.
  function firstCode(group) {
    const m = D.roster.find((r) => r.group === group);
    return m ? m.code : null;
  }
  function member(code) { return D.roster.find((r) => r.code === code); }
  const edited = (code) => JSON.stringify(state.answers[code]) !== JSON.stringify(original[code]) ||
    JSON.stringify(state.records[code]) !== JSON.stringify(originalRec[code]);

  // 응답에 있는 문항으로 쓸 수 있는 가장 넓은 문항 묶음을 고른다(model_b.py predict와 같은 규칙).
  function pickSet(group, items) {
    const sets = Object.values(MB.sets).filter((s) => s.group === group && s.items.every((i) => items.includes(i)));
    sets.sort((a, b) => b.items.length - a.items.length);
    return sets[0];
  }

  // 문항 묶음의 계산 방식(선형, 중심 거리, MLP)대로 로짓을 낸다.
  function logits(set, x) {
    if (set.kind === "linear") return set.W.map((w, k) => w.reduce((acc, wi, i) => acc + wi * x[i], set.b[k]));
    if (set.kind === "centroid") return set.C.map((c) => -c.reduce((acc, ci, i) => acc + (x[i] - ci) ** 2, 0));
    if (set.kind === "mlp") {
      let h = x;
      set.layers.forEach((layer, li) => {
        h = layer.W.map((w, k) => w.reduce((acc, wi, i) => acc + wi * h[i], layer.b[k]));
        if (li < set.layers.length - 1) h = h.map((v) => Math.max(0, v));
      });
      return h;
    }
    throw new Error("알 수 없는 모델 형식: " + set.kind);
  }

  // 최댓값을 빼고 계산하는 소프트맥스다.
  function softmax(z) {
    const m = Math.max(...z);
    const e = z.map((v) => Math.exp(v - m));
    const s = e.reduce((a, b) => a + b, 0);
    return e.map((v) => v / s);
  }

  // 자기평가와 동료 2명의 점수를 문항마다 평균한다.
  function surveyMean(code) {
    const raters = state.answers[code];
    const mean = {};
    Object.keys(raters.self).forEach((i) => {
      mean[i] = RATERS.reduce((acc, [r]) => acc + raters[r][i], 0) / RATERS.length;
    });
    return mean;
  }

  // 분위수 101개로 값의 백분위를 선형 보간한다.
  function cdf(q, x) {
    if (x <= q[0]) return 0;
    if (x >= q[q.length - 1]) return 1;
    let lo = 0, hi = q.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (q[mid] <= x) lo = mid; else hi = mid; }
    const span = q[hi] - q[lo];
    return (lo + (span > 0 ? (x - q[lo]) / span : 0.5)) / (q.length - 1);
  }

  // 학교 기록을 학교 수준 가정으로 나눠 프로 기준으로 바꾸고, 표본만큼 KBO 평균 쪽으로 줄인 뒤 KBO 규정 선수 안 백분위로 읽는다.
  const ipOf = (s) => {
    const [a, b] = String(s).split(".");
    return (Number(a) || 0) + Math.min(Number(b) || 0, 2) / 3;
  };
  function recordItems(group, r) {
    const ref = D.record.ref[group], M = D.record.mult;
    const shrunk = (key, cnt, n) => (cnt + ref[key].k * ref[key].mean) / (Math.max(n, 0) + ref[key].k);
    const P = (key, cnt, n) => cdf(ref[key].q, shrunk(key, cnt, n));
    const out = {};
    if (group === "hitter") {
      const pa = r.PA, single = Math.max(r.H - r["2B"] - r["3B"] - r.HR, 0);
      const bip = r.AB - r.SO - r.HR + r.SF, on1 = single + r.BB;
      const pSb = P("SB", (r.SB + r.CS) / M.SB, on1), p3b = P("3B", r["3B"] / M["3B"], pa);
      out.s_contact = { metric: "삼진율", raw: pa ? r.SO / pa : 0, fmt: "pct", p: 1 - P("K", r.SO / M.K, pa) };
      out.s_eye = { metric: "4사구율", raw: pa ? r.BB / pa : 0, fmt: "pct", p: P("BB", r.BB / M.BB, pa) };
      out.s_power = { metric: "장타/타석", raw: pa ? (r["2B"] + r["3B"] + r.HR) / pa : 0, fmt: "pct",
        p: P("XBH", r["2B"] / M["2B"] + r["3B"] / M["3B"] + r.HR / M.HR, pa) };
      out.s_hit = { metric: "BABIP", raw: bip > 0 ? (r.H - r.HR) / bip : 0, fmt: "avg", p: P("BABIP", r.H - r.HR, bip) };
      out.s_speed = { metric: "도루 시도/출루", raw: on1 > 0 ? (r.SB + r.CS) / on1 : 0, fmt: "pct", p: cdf(ref.SPEED.q, (pSb + p3b) / 2) };
    } else {
      const ip = ipOf(r.IP);
      out.s_stuff = { metric: "삼진율", raw: r.TBF ? r.SO / r.TBF : 0, fmt: "pct", p: P("K", r.SO / M.K, r.TBF) };
      out.s_control = { metric: "4사구율", raw: r.TBF ? r.BB / r.TBF : 0, fmt: "pct", p: 1 - P("BB", r.BB / M.BB, r.TBF) };
      out.s_stamina = { metric: "경기당 이닝", raw: r.G ? ip / r.G : 0, fmt: "num", p: cdf(ref.IPG.q, (ip + ref.IPG.k * ref.IPG.mean) / (r.G + ref.IPG.k)) };
    }
    Object.values(out).forEach((o) => { o.score = toScore(o.p); });
    return out;
  }

  // 판정 자료(설문, 기록, 설문+기록)에 따라 모델에 넣을 문항 점수를 정한다. 기록으로 못 재는 문항은 설문 평균을 쓴다.
  function inputs(code) {
    const m = member(code);
    const sv = surveyMean(code);
    const rec = recordItems(m.group, state.records[code]);
    const final = {};
    Object.keys(sv).forEach((i) => {
      if (!rec[i] || state.source === "survey") final[i] = sv[i];
      else if (state.source === "record") final[i] = rec[i].score;
      else final[i] = (sv[i] + rec[i].score) / 2;
    });
    return { sv, rec, final };
  }

  // 문항 점수를 온도로 나눈 로짓의 소프트맥스로 유형 확률을 낸다.
  function probFromMean(group, mean) {
    const set = pickSet(group, Object.keys(mean));
    const x = set.items.map((i) => mean[i]);
    return { set, prob: softmax(logits(set, x).map((v) => v / set.temperature)) };
  }

  // 부원 한 명의 유형 확률과 확률 순서를 낸다.
  function predict(code) {
    const m = member(code);
    const inp = inputs(code);
    const { set, prob } = probFromMean(m.group, inp.final);
    const order = prob.map((p, k) => [p, k]).sort((a, b) => b[0] - a[0]);
    return { set, mean: inp.final, sv: inp.sv, rec: inp.rec, prob, order, top: order[0][1] };
  }

  // 처음 응답과 기록으로 판정한 결과다.
  function predictOriginal(code) {
    const a = state.answers[code], r = state.records[code];
    state.answers[code] = original[code];
    state.records[code] = originalRec[code];
    const p = predict(code);
    state.answers[code] = a;
    state.records[code] = r;
    return p;
  }

  // 같은 유형 후보 중 문항 거리가 가까운 시즌을 선수당 하나씩 골라 상위 몇 개를 돌려준다.
  function candidates(group, type, mean) {
    const pool = D.pool[group];
    const me = pool.items.map((i) => toPct(mean[i]));
    const best = new Map();
    pool.rows.forEach((r) => {
      if (r.type !== type) return;
      if (state.league !== "all" && r.league !== state.league) return;
      const d = Math.sqrt(r.s.reduce((acc, v, i) => acc + (v - me[i]) ** 2, 0));
      const key = r.league + "|" + r.name;
      const prev = best.get(key);
      if (!prev || d < prev.d) best.set(key, { row: r, d });
    });
    return [...best.values()].sort((a, b) => a.d - b.d).slice(0, D.config.top_n);
  }

  // 문항마다 나와 목표의 백분위와 차이를 계산한다(낮을수록 좋은 문항은 뒤집는다).
  function growthRows(group, mean, target) {
    return D.pool[group].items.map((item, i) => {
      const meta = D.items[item];
      let me = toPct(mean[item]);
      let tg = target.s[i];
      if (meta.better === -1) { me = 1 - me; tg = 1 - tg; }
      return { item, meta, label: GOOD_LABEL[item] || meta.label, me, tg, gap: tg - me, style: meta.better === 0 };
    });
  }

  // 유형 번호를 화면에 보일 유형 이름으로 바꾼다.
  const typeName = (group, k) => D.types[group][k].name;

  // 부원 선택 줄과 분할 버튼 상태를 그린다. 고친 부원에는 별표를 붙인다.
  function renderBars() {
    const list = D.roster.filter((m) => m.group === state.group);
    const cur = state.code[state.group];
    $("#roster").innerHTML = list.map((m) => {
      const on = m.code === cur;
      const ed = edited(m.code);
      return `<button type="button" role="radio" data-code="${m.code}" aria-checked="${on}" tabindex="${on ? 0 : -1}"` +
        ` class="${ed ? "is-edited" : ""}" aria-label="${m.code}${ed ? ", 고침" : ""}">${m.code}</button>`;
    }).join("");
    $("#reset").disabled = !D.roster.some((m) => edited(m.code));
    const sync = (sel, key, val) => document.querySelectorAll(`${sel} button`).forEach((b) => {
      const on = b.dataset[key] === val;
      b.setAttribute("aria-checked", on);
      b.tabIndex = on ? 0 : -1;
    });
    sync("#group-switch", "group", state.group);
    sync("#source-switch", "source", state.source);
    sync("#league-switch", "league", state.league);
  }

  // 문항 × 세 평가자 점수표를 그린다. 설문+기록이면 설문 평균, 기록 점수, 반영 점수 열을 덧붙인다.
  function renderSurvey(pred) {
    const code = state.code[state.group];
    const m = member(code);
    const both = state.source === "both";
    $("#survey-key").innerHTML = `<span>나쁨</span><i aria-hidden="true"></i><span>좋음</span>` +
      (m.group === "hitter" ? `<b class="swatch" aria-hidden="true"></b><span>성향</span>` : "");
    $("#survey thead").innerHTML = `<tr><th scope="col">문항</th>${RATERS.map(([, l]) => `<th scope="col" class="num">${l}</th>`).join("")}` +
      (both ? `<th scope="col" class="num">설문</th><th scope="col" class="num">기록</th><th scope="col" class="num">반영</th>`
        : `<th scope="col" class="num">평균</th>`) + `</tr>`;
    const items = pred.set.items;
    if (!items.includes(state.cell.item)) state.cell.item = items[0];
    const raters = state.answers[code];
    const shade = (item, v) => `style="background:${itemColor(item, toPct(v))}"`;

    $("#survey tbody").innerHTML = items.map((item) => {
      const meta = D.items[item];
      const cells = RATERS.map(([r, rl], ri) => {
        const v = raters[r][item];
        const on = state.cell.item === item && state.cell.rater === ri;
        return `<td><button type="button" class="cell" data-item="${item}" data-rater="${ri}" aria-pressed="${on}" tabindex="${on ? 0 : -1}"` +
          ` aria-label="${esc(meta.label)} ${rl} ${v}점" style="--pc:${itemColor(item, toPct(v))}">${v}</button></td>`;
      }).join("");
      const sv = pred.sv[item], rec = pred.rec[item];
      const tail = both
        ? `<td class="num avg sub" ${shade(item, sv)}>${sv.toFixed(1)}</td>` +
          `<td class="num avg sub" ${rec ? shade(item, rec.score) : ""}>${rec ? rec.score.toFixed(1) : "–"}</td>` +
          `<td class="num avg" ${shade(item, pred.mean[item])}>${pred.mean[item].toFixed(1)}</td>`
        : `<td class="num avg" ${shade(item, sv)}>${sv.toFixed(1)}</td>`;
      return `<tr class="${state.cell.item === item ? "is-row" : ""}"><td${meta.better === -1 ? ' title="낮을수록 좋음"' : ""}>${esc(meta.label)}</td>${cells}${tail}</tr>`;
    }).join("");

    const item = state.cell.item;
    const meta = D.items[item];
    const [rKey, rLabel] = RATERS[state.cell.rater];
    const cur = raters[rKey][item];
    $("#editor-head").innerHTML = `<b>${esc(meta.label)}</b> ${rLabel}`;
    $("#score-btns").innerHTML = [1, 2, 3, 4, 5].map((v) =>
      `<button type="button" role="radio" data-score="${v}" aria-checked="${v === cur}" tabindex="${v === cur ? 0 : -1}" aria-label="${v}점">${v}</button>`).join("");
  }

  // 기록 한 줄(입력 칸)과 문항 환산표를 그린다. 입력 중에는 입력 칸을 다시 만들지 않는다.
  function renderRecord(pred, rebuild) {
    const code = state.code[state.group];
    const g = member(code).group;
    const rec = state.records[code];
    const fields = REC_FIELDS[g];
    if (rebuild) {
      $("#statline thead").innerHTML = `<tr>${fields.map(([, l]) => `<th scope="col" class="num">${l}</th>`).join("")}</tr>`;
      $("#statline tbody").innerHTML = `<tr>${fields.map(([k, l]) =>
        `<td><input type="text" inputmode="${k === "IP" ? "decimal" : "numeric"}" data-rec="${k}" value="${esc(rec[k])}" aria-label="${l}"></td>`).join("")}</tr>`;
    }
    const fmt = (o) => o.fmt === "pct" ? (o.raw * 100).toFixed(1) + "%" : o.fmt === "avg" ? o.raw.toFixed(3).replace(/^0/, "") : o.raw.toFixed(1);
    $("#convert tbody").innerHTML = pred.set.items.map((item) => {
      const o = pred.rec[item];
      const meta = D.items[item];
      if (!o) {
        return `<tr class="is-ref"><td>${esc(meta.label)}</td><td>설문</td><td class="num">–</td>` +
          `<td class="num avg" style="background:${itemColor(item, toPct(pred.sv[item]))}">${pred.sv[item].toFixed(1)}</td></tr>`;
      }
      return `<tr><td>${esc(meta.label)}</td><td>${o.metric}</td><td class="num">${fmt(o)}</td>` +
        `<td class="num avg" style="background:${itemColor(item, toPct(o.score))}">${o.score.toFixed(1)}</td></tr>`;
    }).join("");
  }

  // 부원 코드, 유형, 특징, 판정 자료, 정확도를 기록 사이트의 선수 정보표처럼 그린다.
  function renderProfile(pred) {
    const g = state.group;
    const code = state.code[g];
    const [p1, k1] = pred.order[0];
    const [p2, k2] = pred.order[1];
    const n1 = typeName(g, k1), n2 = typeName(g, k2);
    let type = `<b>${esc(n1)}</b>`;
    if (p1 < 0.5) type = p2 >= 0.6 * p1 ? `<b>${esc(n1)}</b> / ${esc(n2)}` : `<b>${esc(n1)}</b> (불확실)`;
    const rec = state.records[code];
    const nRec = g === "hitter" ? `${rec.PA}타석` : `${rec.TBF}타자`;
    const source = { survey: "설문 3명", record: `기록 ${nRec}`, both: `설문 3명 + 기록 ${nRec}` }[state.source];
    const s = pred.set;
    const rows = [
      ["유형", type],
      ["특징", esc(D.types[g][k1].desc)],
      ["판정 자료", source],
      ["정확도", s.accuracy_mid3 != null ? `<span title="설문 평가자 3명 기준. 기록 판정은 검증하지 않음">${pct(s.accuracy_mid3)}%</span>` : "–"],
    ];
    if (edited(code)) {
      const op = predictOriginal(code);
      rows.push(["처음 값", `${esc(typeName(g, op.top))} ${pct(op.prob[op.top])}%`]);
    }
    $("#code-title").textContent = code;
    $("#profile tbody").innerHTML = rows.map(([k, v], i) => `<tr><th scope="row">${k}</th><td${i === 0 ? ' id="prof-type"' : ""}>${v}</td></tr>`).join("");

    const body = $("#probs tbody");
    if (body.children.length !== pred.prob.length || body.dataset.group !== g) {
      body.dataset.group = g;
      body.innerHTML = pred.prob.map((_, k) =>
        `<tr><td class="pname">${esc(typeName(g, k))}</td><td><span class="track"><span class="fill"></span></span></td><td class="pval"></td></tr>`).join("");
    }
    [...body.children].forEach((tr, k) => {
      tr.classList.toggle("is-top", k === pred.top);
      tr.querySelector(".fill").style.setProperty("--p", pred.prob[k].toFixed(4));
      tr.querySelector(".pval").textContent = pct(pred.prob[k]) + "%";
    });
  }

  // 목표 시즌의 기록을 두 줄짜리 기록표로 만든다.
  function statTable(group, st) {
    const f3 = (v) => v.toFixed(3).replace(/^0/, "");
    const p1 = (v) => (v * 100).toFixed(1) + "%";
    const rows = group === "hitter"
      ? [[["타율", f3(st.AVG)], ["출루율", f3(st.OBP)], ["장타율", f3(st.SLG)], ["홈런", st.HR]],
        [["타석", st.PA], ["도루", st.SB], ["삼진율", p1(st["K%"])], ["볼넷율", p1(st["BB%"])]]]
      : [[["경기", st.G], ["선발", st.GS], ["이닝", st.IP], ["피홈런", st.HR]],
        [["상대 타자", st.TBF], ["삼진율", p1(st["K%"])], ["볼넷율", p1(st["BB%"])], ["경기당 이닝", (st.IP / st.G).toFixed(1)]]];
    return `<table class="grid stats">${rows.map((r) =>
      `<tr>${r.map(([k]) => `<th scope="col">${k}</th>`).join("")}</tr><tr>${r.map(([, v]) => `<td>${v}</td>`).join("")}</tr>`).join("")}</table>`;
  }

  // 백분위를 '상위 몇 %'로 바꾼다.
  const topShare = (p) => Math.max(1, Math.round((1 - p) * 100));

  // 목표 시즌과 다른 후보를 그린다.
  function renderTarget(pred, cands) {
    const g = state.group;
    const box = $("#target-main");
    const alts = $("#target-alts");
    if (!cands.length) {
      box.innerHTML = `<p class="empty">${state.league} 후보 없음` +
        `<button type="button" class="link-btn" data-goto-league="all">전체 리그</button></p>`;
      alts.innerHTML = "";
      return null;
    }
    if (state.target >= cands.length) state.target = 0;
    const c = cands[state.target].row;
    box.innerHTML =
      `<p class="target-name">${esc(c.name)}</p>` +
      `<p class="target-meta">${esc(c.team)} · ${c.league} ${c.season} · ${esc(typeName(g, c.type))}</p>` +
      `<p class="target-meta">유형 내 상위 ${topShare(c.perf_pct)}% · 리그 상위 ${topShare(c.league_pct)}%</p>` +
      statTable(g, c.stats);
    const others = cands.map((x, i) => (i === state.target ? "" :
      `<button type="button" data-target="${i}">${esc(x.row.name)} ${x.row.season}</button>`)).join("");
    alts.innerHTML = others ? `<span>다른 후보</span>${others}` : "";
    return c;
  }

  // 문항별 나 대 목표 백분위와 차이를 그리며, 차이가 큰 능력 문항 세 개까지 '보강'으로 표시한다.
  function renderGrowth(pred, target) {
    const g = state.group;
    const body = $("#growth tbody");
    if (!target) { body.innerHTML = ""; return; }
    const rows = growthRows(g, pred.mean, target);
    const ability = rows.filter((r) => !r.style);
    // 5점(백분위 90)이면 설문으로는 더 올릴 수 없으므로 보강에서 빼고 '최고점'으로 둔다.
    const ceil = (r) => r.me >= toPct(5) - 1e-9 && r.gap > 0;
    const grow = new Set(ability.filter((r) => r.gap >= GROW_MIN && !ceil(r)).sort((a, b) => b.gap - a.gap).slice(0, 3).map((r) => r.item));
    const ordered = [...ability, ...rows.filter((r) => r.style)];
    body.innerHTML = ordered.map((r) => {
      let note = "";
      if (r.style) note = "성향";
      else if (grow.has(r.item)) note = "보강";
      else if (ceil(r)) note = "최고점";
      const gap = Math.round(r.gap * 100);
      const color = (v) => (r.style ? neutralColor(v) : pcColor(v));
      return `<tr class="${grow.has(r.item) ? "is-grow" : ""}${r.style ? " is-ref" : ""}"><td>${esc(r.label)}</td>` +
        `<td class="num pc" data-k="${r.item}-me" style="--pc:${color(r.me)}">${pct(r.me)}</td>` +
        `<td class="num pc" data-k="${r.item}-tg" style="--pc:${color(r.tg)}">${pct(r.tg)}</td>` +
        `<td class="num">${gap > 0 ? "+" + gap : String(gap).replace("-", "−")}</td><td>${note}</td></tr>`;
    }).join("");
  }

  // 개인 결과 화면 전체를 현재 상태로 다시 그린다.
  function renderPerson(opts = {}) {
    const code = state.code[state.group];
    const pred = predict(code);
    const rec = state.source === "record";
    $("#survey-panel").hidden = rec;
    $("#record-panel").hidden = !rec;
    $("#survey-key").hidden = rec;
    renderBars();
    renderSurvey(pred);
    renderRecord(pred, !opts.keepInputs);
    renderProfile(pred);
    const target = renderTarget(pred, candidates(state.group, pred.top, pred.mean));
    renderGrowth(pred, target);
  }

  // 팀 표의 부원 코드는 누르면 그 부원의 개인 결과로 가는 링크다.
  const codeLink = (code) => `<button type="button" class="code-link" data-goto="${code}">${code}</button>`;

  // 팀 방향 값을 화면용으로 맞춘다. 예시 설문 그대로면 미리 계산한 값(유지율 포함)을, 고친 뒤면 화면에서 다시 계산한 값(유지율 없음)을 쓴다.
  function teamView(T, live) {
    if (!live) {
      return {
        live: false, typeIndex: T.team_type.index, typeProb: T.team_type.prob, profile: T.team_type.profile,
        lineup: T.lineup, items: T.item_effect, top3: T.player_top3, strategy: T.strategy, pitchers: T.pitchers, focus: T.pitcher_focus,
        keep: { team: T.team_type.keep, starters: T.keep_starters, small: T.keep_small_worse, items: T.keep_item_top2,
          ace: T.keep_ace, best: T.keep_best_strategy, focus: T.keep_pitcher_focus, top4: T.keep_top4 },
      };
    }
    const label = (i) => D.items[i].label;
    return {
      live: true, typeIndex: T.team_type.index, typeProb: T.team_type.prob, profile: T.team_type.profile,
      lineup: T.lineup.map((r) => ({ slot: r.slot, code: r.code, type: typeName("hitter", r.typeIndex) })),
      items: T.item_effect.map((r) => ({ item: r.item, label: label(r.item), runs: r.runs })),
      top3: T.player_top3.map((r) => ({ code: r.code, label: label(r.item) })),
      strategy: D.team.strategy.map((s) => ({ key: s.key, label: s.label, runs: T.strategy[s.key] })),
      pitchers: T.pitchers.map((p) => ({ code: p.code, type: typeName("pitcher", p.type), ra9: p.ra9 })),
      focus: label(T.pitcher_focus), keep: null,
    };
  }

  // 지금 입력(설문, 기록, 판정 자료)으로 팀 방향을 시뮬레이터로 다시 계산한다(scripts/sim/scenarios.py evaluate를 옮긴 sim.js). 같은 입력은 다시 쓴다.
  const teamCache = new Map();
  function liveTeam(answers, records, source) {
    const key = JSON.stringify([source, answers, records]);
    if (!teamCache.has(key)) {
      const saved = [state.answers, state.records, state.source];
      [state.answers, state.records, state.source] = [answers, records, source];
      const rows = { hitter: [], pitcher: [] };
      D.roster.forEach((m) => {
        const p = predict(m.code);
        rows[m.group].push({ code: m.code, prob: p.prob, mean: p.mean, type: p.top });
      });
      [state.answers, state.records, state.source] = saved;
      if (teamCache.size > 30) teamCache.clear();
      teamCache.set(key, window.TEAM_SIM.evaluate(D.sim, rows.hitter, rows.pitcher, (g, mean) => probFromMean(g, mean).prob, TEAM_GAMES));
    }
    return teamCache.get(key);
  }

  // 팀 화면 표 칸의 글자를 위치별로 모은다(처음 결과와 달라진 칸을 찾는 데 쓴다).
  function teamCells() {
    const m = new Map();
    document.querySelectorAll("#view-team table").forEach((t, ti) =>
      t.querySelectorAll("tbody tr").forEach((tr, ri) => tr.querySelectorAll("td").forEach((td, ci) => m.set(`${ti}|${ri}|${ci}`, td))));
    return m;
  }

  // 팀 화면을 지금 입력에 맞춘다. 고친 입력이면 처음 설문으로 같은 방식으로 계산한 결과와 달라진 칸에 바뀐 값 표시를 한다.
  let teamShown = null;
  function refreshTeam() {
    const key = JSON.stringify([state.source, state.answers, state.records]);
    if (key === teamShown) return;
    teamShown = key;
    const note = $("#team-note");
    if (state.source === "survey" && !D.roster.some((m) => edited(m.code))) {
      renderTeam(teamView(D.team, false));
      note.textContent = "";
      return;
    }
    note.textContent = "계산 중";
    requestAnimationFrame(() => setTimeout(() => {
      if (teamShown !== key) return;
      renderTeam(teamView(liveTeam(original, originalRec, "survey"), true));
      const before = new Map([...teamCells()].map(([k, td]) => [k, td.textContent]));
      renderTeam(teamView(liveTeam(state.answers, state.records, state.source), true));
      teamCells().forEach((td, k) => {
        if (before.get(k) === td.textContent) return;
        td.classList.remove("is-changed");
        void td.offsetWidth;
        td.classList.add("is-changed");
      });
      note.textContent = "수정 반영";
    }, 0));
  }

  function renderTeam(V) {
    const K = V.keep || {};
    // 반올림이 80% 기준을 넘어 보이게 하는 값은 내림한다.
    const P = (v) => (v < 0.8 ? Math.floor(v * 100) : pct(v)) + "%";
    const f2 = (v) => v.toFixed(2);
    const signed = (v) => (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(2);
    const keep3 = V.live ? [] : V.top3.map((r) => pct(r.keep));
    const small = V.strategy.find((s) => s.key === "small");
    const power = V.strategy.find((s) => s.key === "power");
    const base = V.strategy.find((s) => s.key === "standard");
    const rows = [
      ["팀 유형", `${TEAM_TYPE[V.typeIndex]} (${f2(V.typeProb)})`, K.team],
      ["선발 타자", "추천 타순 9명", K.starters],
      ["작전 야구", `기본 대비 ${signed(small.runs - base.runs)}점`, K.small],
      ["우선 훈련", V.items.slice(0, 2).map((r) => r.label).join(", "), K.items],
      ["1선발", V.pitchers[0].code, K.ace],
      ["기본 vs 강공", `기본 ${signed(base.runs - power.runs)}점`, K.best],
      ["투수 훈련", V.focus, K.focus],
      ["1~4번", V.lineup.slice(0, 4).map((r) => r.code).join(", "), K.top4],
      ["부원별 훈련", V.top3.map((r) => `${r.code} ${r.label}`).join(", "), null, keep3.length ? `${Math.min(...keep3)}~${Math.max(...keep3)}%` : null],
    ].map(([k, v, keep, text]) => ({ k, v, keep, text, dir: keep != null && keep >= 0.8 }));
    // 다시 계산한 결과에는 잡음 설문 200개의 유지율이 없어 유지율과 판단을 비운다.
    $("#team-summary tbody").innerHTML = rows.map((r) => V.live
      ? `<tr><td>${r.k}</td><td>${esc(r.v)}</td><td class="num keep">–</td><td>–</td></tr>`
      : `<tr class="${r.dir ? "is-dir" : "is-ref"}"><td>${r.k}</td><td>${esc(r.v)}</td><td class="num keep">${r.text || P(r.keep)}</td><td>${r.dir ? "방향" : "참고"}</td></tr>`).join("");

    // 부원 유형 확률의 평균 비율이며 팀 유형 판정의 입력이다.
    const prof = V.profile;
    $("#team-comp").innerHTML = [["hitter", "h", "타자"], ["pitcher", "p", "투수"]].map(([g, key, lab]) =>
      `<table class="grid comp"><thead><tr><th scope="col">${lab}</th>${D.types[g].map((t) => `<th scope="col" class="num">${esc(t.name)}</th>`).join("")}</tr></thead>` +
      `<tbody><tr><td>비율</td>${D.types[g].map((t, k) => `<td class="num">${pct(prof[key + k])}%</td>`).join("")}</tr></tbody></table>`).join("");

    const maxRun = Math.max(...V.items.map((r) => r.runs));
    $("#team-training tbody").innerHTML = V.items.map((r, i) =>
      `<tr class="${i < 2 ? "is-top" : ""}"><td>${esc(r.label)}</td><td class="barcell"><span class="bar" style="--w:${(r.runs / maxRun).toFixed(3)}"></span></td>` +
      `<td class="num">+${f2(r.runs)}</td></tr>`).join("");

    $("#team-lineup tbody").innerHTML = V.lineup.map((r) =>
      `<tr><td class="num">${r.slot}</td><td>${codeLink(r.code)}</td><td>${esc(r.type)}</td></tr>`).join("");

    $("#team-strategy tbody").innerHTML = V.strategy.map((s) =>
      `<tr class="${s.key === "standard" ? "is-top" : ""}"><td>${esc(s.label)}</td><td class="num">${f2(s.runs)}</td>` +
      `<td class="num">${s.key === "standard" ? "–" : signed(s.runs - base.runs)}</td></tr>`).join("");

    $("#team-pitchers tbody").innerHTML = V.pitchers.map((p, i) =>
      `<tr class="${i === 0 ? "is-top" : ""}"><td class="num">${i + 1}</td><td>${codeLink(p.code)}</td><td>${esc(p.type)}</td><td class="num">${f2(p.ra9)}</td></tr>`).join("");
  }

  // 화면 탭을 바꾼다.
  function setView(view) {
    state.view = view;
    ["person", "team"].forEach((v) => {
      const tab = $(`#tab-${v}`);
      tab.setAttribute("aria-selected", v === view);
      tab.tabIndex = v === view ? 0 : -1;
      $(`#view-${v}`).hidden = v !== view;
    });
    if (view === "team") refreshTeam();
  }

  // 결과에서 바뀐 값을 찾기 위해 지금 보이는 값을 모은다.
  function snapshot() {
    const m = new Map();
    m.set("#prof-type", ($("#prof-type") || {}).textContent);
    m.set("#target-main .target-name", ($("#target-main .target-name") || {}).textContent);
    document.querySelectorAll("#probs tbody tr").forEach((tr, k) => m.set(`#probs tbody tr:nth-child(${k + 1}) .pval`, tr.querySelector(".pval").textContent));
    document.querySelectorAll("#growth td.pc").forEach((td) => m.set(`#growth td[data-k="${td.dataset.k}"]`, td.textContent));
    return m;
  }

  // 입력을 바꾼 뒤 결과에서 달라진 값만 잠깐 옅은 바탕과 밑줄로 표시한다.
  function withChangeMarks(fn) {
    const before = snapshot();
    fn();
    snapshot().forEach((val, sel) => {
      if (before.get(sel) === val) return;
      const el = document.querySelector(sel);
      if (!el) return;
      el.classList.remove("is-changed");
      void el.offsetWidth;
      el.classList.add("is-changed");
    });
  }

  // 고른 칸의 설문 점수를 바꾸고 목표 시즌 후보를 처음으로 돌린다.
  function setScore(v) {
    const code = state.code[state.group];
    withChangeMarks(() => {
      state.answers[code][RATERS[state.cell.rater][0]][state.cell.item] = v;
      state.target = 0;
      renderPerson();
    });
  }

  // 고른 칸을 옮긴다.
  function moveCell(dRow, dCol) {
    const items = predict(state.code[state.group]).set.items;
    const r = clamp(items.indexOf(state.cell.item) + dRow, 0, items.length - 1);
    state.cell = { item: items[r], rater: clamp(state.cell.rater + dCol, 0, 2) };
    renderPerson();
    const b = document.querySelector(`#survey .cell[data-item="${state.cell.item}"][data-rater="${state.cell.rater}"]`);
    if (b) b.focus();
  }

  // 방향키로 라디오 버튼 묶음 안을 옮기는 표준 동작이다.
  function radioKeys(box, onPick, wrap = true) {
    box.addEventListener("keydown", (e) => {
      if (!["ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown"].includes(e.key)) return;
      const btns = [...box.querySelectorAll('[role="radio"]')];
      const i = btns.indexOf(document.activeElement);
      if (i < 0) return;
      e.preventDefault();
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const next = wrap ? btns[(i + step + btns.length) % btns.length] : btns[clamp(i + step, 0, btns.length - 1)];
      onPick(next);
      const again = box.querySelector(`[role="radio"][aria-checked="true"]`);
      if (again) again.focus();
    });
  }

  // 화면 조작에 따라 상태를 바꾸고 다시 그린다.
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => setView(b.id.replace("tab-", ""))));
  $(".tabs").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    setView(state.view === "person" ? "team" : "person");
    $(`#tab-${state.view}`).focus();
  });

  const pickGroup = (b) => {
    if (!b || !b.dataset.group || b.dataset.group === state.group) return;
    state.group = b.dataset.group;
    state.target = 0;
    state.league = "all";
    state.cell = { item: null, rater: 0 };
    renderPerson();
  };
  $("#group-switch").addEventListener("click", (e) => pickGroup(e.target.closest("button")));
  radioKeys($("#group-switch"), pickGroup);

  const pickSource = (b) => {
    if (!b || !b.dataset.source || b.dataset.source === state.source) return;
    withChangeMarks(() => {
      state.source = b.dataset.source;
      state.target = 0;
      renderPerson();
    });
  };
  $("#source-switch").addEventListener("click", (e) => pickSource(e.target.closest("button")));
  radioKeys($("#source-switch"), pickSource);

  const pickMember = (b) => {
    if (!b || !b.dataset.code) return;
    state.code[state.group] = b.dataset.code;
    state.target = 0;
    renderPerson();
  };
  $("#roster").addEventListener("click", (e) => pickMember(e.target.closest("button")));
  radioKeys($("#roster"), pickMember);

  const pickLeague = (b) => {
    if (!b || !b.dataset.league) return;
    state.league = b.dataset.league;
    state.target = 0;
    renderPerson();
  };
  $("#league-switch").addEventListener("click", (e) => pickLeague(e.target.closest("button")));
  radioKeys($("#league-switch"), pickLeague);
  $("#target-main").addEventListener("click", (e) => {
    const b = e.target.closest("[data-goto-league]");
    if (b) pickLeague({ dataset: { league: b.dataset.gotoLeague } });
  });

  $("#survey").addEventListener("click", (e) => {
    const b = e.target.closest(".cell");
    if (!b) return;
    state.cell = { item: b.dataset.item, rater: Number(b.dataset.rater) };
    renderPerson();
    const again = document.querySelector(`#survey .cell[data-item="${state.cell.item}"][data-rater="${state.cell.rater}"]`);
    if (again) again.focus();
  });
  $("#survey").addEventListener("keydown", (e) => {
    const moves = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
    if (!moves[e.key]) return;
    e.preventDefault();
    moveCell(...moves[e.key]);
  });

  const pickScore = (b) => {
    if (!b || !b.dataset.score) return;
    setScore(Number(b.dataset.score));
    const again = document.querySelector(`#score-btns [data-score="${b.dataset.score}"]`);
    if (again) again.focus();
  };
  $("#score-btns").addEventListener("click", (e) => pickScore(e.target.closest("button")));
  radioKeys($("#score-btns"), pickScore, false);

  // 기록 칸은 숫자만 받고(이닝은 소수점 한 자리), 입력할 때마다 결과를 다시 계산한다.
  $("#statline").addEventListener("input", (e) => {
    const inp = e.target.closest("input[data-rec]");
    if (!inp) return;
    const key = inp.dataset.rec;
    const code = state.code[state.group];
    let v = inp.value.replace(key === "IP" ? /[^0-9.]/g : /[^0-9]/g, "");
    if (key === "IP") v = v.replace(/^(\d*\.?\d?).*$/, "$1");
    if (v !== inp.value) inp.value = v;
    withChangeMarks(() => {
      state.records[code][key] = key === "IP" ? (v || "0") : Math.min(Number(v) || 0, 999);
      state.target = 0;
      renderPerson({ keepInputs: true });
    });
  });

  // 개인 결과 화면에서는 숫자 키 1~5로 고른 칸의 점수를 바꾼다(설문 표나 점수 버튼에 포커스가 있을 때만).
  document.addEventListener("keydown", (e) => {
    if (state.view !== "person" || e.ctrlKey || e.metaKey || e.altKey) return;
    if (!/^[1-5]$/.test(e.key)) return;
    const a = document.activeElement;
    const inSurvey = a && a.closest && a.closest("#survey");
    const inScore = a && a.closest && a.closest("#score-btns");
    if (!inSurvey && !inScore) return;
    e.preventDefault();
    setScore(Number(e.key));
    const b = inSurvey
      ? document.querySelector(`#survey .cell[data-item="${state.cell.item}"][data-rater="${state.cell.rater}"]`)
      : document.querySelector(`#score-btns [data-score="${e.key}"]`);
    if (b) b.focus();
  });

  $("#reset").addEventListener("click", () => {
    state.answers = clone(original);
    state.records = clone(originalRec);
    state.target = 0;
    renderPerson();
  });
  $("#target-alts").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-target]");
    if (!b) return;
    state.target = Number(b.dataset.target);
    renderPerson();
  });

  $("#view-team").addEventListener("click", (e) => {
    const b = e.target.closest("[data-goto]");
    if (!b) return;
    const m = member(b.dataset.goto);
    state.group = m.group;
    state.code[m.group] = m.code;
    state.target = 0;
    state.league = "all";
    renderPerson();
    setView("person");
    const again = document.querySelector(`#roster [data-code="${m.code}"]`);
    if (again) again.focus();
  });

  renderPerson();
  refreshTeam();
})();
