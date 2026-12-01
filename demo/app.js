// 발표 데모 화면으로, 설문 점수를 모델 B 유형 확률, 같은 유형의 닮은 목표 시즌, 발전 방향으로 바꿔 보여 주고 팀 방향 결과를 함께 보여 준다.
// 서버 없이 열리도록 데이터는 data/ 폴더의 window 변수 파일(MODEL_B, DEMO_DATA)에서 읽는다.
(function () {
  "use strict";

  // 데이터, 평가자 이름, 모델 표시 이름, '키울 능력' 기준(백분위 차 0.15)을 둔다.
  const MB = window.MODEL_B;
  const D = window.DEMO_DATA;
  const RATERS = [["self", "자기평가"], ["peer1", "동료 1"], ["peer2", "동료 2"]];
  const MODEL_LABEL = { logit: "로지스틱 회귀", centroid: "유형 중심 거리", mlp_hard: "MLP", mlp_soft: "MLP", mlp_clean: "MLP" };
  // 3볼 카운트 문항은 낮을수록 좋아서 발전 방향에서는 뒤집어 '3볼 카운트 줄이기'로 부른다.
  const GOOD_LABEL = { s_count: "3볼 카운트 줄이기" };
  const GROW_MIN = 0.15;
  // 백분위 차이가 5 미만이면 목표만큼 하는 것으로 본다.
  const SAME_MAX = 0.05;
  // 팀 유형 번호의 해석이며 scripts/sim/team_map.py 결과(docs/simulator.md)에서 옮겼다.
  const TEAM_TYPE = ["선구·장타 쪽", "적극·단타 쪽"];

  // 자주 쓰는 작은 도구 함수(요소 찾기, HTML 이스케이프, 백분율, 깊은 복사)다.
  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v) => Math.round(v * 100);
  const clone = (o) => JSON.parse(JSON.stringify(o));

  // 마지막 글자의 받침 여부로 조사를 고르며, 숫자는 한국어 읽기(영, 일, 이, ...)의 받침을 따른다.
  const DIGIT_FINAL = [true, true, false, true, false, false, true, true, true, false];
  function josa(word, withFinal, withoutFinal) {
    const ch = String(word).trim().replace(/\([^)]*\)$/, "").trim().slice(-1);
    let has;
    if (/[0-9]/.test(ch)) has = DIGIT_FINAL[Number(ch)];
    else {
      const c = ch.charCodeAt(0);
      has = c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 !== 0;
    }
    return word + (has ? withFinal : withoutFinal);
  }

  // 백분위를 기록 사이트 관례의 파랑(낮음), 흰색(중간), 빨강(높음) 연속 색으로 바꾼다.
  const LOW = [86, 132, 214], MID = [247, 247, 248], HIGH = [222, 98, 86];
  function pcColor(p) {
    const t = Math.max(0, Math.min(1, p));
    const [a, b, u] = t < 0.5 ? [LOW, MID, t / 0.5] : [MID, HIGH, (t - 0.5) / 0.5];
    const c = a.map((v, i) => Math.round(v + (b[i] - v) * u));
    return `rgb(${c.join(",")})`;
  }

  // 성향 문항은 좋고 나쁨이 없으므로 흰색에서 회색으로만 진해지는 중립 색을 쓴다.
  const GREY = [170, 177, 187];
  function neutralColor(p) {
    const t = Math.max(0, Math.min(1, p));
    return `rgb(${MID.map((v, i) => Math.round(v + (GREY[i] - v) * t)).join(",")})`;
  }
  // 문항의 방향에 맞춰 칸 색을 고르며, 낮을수록 좋은 문항은 뒤집어 칠한다.
  function itemColor(item, p) {
    const b = D.items[item].better;
    if (b === 0) return neutralColor(p);
    return pcColor(b === -1 ? 1 - p : p);
  }

  // 설문 점수를 5등분 구간의 가운데 백분위로 읽는다(1점 0.1, 3점 0.5, 5점 0.9).
  const toPct = (score) => (score - 0.5) / 5;

  // 처음 응답을 보관해 두고, 화면 상태(화면, 타자/투수, 부원, 고른 칸, 리그, 목표 후보)를 한곳에 둔다.
  const original = {};
  D.roster.forEach((m) => { original[m.code] = clone(m.raters); });

  const state = {
    view: "person",
    group: "hitter",
    code: { hitter: firstCode("hitter"), pitcher: firstCode("pitcher") },
    cell: { item: null, rater: 0 },
    league: "all",
    target: 0,
    answers: clone(original),
  };

  // 그룹의 첫 부원과 부원 정보를 찾는다.
  function firstCode(group) {
    const m = D.roster.find((r) => r.group === group);
    return m ? m.code : null;
  }
  function member(code) { return D.roster.find((r) => r.code === code); }
  const edited = (code) => JSON.stringify(state.answers[code]) !== JSON.stringify(original[code]);

  // 응답에 있는 문항으로 쓸 수 있는 가장 넓은 문항 묶음을 고른다(model_b.py predict와 같은 규칙).
  function pickSet(group, items) {
    const sets = Object.values(MB.sets).filter((s) => s.group === group && s.items.every((i) => items.includes(i)));
    sets.sort((a, b) => b.items.length - a.items.length);
    return sets[0];
  }

  // 문항 묶음의 계산 방식(선형, 중심 거리, MLP)대로 로짓을 낸다.
  function logits(set, x) {
    if (set.kind === "linear") {
      return set.W.map((w, k) => w.reduce((acc, wi, i) => acc + wi * x[i], set.b[k]));
    }
    if (set.kind === "centroid") {
      return set.C.map((c) => -c.reduce((acc, ci, i) => acc + (x[i] - ci) ** 2, 0));
    }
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
  function meanScores(code) {
    const raters = state.answers[code];
    const mean = {};
    Object.keys(raters.self).forEach((i) => {
      mean[i] = RATERS.reduce((acc, [r]) => acc + raters[r][i], 0) / RATERS.length;
    });
    return mean;
  }

  // 평균 점수를 온도로 나눈 로짓의 소프트맥스로 유형 확률과 확률 순서를 낸다.
  function predict(code) {
    const m = member(code);
    const mean = meanScores(code);
    const set = pickSet(m.group, Object.keys(mean));
    const x = set.items.map((i) => mean[i]);
    const prob = softmax(logits(set, x).map((v) => v / set.temperature));
    const order = prob.map((p, k) => [p, k]).sort((a, b) => b[0] - a[0]);
    return { set, mean, prob, order, top: order[0][1] };
  }

  // 처음 응답으로 판정한 결과다.
  function predictOriginal(code) {
    const saved = state.answers[code];
    state.answers[code] = original[code];
    const p = predict(code);
    state.answers[code] = saved;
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

  const typeName = (group, k) => D.types[group][k].name;

  // 부원 선택 줄을 그리며, 고친 부원에는 별표를 붙인다.
  function renderRoster() {
    const list = D.roster.filter((m) => m.group === state.group);
    const cur = state.code[state.group];
    $("#roster").innerHTML = list.map((m) => {
      const on = m.code === cur;
      const ed = edited(m.code);
      return `<button type="button" role="radio" data-code="${m.code}" aria-checked="${on}" tabindex="${on ? 0 : -1}"` +
        ` class="${ed ? "is-edited" : ""}" aria-label="${m.code}${ed ? ", 점수 고침" : ""}">${m.code}</button>`;
    }).join("");
    $("#reset").disabled = !D.roster.some((m) => edited(m.code));
    document.querySelectorAll("#group-switch button").forEach((b) => {
      const on = b.dataset.group === state.group;
      b.setAttribute("aria-checked", on);
      b.tabIndex = on ? 0 : -1;
    });
  }

  // 문항 × 세 평가자 점수표와 평균, 고른 칸의 수정 줄을 그린다.
  function renderSurvey(pred) {
    const code = state.code[state.group];
    const m = member(code);
    $("#survey-title").innerHTML = `${code} 설문 <span class="tag-example">${edited(code) ? "예시 응답, 고침" : "예시 응답"}</span>`;
    $("#member-role").textContent = `예시 설정: ${m.role}`;
    const items = pred.set.items;
    if (!items.includes(state.cell.item)) state.cell.item = items[0];
    const raters = state.answers[code];

    $("#survey tbody").innerHTML = items.map((item) => {
      const meta = D.items[item];
      const cells = RATERS.map(([r, rl], ri) => {
        const v = raters[r][item];
        const on = state.cell.item === item && state.cell.rater === ri;
        return `<td><button type="button" class="cell" data-item="${item}" data-rater="${ri}" aria-pressed="${on}" tabindex="${on ? 0 : -1}"` +
          ` aria-label="${esc(meta.label)} ${rl} ${v}점" style="--pc:${itemColor(item, toPct(v))}">${v}</button></td>`;
      }).join("");
      const avg = pred.mean[item];
      const rowOn = state.cell.item === item ? "is-row" : "";
      return `<tr class="${rowOn}"><td>${esc(meta.label)}</td>${cells}` +
        `<td class="num avg" style="background:${itemColor(item, toPct(avg))}">${avg.toFixed(1)}</td></tr>`;
    }).join("");

    const item = state.cell.item;
    const meta = D.items[item];
    const [rKey, rLabel] = RATERS[state.cell.rater];
    const cur = raters[rKey][item];
    $("#editor-head").innerHTML = `<b>${esc(meta.label)}</b>, ${rLabel} 점수 고치기`;
    $("#score-btns").innerHTML = [1, 2, 3, 4, 5].map((v) =>
      `<button type="button" role="radio" data-score="${v}" aria-checked="${v === cur}" tabindex="${v === cur ? 0 : -1}" aria-label="${v}점">${v}</button>`).join("");
    $("#hint").textContent = state.group === "hitter"
      ? "칸을 누르고 1~5나 숫자 키로 고친다. 초구 공략과 공을 오래 봄은 좋고 나쁨이 없는 성향이라 회색으로 칠한다."
      : "칸을 누르고 1~5나 숫자 키로 고친다. 3볼 카운트에 몰림은 낮을수록 좋아서 적게 몰릴수록 빨강으로 칠한다.";
    $("#anchors").innerHTML = ["1", "3", "5"].map((k) =>
      `<li class="${Number(k) === cur ? "is-on" : ""}"><b>${k}점</b><span>${esc(meta.anchor[k])}</span></li>`).join("");
  }

  // 결과 문장과 유형 확률표를 그리며, 1위가 50% 미만이면 두 유형 사이에 있다고 쓴다.
  function renderType(pred) {
    const g = state.group;
    const code = state.code[g];
    const [p1, k1] = pred.order[0];
    const [p2, k2] = pred.order[1];
    const n1 = typeName(g, k1), n2 = typeName(g, k2);
    if (p1 >= 0.5) {
      $("#type-title").innerHTML = `${code}의 유형은 <b>${esc(n1)}</b>에 가깝다`;
      $("#type-desc").textContent = `${josa(n1, "은", "는")} ${D.types[g][k1].desc}.`;
    } else if (p2 < 0.6 * p1) {
      // 2위가 1위보다 한참 낮으면 두 유형 사이라고 하지 않고, 1위가 가장 크지만 확실하지 않다고 쓴다.
      $("#type-title").innerHTML = `${josa(code, "은", "는")} <b>${esc(n1)}</b> 쪽이 <span class="nw">가장 크지만(${pct(p1)}%)</span> 확실하지 않다`;
      $("#type-desc").textContent = `${josa(n1, "은", "는")} ${D.types[g][k1].desc}.`;
    } else {
      const wa = josa(n1, "과", "와").slice(n1.length);
      $("#type-title").innerHTML = `${josa(code, "은", "는")} <b>${esc(n1)}</b><span class="nw">(${pct(p1)}%)${wa}</span> <b>${esc(n2)}</b><span class="nw">(${pct(p2)}%)</span> 사이에 있다`;
      $("#type-desc").textContent = `${josa(n1, "은", "는")} ${D.types[g][k1].desc}.`;
    }

    const s = pred.set;
    const model = MODEL_LABEL[s.model_name] || s.model_name;
    const acc = s.accuracy_mid3 != null ? `판정 정확도 <b>${pct(s.accuracy_mid3)}%</b>(${model}, 평가자 3명 기준). ` : "";
    $("#premise").innerHTML = `${acc}설문 점수가 프로 리그 백분위와 맞는다는 전제의 결과다.`;

    const arrow = `<svg viewBox="0 0 26 14" aria-hidden="true"><path d="M1 7h21M17 2l6 5-6 5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>`;
    $("#flow").innerHTML = `<span>평균 ${s.items.length}문항</span>${arrow}<b>설문 연결 모델</b>${arrow}<span>유형 확률</span>`;

    const body = $("#probs tbody");
    if (body.children.length !== pred.prob.length || body.dataset.group !== g) {
      body.dataset.group = g;
      body.innerHTML = pred.prob.map((_, k) =>
        `<tr><td class="pname">${esc(typeName(g, k))}</td><td><span class="track"><span class="fill"></span></span></td><td class="pval"></td></tr>`).join("");
    }
    // 점수를 고친 부원은 처음 응답의 결과를 확률표 아래에 남겨 무엇에서 바뀌었는지 보이게 한다.
    const was = $("#was");
    if (edited(code)) {
      const op = predictOriginal(code);
      was.textContent = `처음 응답의 결과: ${typeName(g, op.top)} ${pct(op.prob[op.top])}%`;
    } else {
      was.textContent = "";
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
    document.querySelectorAll("#league-switch button").forEach((b) => {
      const on = b.dataset.league === state.league;
      b.setAttribute("aria-checked", on);
      b.tabIndex = on ? 0 : -1;
    });
    if (!cands.length) {
      box.innerHTML = `<p class="empty">${state.league}에는 ${esc(typeName(g, pred.top))}의 목표 시즌 후보가 없다.` +
        `<button type="button" class="link-btn" data-goto-league="all">전체 리그에서 찾기</button></p>`;
      alts.innerHTML = "";
      return null;
    }
    if (state.target >= cands.length) state.target = 0;
    const c = cands[state.target].row;
    box.innerHTML =
      `<p class="target-name">${esc(c.name)}</p>` +
      `<p class="target-meta">${esc(c.team)}, ${c.league} ${c.season}, ${esc(typeName(g, c.type))}</p>` +
      `<p class="target-rank">같은 유형 안 <b>상위 ${topShare(c.perf_pct)}%</b>, 그 시즌 리그 전체 상위 ${topShare(c.league_pct)}%</p>` +
      statTable(g, c.stats);
    const others = cands.map((x, i) => (i === state.target ? "" :
      `<button type="button" data-target="${i}">${esc(x.row.name)} ${x.row.season}</button>`)).join("");
    alts.innerHTML = others ? `<span>다른 후보</span>${others}` : "";
    return c;
  }

  // 목록의 마지막 낱말에 조사를 붙여 굵은 글씨로 잇는다.
  function joinBold(labels, a, b) {
    const parts = labels.slice();
    const last = parts.pop();
    return [...parts.map((t) => `<b>${esc(t)}</b>`), `<b>${esc(last)}</b>${josa(last, a, b).slice(last.length)}`].join(", ");
  }

  // 목표 시즌과 비교한 발전 방향 문장과 문항별 나 대 목표 표를 그린다.
  function renderGrowth(pred, target) {
    const g = state.group;
    const body = $("#growth tbody");
    const sum = $("#growth-summary");
    if (!target) {
      body.innerHTML = "";
      sum.textContent = "목표 시즌을 고르면 문항별 차이가 보인다.";
      $("#growth-note").textContent = "";
      return;
    }
    const rows = growthRows(g, pred.mean, target);
    const ability = rows.filter((r) => !r.style);
    // 5점(백분위 90)이면 설문으로는 더 올릴 수 없으므로 키울 능력에서 빼고 '설문 최고점'으로 둔다.
    const ceil = (r) => r.me >= toPct(5) - 1e-9 && r.gap >= SAME_MAX;
    const grow = ability.filter((r) => r.gap >= GROW_MIN && !ceil(r)).sort((a, b) => b.gap - a.gap).slice(0, 3);
    const strong = ability.filter((r) => r.gap < SAME_MAX);
    const growSet = new Set(grow.map((r) => r.item));

    let text;
    if (grow.length) {
      const raise = grow.filter((r) => r.item !== "s_count").map((r) => r.meta.label);
      const lower = grow.some((r) => r.item === "s_count");
      const parts = [];
      if (raise.length) parts.push(`${joinBold(raise, "을", "를")} 키${lower ? "우고" : "울"}`);
      if (lower) parts.push(`<b>3볼 카운트</b>를 줄일`);
      text = `${esc(target.name)}의 ${target.season} 시즌과 비교하면 ${parts.join(" ")} 필요가 있다.`;
      if (pred.order[0][0] < 0.5) text = `${esc(typeName(g, pred.top))} 기준으로 ${text}`;
    } else if (strong.length === ability.length) {
      text = `${esc(target.name)}의 ${target.season} 시즌과 비교하면 능력 문항이 모두 목표만큼이다. 리그를 바꾸거나 다른 후보와도 비교해 본다.`;
      strong.length = 0;
    } else {
      const big = ability.slice().sort((a, b) => b.gap - a.gap)[0];
      text = `목표 시즌과 능력 문항의 차이가 크지 않다. 차이가 가장 큰 것은 <b>${esc(big.label)}</b>${josa(big.label, "이다", "다").slice(big.label.length)}.`;
    }
    if (strong.length) {
      const names = strong.map((r) => r.label);
      const last = names[names.length - 1];
      text += ` ${names.slice(0, -1).map(esc).concat(esc(josa(last, "은", "는"))).join(", ")} 이미 목표만큼 한다.`;
    }
    sum.innerHTML = text;

    const ordered = [...ability, ...rows.filter((r) => r.style)];
    body.innerHTML = ordered.map((r) => {
      let verdict = "조금 낮음";
      if (r.style) verdict = "성향, 비교만";
      else if (growSet.has(r.item)) verdict = "키울 능력";
      else if (ceil(r)) verdict = "설문 최고점";
      else if (r.gap <= 0) verdict = "목표 이상";
      else if (r.gap < SAME_MAX) verdict = "목표만큼";
      return `<tr class="${growSet.has(r.item) ? "is-grow" : ""}"><td>${esc(r.label)}</td>` +
        `<td class="num pc" data-k="${r.item}-me" style="--pc:${r.style ? neutralColor(r.me) : pcColor(r.me)}">${pct(r.me)}</td>` +
        `<td class="num pc" data-k="${r.item}-tg" style="--pc:${r.style ? neutralColor(r.tg) : pcColor(r.tg)}">${pct(r.tg)}</td><td>${verdict}</td></tr>`;
    }).join("");
    $("#growth-note").textContent = g === "hitter"
      ? "숫자는 리그 안 백분위(50이 중간)이고, 설문 1점은 10, 5점은 90으로 읽는다."
      : "숫자는 리그 안 백분위(50이 중간)다. 3볼 카운트 줄이기는 3볼에 덜 몰릴수록 높다.";
  }

  // 개인 결과 화면 전체를 현재 상태로 다시 그린다.
  function renderPerson() {
    const code = state.code[state.group];
    const pred = predict(code);
    renderRoster();
    renderSurvey(pred);
    renderType(pred);
    const target = renderTarget(pred, candidates(state.group, pred.top, pred.mean));
    renderGrowth(pred, target);
  }

  // 팀 표의 부원 코드는 누르면 그 부원의 개인 결과로 가는 링크다.
  const codeLink = (code) => `<button type="button" class="code-link" data-goto="${code}">${code}</button>`;

  // 팀 방향 화면은 예시 설문 전체로 미리 계산한 값이라 한 번만 그린다.
  function renderTeam() {
    const T = D.team;
    // 반올림이 80% 기준을 넘어 보이게 하는 값은 소수 첫째 자리까지 적는다.
    const P = (v) => (v < 0.8 ? Math.floor(v * 100) : pct(v)) + "%";
    const f2 = (v) => v.toFixed(2);
    $("#team-note").textContent =
      `예시 설문 전체로 미리 계산했고 개인 결과의 수정은 반영되지 않는다. 설문 점수가 프로 백분위와 맞고 학교 수준 가정(볼넷 1.5배 등)이 맞다는 전제다.`;
    $("#team-keep").textContent =
      `유지율은 응답을 하나씩 −1, 0, +1점 흔든 설문 ${T.reps}개에서 같은 결론이 나온 비율이다. 80% 이상이면 방향, 낮으면 참고다.`;

    const keep3 = T.player_top3.map((r) => pct(r.keep));
    $("#team-title").textContent = `예시 야구부는 두 프로 팀 유형 중 ${TEAM_TYPE[T.team_type.index]}에 가깝고(${T.team_type.prob.toFixed(2)}), ${T.item_effect[0].label}과 ${josa(T.item_effect[1].label, "을", "를")} 먼저 훈련한다`;
    // 부원들의 유형 확률을 평균한 비율이 팀 유형 판정의 입력이므로, 그 비율과 판정 이유를 함께 보여 준다.
    const prof = T.team_type.profile;
    $("#team-comp").innerHTML = [["hitter", "h", "타자"], ["pitcher", "p", "투수"]].map(([g, key, lab]) =>
      `<p><b>${lab}</b> ${D.types[g].map((t, k) => `<span>${esc(t.name)} ${pct(prof[key + k])}%</span>`).join(", ")}</p>`).join("");
    $("#team-why").innerHTML = `<b>팀 유형을 정한 근거</b> 타자 비율만 보면 적극·단타 쪽이지만, 투수 비율(삼진형 에이스가 많고 볼넷 많은 선발이 적음)이 선구·장타 쪽과 닮았다. 부족한 유형은 선구형이다.`;
    const top2 = T.item_effect.slice(0, 2).map((r) => r.label).join(", ");
    const small = T.strategy.find((s) => s.key === "small");
    const base = T.strategy.find((s) => s.key === "standard");
    const rows = [
      [`팀 유형: 두 프로 팀 유형 중 ${TEAM_TYPE[T.team_type.index]}`, T.team_type.keep],
      ["선발 타자 9명(추천 타순 표)", T.keep_starters],
      [`${josa(small.label, "은", "는")} 기본보다 득점이 적다`, T.keep_small_worse],
      [`먼저 훈련할 능력은 ${top2}`, T.keep_item_top2],
      [`1선발은 ${T.pitchers[0].code}`, T.keep_ace],
      ["기본 작전이 강공보다 낫다", T.keep_best_strategy],
      [`투수진이 함께 키울 능력은 ${T.pitcher_focus}`, T.keep_pitcher_focus],
      ["1~4번 타순의 구성", T.keep_top4],
      [`부원별 훈련 상위 3개: ${T.player_top3.map((r) => `${r.code} ${r.label}`).join(", ")}`, null, `${Math.min(...keep3)}~${Math.max(...keep3)}%`],
    ].map(([t, k, text]) => ({ t, k, text, dir: k != null && k >= 0.8 }));
    rows.sort((a, b) => (b.dir - a.dir));
    $("#team-summary tbody").innerHTML = rows.map((r) =>
      `<tr class="${r.dir ? "is-dir" : "is-ref"}"><td>${esc(r.t)}</td><td class="num keep">${r.text || P(r.k)}</td><td>${r.dir ? "방향" : "참고"}</td></tr>`).join("");

    const maxRun = Math.max(...T.item_effect.map((r) => r.runs));
    $("#team-training tbody").innerHTML = T.item_effect.map((r, i) =>
      `<tr class="${i < 2 ? "is-top" : ""}"><td>${esc(r.label)}</td><td class="barcell"><span class="bar" style="--w:${(r.runs / maxRun).toFixed(3)}"></span></td>` +
      `<td class="num">+${f2(r.runs)}</td></tr>`).join("");

    $("#team-lineup tbody").innerHTML = T.lineup.map((r) =>
      `<tr><td class="num">${r.slot}</td><td>${codeLink(r.code)}</td><td>${esc(r.type)}</td></tr>`).join("");
    $("#lineup-note").textContent =
      `9이닝 기대 득점 ${f2(T.lineup_runs)}점(학교 수준 가정). 선발 9명은 유지율 ${P(T.keep_starters)}로 방향, 1~4번의 구성은 ${P(T.keep_top4)}로 참고다.`;

    $("#team-strategy tbody").innerHTML = T.strategy.map((s) =>
      `<tr class="${s.key === "standard" ? "is-top" : ""}"><td>${esc(s.label)}</td><td class="num">${f2(s.runs)}</td>` +
      `<td class="num">${s.key === "standard" ? "기준" : (s.runs - base.runs).toFixed(2).replace("-", "−")}</td></tr>`).join("");

    $("#team-pitchers tbody").innerHTML = T.pitchers.map((p, i) =>
      `<tr class="${i === 0 ? "is-top" : ""}"><td>${i + 1}</td><td>${codeLink(p.code)}</td><td>${esc(p.type)}</td><td class="num">${f2(p.ra9)}</td></tr>`).join("");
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
  }

  // 결과에서 바뀐 값을 찾기 위해 지금 보이는 값을 모은다.
  function snapshot() {
    const m = new Map();
    m.set("#type-title b", ($("#type-title b") || {}).textContent);
    m.set("#target-main .target-name", ($("#target-main .target-name") || {}).textContent);
    document.querySelectorAll("#probs tbody tr").forEach((tr, k) => m.set(`#probs tbody tr:nth-child(${k + 1}) .pval`, tr.querySelector(".pval").textContent));
    document.querySelectorAll("#growth td.pc").forEach((td) => m.set(`#growth td[data-k="${td.dataset.k}"]`, td.textContent));
    return m;
  }

  // 점수를 바꾼 뒤 결과에서 달라진 값만 잠깐 옅은 바탕과 밑줄로 표시해, 무엇이 바뀌었는지 보이게 한다.
  function setScore(v) {
    const code = state.code[state.group];
    const before = snapshot();
    state.answers[code][RATERS[state.cell.rater][0]][state.cell.item] = v;
    state.target = 0;
    renderPerson();
    const after = snapshot();
    after.forEach((val, sel) => {
      if (before.get(sel) === val) return;
      const el = document.querySelector(sel);
      if (!el) return;
      el.classList.remove("is-changed");
      void el.offsetWidth;
      el.classList.add("is-changed");
    });
  }

  // 고른 칸을 옮긴다.
  function moveCell(dRow, dCol) {
    const items = predict(state.code[state.group]).set.items;
    const r = Math.max(0, Math.min(items.length - 1, items.indexOf(state.cell.item) + dRow));
    state.cell = { item: items[r], rater: Math.max(0, Math.min(2, state.cell.rater + dCol)) };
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
      const next = wrap ? btns[(i + step + btns.length) % btns.length] : btns[Math.max(0, Math.min(btns.length - 1, i + step))];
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
    if (b) pickLeague(b.dataset.gotoLeague ? { dataset: { league: b.dataset.gotoLeague } } : null);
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

  // 개인 결과 화면에서는 숫자 키 1~5로 고른 칸의 점수를 바꾼다.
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
  renderTeam();
})();
