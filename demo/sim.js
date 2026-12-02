// 팀 방향 화면을 부원의 현재 판정으로 다시 계산한다. scripts/sim/simulator.py(경기 엔진)와 scenarios.py(evaluate)를 학교 수준 그대로 옮겼다.
// 자료는 DEMO_DATA.sim(scripts/demo/export_demo_data.py의 sim_data)이며, 난수만 numpy와 달라 같은 설문에서도 득점이 조금 다를 수 있다.
(function () {
  "use strict";

  const N_OUT = 7; // 7범주: 삼진, 4사구, 단타, 2루타, 3루타, 홈런, 인플레이 아웃

  // 시드를 주면 같은 난수열을 내는 32비트 생성기다(시나리오끼리 같은 난수를 써서 비교가 덜 흔들리게 한다).
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // 작은 행렬, 벡터 도구다.
  const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
  const vecMat = (v, M) => M[0].map((_, j) => v.reduce((s, vi, i) => s + vi * M[i][j], 0));
  const clip = (v, a, b) => Math.max(a, Math.min(b, v));
  const argsort = (a) => a.map((v, i) => [v, i]).sort((x, y) => x[0] - y[0]).map((x) => x[1]);

  function Engine(S) {
    const L = S.level;
    const M = S.s2.length;
    const nCell = S.cells.length;
    // 칸마다 결과 번호와 누적 확률을 따로 담아 두고 뽑을 때 앞에서부터 훑는다.
    const cm = S.cells.map((c) => Int32Array.from(c.map((x) => x[0])));
    const cc = S.cells.map((c) => {
      let acc = 0;
      const out = Float64Array.from(c.map((x) => (acc += x[1])));
      out[out.length - 1] = 1;
      return out;
    });
    // 득점 가치 계산용 조밀한 전이표 P[c][s][o][m](타석 결과 8범주만)다.
    const P = [];
    for (let c = 0; c < S.n_pa; c++) {
      P.push([]);
      for (let s = 0; s < 8; s++) {
        P[c].push([]);
        for (let o = 0; o < 3; o++) {
          const row = new Float64Array(M);
          S.cells[c * 24 + s * 3 + o].forEach(([m, p]) => { row[m] = p; });
          P[c][s].push(row);
        }
      }
    }
    if (nCell !== 10 * 24) throw new Error("전이표 칸 수가 맞지 않음");

    // 7범주 확률에 학교 수준 가정을 적용하고 인플레이 아웃에서 실책 출루를 나눠 8범주로 만든다.
    function adjust(p7) {
      const p = p7.slice();
      for (let c = 0; c < 6; c++) p[c] *= L.mult[c];
      p[6] = Math.max(1 - p.slice(0, 6).reduce((a, b) => a + b, 0), 0.05);
      const s = p.reduce((a, b) => a + b, 0);
      const q = p.map((v) => v / s);
      return [...q.slice(0, 6), q[6] * (1 - L.roe), q[6] * L.roe];
    }

    // 타순 9명으로 n경기를 진행해 9이닝 평균 득점을 낸다(simulator.py Engine.play와 같은 순서로 판정한다).
    function play(P8, stealAtt, stealSucc, n, seed, strategy = "standard", buntOk = null) {
      const st = S.strategies[strategy];
      const att = stealAtt.map((v) => clip(v * L.sb_att * st.steal, 0, 0.9));
      const succ = stealSucc.map((v) => clip(v + L.sb_succ, 0, 0.95));
      const bunt = (buntOk && st.bunt) ? buntOk : new Array(9).fill(false);
      const cdf = P8.map((p) => { let a = 0; const c = p.map((v) => (a += v)); c[7] = 1; return c; });
      const u = rng(seed);
      let total = 0;
      for (let g = 0; g < n; g++) {
        let slot = 0, outs = 0, base = 0, inn = 1, r1 = -1, fresh = false;
        while (inn <= 9) {
          let b = base, o = outs;
          const sl = slot;
          // 새로 1루에 나간 주자는 2루가 비었으면 다음 타석 전에 한 번 도루를 시도한다.
          if (fresh && (b & 1) && !(b & 2) && o < 2) {
            const go = u() < att[r1 < 0 ? 0 : r1];
            const ok = go && u() < succ[r1 < 0 ? 0 : r1];
            if (ok) b = (b & ~1) | 2;
            else if (go) { b &= ~1; o += 1; }
            if (go) r1 = -1;
          }
          fresh = false;
          // 이번 타석의 결과 범주를 뽑고, 번트 작전이면 정해 둔 타자가 희생번트를 댄다.
          const x = u();
          const row = cdf[sl];
          let cls = 0;
          while (cls < 7 && row[cls] < x) cls++;
          if (bunt[sl] && o === 0 && (b === 1 || b === 3)) cls = u() < L.bunt_succ ? 8 : 9;
          // 주자, 아웃 상태와 결과 범주로 KBO 기록의 빈도대로 다음 상태와 득점을 뽑는다.
          let nb = b, no = o;
          const live = o < 3;
          if (live) {
            const k = cls * 24 + b * 3 + o;
            const cum = cc[k], ms = cm[k];
            const y = u();
            let j = 0;
            while (j < cum.length - 1 && cum[j] < y) j++;
            const m = ms[j];
            nb = S.s2[m];
            no = o + S.d[m];
            total += S.r[m];
          }
          const on1 = live && (cls === 1 || cls === 2 || cls === 7 || cls === 9) && (nb & 1) === 1;
          r1 = on1 ? sl : ((nb & 1) ? r1 : -1);
          fresh = on1;
          if (live) slot = (sl + 1) % 9;
          if (no >= 3) { no = 0; nb = 0; r1 = -1; fresh = false; inn += 1; }
          base = nb;
          outs = no;
        }
      }
      return total / n;
    }

    // 평균 타자 기준 상태별 기대 득점(RE24)과 결과별 득점 가치를 전이표에서 계산한다(simulator.py Engine.linear_weights).
    function linearWeights(p8, att, succ, strategy = "standard") {
      const RE = Array.from({ length: 8 }, () => [0, 0, 0, 0]);
      let E = null;
      for (let it = 0; it < 500; it++) {
        const nxt = [0, 1, 2].map((o) => S.s2.map((s2, m) => S.r[m] + RE[s2][Math.min(o + S.d[m], 3)]));
        E = P.map((Pc) => Pc.map((Ps) => Ps.map((row, o) => dot(row, nxt[o]))));
        let diff = 0;
        const nw = Array.from({ length: 8 }, (_, s) => [0, 1, 2].map((o) => E.reduce((a, Ec, c) => a + p8[c] * Ec[s][o], 0)));
        for (let s = 0; s < 8; s++) for (let o = 0; o < 3; o++) { diff = Math.max(diff, Math.abs(nw[s][o] - RE[s][o])); RE[s][o] = nw[s][o]; }
        if (diff < 1e-10) break;
      }
      // 이닝 시작부터 각 상태에서 타석이 시작되는 평균 횟수를 흐름으로 센다.
      const visit = Array.from({ length: 8 }, () => [0, 0, 0]);
      let mass = Array.from({ length: 8 }, () => [0, 0, 0]);
      mass[0][0] = 1;
      for (let it = 0; it < 200; it++) {
        const nw = Array.from({ length: 8 }, () => [0, 0, 0]);
        let tot = 0;
        for (let s = 0; s < 8; s++) for (let o = 0; o < 3; o++) {
          const w = mass[s][o];
          visit[s][o] += w;
          if (!w) continue;
          for (let c = 0; c < S.n_pa; c++) {
            const row = P[c][s][o], wc = w * p8[c];
            for (let m = 0; m < M; m++) {
              if (!row[m]) continue;
              const o2 = o + S.d[m];
              if (o2 < 3) nw[S.s2[m]][o2] += wc * row[m];
            }
          }
        }
        mass = nw;
        for (let s = 0; s < 8; s++) for (let o = 0; o < 3; o++) tot += mass[s][o];
        if (tot < 1e-12) break;
      }
      const vsum = visit.flat().reduce((a, b) => a + b, 0);
      const pi = visit.map((r) => r.map((v) => v / vsum));
      const rv = E.map((Ec) => Ec.reduce((a, Es, s) => a + Es.reduce((b, v, o) => b + pi[s][o] * (v - RE[s][o]), 0), 0));
      // 도루 가치와 기회 비율은 2루가 빈 1루 주자, 2아웃 전 상태에서 잰다.
      const st = S.strategies[strategy];
      const states = [[1, 0], [1, 1], [5, 0], [5, 1]];
      const w = states.map(([s, o]) => pi[s][o]);
      const ws = w.reduce((a, b) => a + b, 0);
      const gain = states.map(([s, o]) => RE[(s & ~1) | 2][o] - RE[s][o]);
      const loss = states.map(([s, o]) => RE[s & ~1][o + 1] - RE[s][o]);
      const stealValue = (q) => states.reduce((a, _, i) => a + w[i] * (q * gain[i] + (1 - q) * loss[i]), 0) / ws;
      const pi01 = pi.reduce((a, r) => a + r[0] + r[1], 0);
      const qSteal = new Array(S.n_pa).fill(0);
      [1, 2, 7].forEach((c) => {
        let q = 0;
        for (let s = 0; s < 8; s++) for (let o = 0; o < 3; o++) {
          const row = P[c][s][o];
          for (let m = 0; m < M; m++) {
            const s2 = S.s2[m];
            if ((s2 & 1) === 1 && (s2 & 2) === 0 && S.d[m] === 0) q += pi[s][o] * row[m];
          }
        }
        qSteal[c] = q * pi01;
      });
      return { RE, rv, paPerInning: vsum, qSteal, stealValue, attMult: L.sb_att * st.steal };
    }

    // 한 선수의 분포가 바뀔 때 9이닝 기대 득점 변화를 타석 수 × 득점 가치로 근사한다.
    function deltaRuns(lw, p8o, p8n, attO, attN, succ, pa) {
      const d = p8n.reduce((a, v, c) => a + (v - p8o[c]) * lw.rv[c], 0);
      const sv = lw.stealValue(clip(succ + L.sb_succ, 0, 0.95));
      const ao = clip(attO * lw.attMult, 0, 0.9), an = clip(attN * lw.attMult, 0, 0.9);
      const steal = p8n.reduce((a, v, c) => a + (v * an - p8o[c] * ao) * lw.qSteal[c], 0) * sv;
      return pa * (d + steal);
    }

    return { adjust, play, linearWeights, deltaRuns };
  }

  // 유형 가중 분포에 타자 문항 보정을 더하고 합이 1이 되게 맞춘다(simulator.py apply_items).
  function applyItems(S, p7, att, pct) {
    const adj = vecMat(pct.map((v) => v - 0.5), S.B_h);
    const p = p7.slice();
    for (let c = 0; c < 6; c++) p[c] = Math.max(p[c] + adj[c], 0.002);
    p[6] = Math.max(1 - p.slice(0, 6).reduce((a, b) => a + b, 0), 0.05);
    const s = p.reduce((a, b) => a + b, 0);
    return [p.map((v) => v / s), clip(att + adj[6], 0, 0.9)];
  }

  // 투수 상대 타석 분포에 문항 보정을 더한다(simulator.py apply_pitcher_items).
  function applyPitcherItems(S, p7, pct) {
    const adj = vecMat(pct.map((v) => v - 0.5), S.B_p);
    const p = p7.slice();
    [[0, 0], [1, 1], [2, 2], [5, 4]].forEach(([i, j]) => { p[i] += adj[j]; });
    p[3] += adj[3] * (1 - S.tri);
    p[4] += adj[3] * S.tri;
    for (let c = 0; c < 6; c++) p[c] = Math.max(p[c], 0.002);
    p[6] = Math.max(1 - p.slice(0, 6).reduce((a, b) => a + b, 0), 0.05);
    const s = p.reduce((a, b) => a + b, 0);
    return p.map((v) => v / s);
  }

  const toPct = (score) => (score - 0.5) / 5;

  // 부원 한 명의 유형 확률과 문항 점수에서 타석 결과 분포를 만든다(scenarios.py players).
  function hitterInputs(S, prob, mean) {
    const p7 = vecMat(prob, S.H), att0 = dot(prob, S.H_sb_att), succ = dot(prob, S.H_sb_succ);
    const [p, att] = applyItems(S, p7, att0, S.items_h.map((i) => toPct(mean[i])));
    return { p7: p, att, succ };
  }
  function pitcherInputs(S, prob, mean) {
    return applyPitcherItems(S, vecMat(prob, S.P), S.items_p.map((i) => toPct(mean[i])));
  }

  // 설문 전체로 타순, 작전, 훈련 효과, 투수 순서, 팀 유형을 낸다(scenarios.py evaluate, 학교 수준).
  // hitters, pitchers는 [{code, prob, mean, type}]이고, predictMean(group, mean)은 바꾼 점수의 유형 확률을 돌려준다.
  function evaluate(S, hitters, pitchers, predictMean, games) {
    const eng = Engine(S);
    const seed = S.seed;
    const G = games.lineup;
    const H = hitters.map((h) => hitterInputs(S, h.prob, h.mean));
    const P7 = H.map((h) => h.p7), att = H.map((h) => h.att), succ = H.map((h) => h.succ);
    const P8 = P7.map(eng.adjust);
    const runs = (order, n, strategy, buntOk, sd = seed) =>
      eng.play(order.map((i) => P8[i]), order.map((i) => att[i]), order.map((i) => succ[i]), n, sd, strategy, buntOk);

    // 선수 한 명으로 9명을 채운 타선의 득점을 선수 가치로 둔다.
    const values = hitters.map((_, i) => runs(new Array(9).fill(i), games.values));
    // 규칙 기반 타순 후보 세 개 중 가장 좋은 것에서 출발해 두 자리 맞바꾸기로 기대 득점이 오르지 않을 때까지 고친다.
    const start = argsort(values.map((v) => -v)).slice(0, 9);
    const obp = P7.map((p) => p.slice(1, 6).reduce((a, b) => a + b, 0));
    const book = new Array(9);
    [2, 4, 1, 3, 5, 6, 7, 8, 9].forEach((slot, rank) => { book[slot - 1] = start[rank]; });
    const obpOrder = start.slice().sort((a, b) => obp[b] - obp[a]);
    const cands = [start, obpOrder, book].map((o) => [runs(o, G), o]);
    let [bestR, best] = cands.reduce((a, b) => (b[0] > a[0] ? b : a));
    best = best.slice();
    for (let pass = 0; pass < games.passes; pass++) {
      let top = null;
      for (let i = 0; i < 9; i++) for (let j = i + 1; j < 9; j++) {
        const o = best.slice();
        [o[i], o[j]] = [o[j], o[i]];
        const r = runs(o, G);
        if (!top || r > top[0]) top = [r, o];
      }
      if (top[0] <= bestR + 0.003) break;
      [bestR, best] = top;
    }
    const order = best;

    // 작전 성향을 비교하며, 번트는 선발 중 선수 가치가 낮은 세 명에게 맡긴다.
    // 화면에서는 경기 수가 적어 타순을 고른 난수로 다시 재면 기본 작전이 유리하게 나오므로, 세 작전 모두 새 난수(시드 + 1)로 잰다.
    const low3 = new Set(argsort(order.map((i) => values[i])).slice(0, 3));
    const buntOk = order.map((_, k) => low3.has(k));
    const strategy = {};
    Object.keys(S.strategies).forEach((s) => { strategy[s] = runs(order, games.strategy, s, buntOk, seed + 1); });
    const bestStrategy = Object.keys(strategy).reduce((a, b) => (strategy[b] > strategy[a] ? b : a));

    // 선발 9명 × 타격 문항 5개마다 평균 점수를 1점 올린 효과를 득점 가치 × 타순 자리별 타석 수로 계산한다.
    const P8o = order.map((i) => P8[i]);
    const meanP8 = P8o[0].map((_, c) => P8o.reduce((a, p) => a + p[c], 0) / 9);
    const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
    const lw = eng.linearWeights(meanP8, avg(order.map((i) => att[i])), avg(order.map((i) => succ[i])), bestStrategy);
    const nPa = 9 * lw.paPerInning;
    const train = [];
    order.forEach((i, k) => {
      const h = hitters[i];
      S.train_h.forEach((item) => {
        if (h.mean[item] >= 5) return;
        const mean = { ...h.mean, [item]: Math.min(5, h.mean[item] + 1) };
        const v = hitterInputs(S, predictMean("hitter", mean), mean);
        const pa = nPa / 9 + (4 - k) * 0.11;
        train.push({ code: h.code, item, delta: eng.deltaRuns(lw, P8[i], eng.adjust(v.p7), att[i], v.att, succ[i], pa) });
      });
    });
    train.sort((a, b) => b.delta - a.delta);
    const itemEffect = S.train_h.map((item) => ({ item, r: train.filter((t) => t.item === item) }))
      .filter((x) => x.r.length).map((x) => ({ item: x.item, runs: avg(x.r.map((t) => t.delta)) })).sort((a, b) => b.runs - a.runs);

    // 투수마다 리그 평균 타선 상대 9이닝 기대 실점을 계산하고 실점이 적은 순서로 선발을 정한다.
    const PP8 = pitchers.map((p) => eng.adjust(pitcherInputs(S, p.prob, p.mean)));
    const ra = PP8.map((p8) => eng.play(new Array(9).fill(p8), new Array(9).fill(S.lg_sb_att), new Array(9).fill(S.lg_sb_succ), games.pitcher, seed));
    const pitcherRows = pitchers.map((p, i) => ({ code: p.code, type: p.type, ra9: ra[i] })).sort((a, b) => a.ra9 - b.ra9);
    // 투수 문항 1점의 효과도 그 투수 기준 득점 가치로 계산한다.
    const pEffect = {};
    S.train_p.forEach((item) => { pEffect[item] = []; });
    pitchers.forEach((p, i) => {
      const lwi = eng.linearWeights(PP8[i], S.lg_sb_att, S.lg_sb_succ);
      S.train_p.forEach((item) => {
        if (p.mean[item] >= 5) return;
        const mean = { ...p.mean, [item]: Math.min(5, p.mean[item] + 1) };
        const v8 = eng.adjust(pitcherInputs(S, predictMean("pitcher", mean), mean));
        pEffect[item].push(9 * lwi.paPerInning * v8.reduce((a, v, c) => a + (v - PP8[i][c]) * lwi.rv[c], 0));
      });
    });
    const pitcherFocus = S.train_p.filter((i) => pEffect[i].length).reduce((a, b) => (avg(pEffect[b]) < avg(pEffect[a]) ? b : a));

    // 타자, 투수 전원의 유형 확률 평균을 팀 유형 지도(원공간 중심, 거리 제곱 소프트맥스)에 놓는다.
    const meanProb = (rows) => rows[0].prob.map((_, k) => avg(rows.map((r) => r.prob[k])));
    const hp = meanProb(hitters), pp = meanProb(pitchers);
    const prof = [...hp, ...pp];
    const d2 = S.team_map.centers.map((c) => c.reduce((a, v, j) => a + (prof[j] - v) ** 2, 0));
    const dmin = Math.min(...d2);
    const e = d2.map((d) => Math.exp(-(d - dmin) / S.team_map.tau));
    const es = e.reduce((a, b) => a + b, 0);
    const tp = e.map((v) => v / es);
    const ti = tp.indexOf(Math.max(...tp));
    const profile = {};
    hp.forEach((v, k) => { profile["h" + k] = v; });
    pp.forEach((v, k) => { profile["p" + k] = v; });

    return {
      team_type: { index: ti, prob: tp[ti], profile },
      lineup: order.map((i, k) => ({ slot: k + 1, code: hitters[i].code, typeIndex: hitters[i].type })),
      lineup_runs: bestR,
      item_effect: itemEffect,
      player_top3: train.slice(0, 3).map((t) => ({ code: t.code, item: t.item, runs: t.delta })),
      strategy,
      best_strategy: bestStrategy,
      pitchers: pitcherRows,
      pitcher_focus: pitcherFocus,
    };
  }

  window.TEAM_SIM = { Engine, evaluate, rng };
})();
