// 발표 데모 화면으로, 설문 점수를 모델 B 유형 확률, 같은 유형의 닮은 목표 시즌, 발전 방향으로 바꿔 보여 준다.
// 서버 없이 열리도록 데이터는 data/ 폴더의 window 변수 파일(MODEL_B, DEMO_DATA)에서 읽는다.
(function () {
  "use strict";

  // 데이터, 평가자 이름, 모델 표시 이름, '키울' 표시 기준(백분위 차 0.15)을 둔다.
  const MB = window.MODEL_B;
  const D = window.DEMO_DATA;
  const RATERS = [["self", "자기평가"], ["peer1", "동료 1"], ["peer2", "동료 2"]];
  const MODEL_LABEL = { logit: "로지스틱 회귀", centroid: "유형 중심 거리", mlp_hard: "MLP", mlp_soft: "MLP", mlp_clean: "MLP" };
  // 3볼 카운트 문항은 낮을수록 좋아서 발전 방향에서는 뒤집어 '3볼 줄이기'로 부른다.
  const GOOD_LABEL = { s_count: "3볼 줄이기" };
  const GROW_MIN = 0.15;

  // 자주 쓰는 작은 도구 함수(요소 찾기, HTML 이스케이프, 백분율, 깊은 복사)다.
  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v) => Math.round(v * 100);
  const clone = (o) => JSON.parse(JSON.stringify(o));
  // 마지막 글자의 받침 여부로 한국어 조사를 고르며, 한글이 아니면 받침 없는 쪽으로 본다.
  function josa(word, withFinal, withoutFinal) {
    const c = String(word).trim().slice(-1).charCodeAt(0);
    const has = c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 !== 0;
    return word + (has ? withFinal : withoutFinal);
  }

  // 처음 응답을 보관해 두고, 화면 상태(타자/투수, 부원, 평가자, 리그, 목표 후보)를 한곳에 둔다.
  const original = {};
  D.roster.forEach((m) => { original[m.code] = clone(m.raters); });

  const state = {
    group: "hitter",
    code: { hitter: firstCode("hitter"), pitcher: firstCode("pitcher") },
    rater: 0,
    league: "all",
    target: 0,
    focusItem: null,
    answers: clone(original),
  };

  // 그룹의 첫 부원과 부원 정보를 찾는다.
  function firstCode(group) {
    const m = D.roster.find((r) => r.group === group);
    return m ? m.code : null;
  }
  function member(code) { return D.roster.find((r) => r.code === code); }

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
    const items = Object.keys(raters.self);
    const mean = {};
    items.forEach((i) => {
      const vals = RATERS.map(([r]) => raters[r][i]);
      mean[i] = vals.reduce((a, b) => a + b, 0) / vals.length;
    });
    return mean;
  }

  // 평균 점수를 온도로 나눈 로짓의 소프트맥스로 유형 확률과 가장 높은 유형을 낸다.
  function predict(code) {
    const m = member(code);
    const mean = meanScores(code);
    const set = pickSet(m.group, Object.keys(mean));
    const x = set.items.map((i) => mean[i]);
    const prob = softmax(logits(set, x).map((v) => v / set.temperature));
    let top = 0;
    prob.forEach((p, k) => { if (p > prob[top]) top = k; });
    return { set, mean, prob, top };
  }

  // 설문 점수를 5등분 구간의 가운데 백분위로 읽는다(1점 0.1, 3점 0.5, 5점 0.9).
  const toPct = (score) => (score - 0.5) / 5;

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
    const items = D.pool[group].items;
    return items.map((item, i) => {
      const meta = D.items[item];
      let me = toPct(mean[item]);
      let tg = target.s[i];
      if (meta.better === -1) { me = 1 - me; tg = 1 - tg; }
      return { item, meta, label: GOOD_LABEL[item] || meta.label, me, tg, gap: tg - me, style: meta.better === 0 };
    });
  }

  // 유형 색과 이름을 꺼낸다.
  const typeColor = (k) => `var(--t${k})`;
  const typeName = (group, k) => D.types[group][k].name;

  // 예시 부원 목록을 그리며, 점 색은 지금 응답으로 판정한 유형이다.
  function renderRoster() {
    const box = $("#roster");
    const list = D.roster.filter((m) => m.group === state.group);
    box.innerHTML = list.map((m) => {
      const p = predict(m.code);
      const checked = m.code === state.code[state.group] ? "checked" : "";
      return `<label title="${esc(typeName(state.group, p.top))}"><input type="radio" name="member" value="${m.code}" ${checked}>` +
        `<span style="--dot:${typeColor(p.top)}">${m.code}</span></label>`;
    }).join("");
  }

  // 선택한 평가자의 문항별 1~5점 버튼과 세 명의 점수, 평균을 그린다.
  function renderSurvey(pred) {
    const code = state.code[state.group];
    const m = member(code);
    $("#member-note").innerHTML = `<b>부원 ${code}</b> · 예시 설정: ${esc(m.role)}`;

    $("#rater-tabs").innerHTML = RATERS.map(([, label], i) =>
      `<button type="button" role="tab" aria-selected="${i === state.rater}" tabindex="${i === state.rater ? 0 : -1}" data-rater="${i}">${label}</button>`).join("");
    $("#score-col").textContent = RATERS[state.rater][1] + " 점수";

    const rKey = RATERS[state.rater][0];
    const raters = state.answers[code];
    const items = pred.set.items;
    $("#survey").classList.toggle("is-short", items.length <= 4);
    $("#survey tbody").innerHTML = items.map((item) => {
      const meta = D.items[item];
      const cur = raters[rKey][item];
      const buttons = [1, 2, 3, 4, 5].map((v) =>
        `<label><input type="radio" name="sc-${item}" value="${v}" data-item="${item}" ${v === cur ? "checked" : ""} aria-label="${esc(meta.label)} ${v}점"><span>${v}</span></label>`).join("");
      const others = RATERS.map(([r], i) => (i === state.rater ? `<b>${raters[r][item]}</b>` : raters[r][item])).join(" · ");
      const focus = state.focusItem === item ? "is-focus" : "";
      return `<tr class="${focus}" data-item="${item}"><td class="item">${esc(meta.label)}</td>` +
        `<td><div class="score" role="radiogroup" aria-label="${esc(meta.label)}">${buttons}</div></td>` +
        `<td class="num others">${others}</td><td class="num avg">${pred.mean[item].toFixed(1)}</td></tr>`;
    }).join("");

    const changed = JSON.stringify(state.answers[code]) !== JSON.stringify(original[code]);
    $("#reset").disabled = !changed;
    renderAnchor();
  }

  // 고른 문항의 점수별 행동 기준을 보여 준다.
  function renderAnchor() {
    const item = state.focusItem;
    const el = $("#anchor");
    if (!item || !D.items[item]) {
      el.innerHTML = "문항에 마우스를 올리거나 점수를 고르면 점수별 행동 기준이 보인다. 점수는 상대 팀 선수들과 비교한 위치다.";
      return;
    }
    const a = D.items[item].anchor;
    el.innerHTML = `<b>${esc(D.items[item].label)}</b> · 1점 ${esc(a["1"])} / 3점 ${esc(a["3"])} / 5점 ${esc(a["5"])}`;
  }

  // 유형 문장과 유형별 확률 막대를 그리며, 가장 높은 확률이 50% 미만이면 두 유형 사이라고 적는다.
  function renderType(pred) {
    const g = state.group;
    const code = state.code[g];
    const t = D.types[g][pred.top];
    const order = pred.prob.map((p, k) => [p, k]).sort((a, b) => b[0] - a[0]);
    const second = order[1];
    $("#type-title").innerHTML = `${code}의 유형은 <span class="tname" style="--tc:${typeColor(pred.top)}">${esc(t.name)}</span>에 가깝다`;
    let desc = t.desc + ".";
    if (order[0][0] < 0.5) {
      desc = `${t.name}(${pct(order[0][0])}%)과 ${typeName(g, second[1])}(${pct(second[0])}%) 사이에 있다. ${josa(t.name, "은", "는")} ${t.desc}.`;
    }
    $("#type-desc").textContent = desc;

    const list = $("#probs");
    if (list.children.length !== pred.prob.length) {
      list.innerHTML = pred.prob.map((_, k) =>
        `<li style="--tc:${typeColor(k)}"><span class="pname">${esc(typeName(g, k))}</span>` +
        `<span class="track"><span class="fill"></span></span><span class="pval"></span></li>`).join("");
    }
    [...list.children].forEach((li, k) => {
      li.classList.toggle("is-top", k === pred.top);
      li.querySelector(".pname").textContent = typeName(g, k);
      li.querySelector(".fill").style.setProperty("--p", pred.prob[k].toFixed(4));
      li.querySelector(".pval").textContent = pct(pred.prob[k]) + "%";
      li.setAttribute("aria-label", `${typeName(g, k)} ${pct(pred.prob[k])}%`);
    });
  }

  // 목표 시즌의 기록 요약을 타자와 투수에 맞게 만든다.
  function statList(group, st) {
    const f3 = (v) => v.toFixed(3).replace(/^0/, "");
    const p1 = (v) => (v * 100).toFixed(1) + "%";
    const items = group === "hitter"
      ? [["타율", f3(st.AVG)], ["출루율", f3(st.OBP)], ["장타율", f3(st.SLG)], ["홈런", st.HR],
        ["타석", st.PA], ["도루", st.SB], ["삼진율", p1(st["K%"])], ["볼넷율", p1(st["BB%"])]]
      : [["경기", st.G], ["선발", st.GS], ["이닝", st.IP], ["피홈런", st.HR],
        ["상대 타자", st.TBF], ["삼진율", p1(st["K%"])], ["볼넷율", p1(st["BB%"])], ["이닝/경기", (st.IP / st.G).toFixed(1)]];
    return `<dl class="stats">${items.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
  }

  // 백분위를 '상위 몇 %'로 바꾼다.
  function topShare(p) { return Math.max(1, Math.round((1 - p) * 100)); }

  // 닮은 목표 시즌 카드와 다른 후보 버튼을 그린다.
  function renderTarget(pred, cands) {
    const g = state.group;
    const box = $("#target-main");
    const alts = $("#target-alts");
    box.style.setProperty("--tc", typeColor(pred.top));
    if (!cands.length) {
      box.innerHTML = `<p class="empty">이 리그에는 ${esc(typeName(g, pred.top))}의 목표 시즌 후보가 없다. 리그를 '전체'로 바꾼다.</p>`;
      alts.innerHTML = "";
      return null;
    }
    if (state.target >= cands.length) state.target = 0;
    const c = cands[state.target].row;
    box.innerHTML =
      `<p class="target-name">${esc(c.name)}</p>` +
      `<p class="target-meta">${esc(c.team)} · ${c.league} ${c.season} · ${esc(typeName(g, c.type))}</p>` +
      `<p class="target-rank"><span>같은 유형 안 <b>상위 ${topShare(c.perf_pct)}%</b></span> · <span>그 시즌 리그 전체 상위 ${topShare(c.league_pct)}%</span></p>` +
      statList(g, c.stats);
    const others = cands.map((x, i) => (i === state.target ? "" :
      `<li><button type="button" data-target="${i}">${esc(x.row.name)} ${x.row.season}</button></li>`)).join("");
    alts.innerHTML = others ? `<span>다른 후보</span><ul>${others}</ul>` : "";
    return c;
  }

  // 목표 시즌과 비교한 발전 방향 문장과 문항별 막대를 그린다.
  function renderGrowth(pred, target) {
    const g = state.group;
    const box = $("#bars");
    const sum = $("#growth-summary");
    document.querySelector(".growth").style.setProperty("--tc", typeColor(pred.top));
    if (!target) {
      box.innerHTML = "";
      box.dataset.key = "";
      sum.textContent = "목표 시즌이 정해지면 문항별 차이가 보인다.";
      return;
    }
    const rows = growthRows(g, pred.mean, target);
    const ability = rows.filter((r) => !r.style);
    const grow = ability.filter((r) => r.gap >= GROW_MIN).sort((a, b) => b.gap - a.gap).slice(0, 3);
    const strong = ability.filter((r) => r.gap <= 0);
    const growSet = new Set(grow.map((r) => r.item));

    // 목록의 마지막 낱말에 조사를 붙여 문장으로 잇는다.
    const joinWith = (list, bold, a, b) => {
      const parts = list.map((r) => r.label);
      const last = josa(parts.pop(), a, b);
      const wrap = (t) => (bold ? `<b>${esc(t)}</b>` : esc(t));
      return [...parts.map(wrap), wrap(last)].join(", ");
    };
    let text;
    if (grow.length) {
      text = `${esc(target.name)}의 ${target.season} 시즌과 비교하면 ${joinWith(grow, true, "을", "를")} 키울 필요가 있다.`;
    } else {
      const big = ability.slice().sort((a, b) => b.gap - a.gap)[0];
      text = `목표 시즌과 능력 문항의 차이가 크지 않다. 차이가 가장 큰 것은 <b>${esc(josa(big.label, "이다", "다"))}</b>.`;
    }
    if (strong.length) text += ` ${joinWith(strong, false, "은", "는")} 이미 목표만큼 한다.`;
    sum.innerHTML = text;

    // 문항 순서는 설문 표와 같게 두고, 같은 줄을 다시 쓰면서 점과 막대가 새 위치로 움직이게 한다.
    const ordered = [...ability, ...rows.filter((r) => r.style)];
    const key = g + ":" + ordered.map((r) => r.item).join(",");
    if (box.dataset.key !== key) {
      box.dataset.key = key;
      box.innerHTML = ordered.map((r) =>
        `<li data-item="${r.item}"><span class="bname">${esc(r.label)}</span>` +
        `<span class="btrack"><span class="mid"></span><span class="gap"></span>` +
        `<span class="dot dot-target"></span><span class="dot dot-me"></span></span>` +
        `<span class="bval"></span></li>`).join("");
    }
    ordered.forEach((r) => {
      const li = box.querySelector(`li[data-item="${r.item}"]`);
      const a = Math.min(r.me, r.tg), b = Math.max(r.me, r.tg);
      const track = li.querySelector(".btrack");
      track.style.setProperty("--a", a.toFixed(3));
      track.style.setProperty("--b", b.toFixed(3));
      li.querySelector(".dot-target").style.setProperty("--x", r.tg.toFixed(3));
      li.querySelector(".dot-me").style.setProperty("--x", r.me.toFixed(3));
      let tag = "";
      if (r.style) tag = `<span class="badge badge-style">성향</span>`;
      else if (growSet.has(r.item)) tag = `<span class="badge badge-grow">키울</span>`;
      else if (r.gap <= 0) tag = `<span class="badge badge-strong">강점</span>`;
      li.querySelector(".bval").innerHTML = `${tag} ${pct(r.me)}<span class="arrow">→</span><b>${pct(r.tg)}</b>`;
      li.classList.toggle("is-grow", growSet.has(r.item));
      li.setAttribute("aria-label", `${r.label}: 나 ${pct(r.me)}, 목표 ${pct(r.tg)}`);
    });
    $("#axis-note").textContent = g === "hitter"
      ? "숫자는 리그 백분위(나 → 목표). 설문 1점 = 하위 20%, 3점 = 중간, 5점 = 상위 20%. 성향 문항은 좋고 나쁨 없이 비교만 한다."
      : "숫자는 리그 백분위(나 → 목표). 설문 1점 = 하위 20%, 3점 = 중간, 5점 = 상위 20%. '3볼 줄이기'는 3볼 카운트에 덜 몰릴수록 오른쪽이다.";
  }

  // 하단에 판정 모델, 정확도, 전제를 적는다.
  function renderFoot(pred) {
    const s = pred.set;
    $("#model-name").textContent = `판정 모델 ${MODEL_LABEL[s.model_name] || s.model_name} · ${state.group === "hitter" ? "타자" : "투수"} 문항 ${s.items.length}개`;
    const acc = s.accuracy_mid3 != null ? ` 판정 정확도 ${pct(s.accuracy_mid3)}%(평가자 3명·보통 잡음, 상위 2개 안 ${pct(s.top2_mid3)}%).` : "";
    $("#foot").textContent =
      `설문 점수가 프로 리그 백분위에 대응한다는 전제의 결과다.${acc} ` +
      `목표 시즌 후보: KBO 2023~2026·MLB 2015~2025, 같은 유형 안 성적 상위 20%.`;
  }

  // 화면 전체를 현재 상태로 다시 그린다.
  function render() {
    const code = state.code[state.group];
    const pred = predict(code);
    renderRoster();
    renderSurvey(pred);
    renderType(pred);
    const cands = candidates(state.group, pred.top, pred.mean);
    const target = renderTarget(pred, cands);
    renderGrowth(pred, target);
    renderFoot(pred);
  }

  // 화면 조작(타자/투수 전환, 리그, 부원, 평가자 탭, 점수 수정, 되돌리기, 다른 후보)에 따라 상태를 바꾸고 다시 그린다.
  $("#group-switch").addEventListener("change", (e) => {
    state.group = e.target.value;
    state.target = 0;
    state.focusItem = null;
    $("#probs").innerHTML = "";
    render();
  });
  $("#league-switch").addEventListener("change", (e) => {
    state.league = e.target.value;
    state.target = 0;
    render();
  });
  $("#roster").addEventListener("change", (e) => {
    state.code[state.group] = e.target.value;
    state.target = 0;
    render();
    const el = document.querySelector(`#roster input[value="${e.target.value}"]`);
    if (el) el.focus();
  });
  $("#rater-tabs").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-rater]");
    if (!b) return;
    state.rater = Number(b.dataset.rater);
    render();
    document.querySelector(`#rater-tabs button[data-rater="${state.rater}"]`).focus();
  });
  $("#rater-tabs").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    state.rater = (state.rater + (e.key === "ArrowRight" ? 1 : RATERS.length - 1)) % RATERS.length;
    render();
    document.querySelector(`#rater-tabs button[data-rater="${state.rater}"]`).focus();
  });
  $("#survey").addEventListener("change", (e) => {
    const item = e.target.dataset.item;
    if (!item) return;
    const code = state.code[state.group];
    state.answers[code][RATERS[state.rater][0]][item] = Number(e.target.value);
    state.focusItem = item;
    state.target = 0;
    render();
    const el = document.querySelector(`#survey input[name="sc-${item}"][value="${e.target.value}"]`);
    if (el) el.focus();
  });
  $("#survey").addEventListener("mouseover", (e) => {
    const tr = e.target.closest("tr[data-item]");
    if (!tr || tr.dataset.item === state.focusItem) return;
    state.focusItem = tr.dataset.item;
    document.querySelectorAll("#survey tr[data-item]").forEach((r) => r.classList.toggle("is-focus", r === tr));
    renderAnchor();
  });
  $("#reset").addEventListener("click", () => {
    const code = state.code[state.group];
    state.answers[code] = clone(original[code]);
    state.target = 0;
    render();
  });
  $("#target-alts").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-target]");
    if (!b) return;
    state.target = Number(b.dataset.target);
    render();
  });

  render();
})();
