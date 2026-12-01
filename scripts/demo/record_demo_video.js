// 발표 데모 화면(demo/index.html)을 정해진 순서로 조작하며 녹화해 docs/final/demo_video.mp4를 만든다.
//   node scripts/demo/record_demo_video.js   (저장소 루트에서, playwright와 ffmpeg 필요)
// 화면 갱신 프레임을 고화질 JPEG로 받아 시각에 맞춰 이어 붙이므로 글자가 선명하게 남는다.
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const ROOT = path.resolve(__dirname, '../..');
const PAGE = 'file://' + path.join(ROOT, 'demo/index.html');
const VIDEO = path.join(ROOT, 'docs/final/demo_video.mp4');
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'demo-video-'));
const OUT = path.join(TMP, 'frames');
fs.mkdirSync(OUT);

// 화면 위에 마우스 커서, 클릭 표시, 아래 자막, 처음과 끝 안내 화면을 덧그리는 코드다.
const OVERLAY = `
(() => {
  const st = document.createElement('style');
  st.textContent = \`
    #rec-cursor{position:fixed;left:0;top:0;width:22px;height:22px;margin:-3px 0 0 -3px;z-index:99999;pointer-events:none;
      transition:transform .05s linear}
    #rec-cursor svg{filter:drop-shadow(0 1px 2px rgba(0,0,0,.35))}
    .rec-ripple{position:fixed;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:3px solid #1f3f99;
      z-index:99998;pointer-events:none;animation:rec-rip .55s ease-out forwards}
    @keyframes rec-rip{from{transform:scale(.3);opacity:1}to{transform:scale(1.4);opacity:0}}
    #rec-cap{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);max-width:1120px;z-index:99990;
      background:rgba(17,17,17,.88);color:#fff;font-size:21px;line-height:1.45;padding:10px 22px;border-radius:8px;
      opacity:0;transition:opacity .35s;pointer-events:none;text-align:center;word-break:keep-all}
    #rec-card{position:fixed;inset:0;z-index:100000;background:#fff;color:#111;display:flex;flex-direction:column;
      justify-content:center;padding:0 110px;opacity:0;transition:opacity .5s;pointer-events:none;word-break:keep-all}
    #rec-card h1{font-size:46px;margin:0 0 14px;font-weight:700}
    #rec-card p{font-size:22px;margin:6px 0;color:#333}
    #rec-card ul{font-size:24px;line-height:1.7;margin:18px 0 0;padding-left:28px}
    #rec-card .small{font-size:18px;color:#666;margin-top:26px}
  \`;
  document.head.appendChild(st);
  const c = document.createElement('div');
  c.id = 'rec-cursor';
  c.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2 L3 18 L7.5 13.8 L10.6 20.4 L13.4 19.1 L10.4 12.6 L16.6 12.6 Z" fill="#111" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
  document.body.appendChild(c);
  document.addEventListener('mousemove', (e) => { c.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)'; }, true);
  document.addEventListener('mousedown', (e) => {
    const r = document.createElement('div'); r.className = 'rec-ripple';
    r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
    document.body.appendChild(r); setTimeout(() => r.remove(), 700);
  }, true);
  const cap = document.createElement('div'); cap.id = 'rec-cap'; document.body.appendChild(cap);
  const card = document.createElement('div'); card.id = 'rec-card'; document.body.appendChild(card);
  window.__cap = (t) => { if (!t) { cap.style.opacity = 0; return; } cap.innerHTML = t; cap.style.opacity = 1; };
  window.__card = (h) => { if (!h) { card.style.opacity = 0; return; } card.innerHTML = h; card.style.opacity = 1; };
})();
`;

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5 });
  const page = await ctx.newPage();
  await page.goto(PAGE);
  await page.waitForTimeout(600);
  await page.evaluate(OVERLAY);

  // 화면이 바뀔 때마다 오는 프레임을 시각과 함께 JPEG 파일로 저장한다.
  const cdp = await ctx.newCDPSession(page);
  const frames = [];
  cdp.on('Page.screencastFrame', async (f) => {
    const name = `f${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(path.join(OUT, name), Buffer.from(f.data, 'base64'));
    frames.push({ name, t: f.metadata.timestamp });
    try { await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }); } catch (e) {}
  });

  // 커서를 사람처럼 천천히 옮기고 누르는 도우미와 화면 요소 선택자다.
  let mx = 640, my = 400;
  const SLOW = 1.4;
  const wait = (ms) => page.waitForTimeout(Math.round(ms * SLOW));
  const moveTo = async (x, y) => {
    const d = Math.hypot(x - mx, y - my);
    const steps = Math.max(8, Math.round(d / 14));
    await page.mouse.move(x, y, { steps });
    mx = x; my = y;
  };
  const center = async (sel) => {
    const b = await page.locator(sel).first().boundingBox();
    if (!b) throw new Error('no box: ' + sel);
    return [b.x + b.width / 2, b.y + b.height / 2];
  };
  const hover = async (sel, ms = 600) => { const [x, y] = await center(sel); await moveTo(x, y); await wait(ms); };
  const click = async (sel, ms = 700) => {
    const [x, y] = await center(sel); await moveTo(x, y); await wait(180);
    await page.mouse.down(); await wait(70); await page.mouse.up(); await wait(ms);
  };
  const cap = async (t, ms = 0) => { await page.evaluate((s) => window.__cap(s), t); if (ms) await wait(ms); };
  const card = async (h, ms = 0) => { await page.evaluate((s) => window.__card(s), h); if (ms) await wait(ms); };
  const cell = (item, r) => `#survey .cell[data-item="${item}"][data-rater="${r}"]`;
  const score = (v) => `#score-btns [data-score="${v}"]`;
  const member = (c) => `#roster [data-code="${c}"]`;
  const league = (l) => `#league-switch [data-league="${l}"]`;

  // 시작 안내 화면을 띄운 뒤 녹화를 시작한다.
  await page.mouse.move(mx, my);
  await card(`<h1>선수 유형 분석 데모</h1>
    <p>설문 기반 선수 유형 분석으로 학교 야구부의 팀 방향을 정하는 AI</p>
    <ul><li>개인 결과: 부원 한 명의 설문 → 유형 확률 → 닮은 프로 목표 시즌 → 키울 능력</li>
    <li>팀 방향: 부원 전체 결과로 정한 타순, 훈련, 작전과 그 유지율</li></ul>
    <p class="small">화면의 부원과 응답은 예시 설문이다(실제 부원 아님).</p>`);
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, everyNthFrame: 1 });
  await wait(4600);
  await card('');
  await wait(900);

  // 장면 1: H01의 설문 표와 점수별 행동 기준을 보여 준다.
  await cap('부원 한 명을 자기 자신과 동료 두 명이 문항마다 1~5점으로 평가한다. 칸 색은 리그 안 위치다(빨강일수록 좋음)');
  await hover('#roster', 900);
  await hover(cell('s_contact', 0), 900);
  await hover(cell('s_power', 1), 1100);
  await hover(cell('s_speed', 2), 1400);
  await cap('칸을 고르면 아래에서 점수를 고칠 수 있고, 그 문항의 점수별 행동 기준이 함께 보인다');
  await click(cell('s_eye', 1), 1000);
  await hover('#anchors', 2600);

  // 장면 2: 세 명의 평균 점수로 낸 유형 확률을 보여 준다.
  await cap('세 명의 평균을 설문 연결 모델에 넣으면 유형 확률이 나온다. H01은 단타·주루형 78%');
  await hover('#survey tbody tr:nth-child(5) .avg', 1200);
  await hover('#flow', 1400);
  await hover('#probs tr:nth-child(2)', 2400);
  await hover('#premise', 1800);

  // 장면 3: 닮은 목표 시즌과 리그 필터를 보여 준다.
  await cap('같은 유형에서 성적 상위 20%인 프로 시즌 가운데 설문이 가장 닮은 시즌을 목표로 고른다');
  await hover('#target-main .target-name', 3600);
  await cap('리그를 KBO로 좁히면 LG 신민재의 2025 시즌이 목표가 된다');
  await click(league('KBO'), 3400);
  await click(league('all'), 1200);

  // 장면 4: 목표 시즌과 비교한 발전 방향을 보여 준다.
  await cap('목표 시즌과 문항별 백분위를 비교해 차이가 큰 것을 키울 능력으로 고른다. H01은 장타력');
  await hover('#growth-summary', 2200);
  await hover('#growth tbody tr:nth-child(3)', 3200);

  // 장면 5: H03의 응답을 바꾸면 유형과 목표 시즌이 함께 바뀌는 것을 보여 준다.
  await cap('H03은 공을 잘 보는 장타자로, 선구형에 가깝다');
  await click(member('H03'), 2800);
  await cap('세 명이 모두 "초구부터 적극적으로 치고 공을 오래 보지 않는다"고 답을 바꿔 보면');
  for (const r of [0, 1, 2]) {
    await click(cell('s_aggr', r), 300);
    await click(score(5), 450);
    await click(cell('s_patience', r), 300);
    await click(score(1), 600);
  }
  await cap('유형이 적극 스윙형(81%)으로 바뀌고, 목표 시즌은 NC 박건우의 2023 시즌, 키울 능력은 안타 생산이 된다. 바뀐 값은 잠깐 표시된다');
  await hover('#type-title', 1600);
  await hover('#was', 1600);
  await hover('#target-main .target-name', 2000);
  await hover('#growth tbody tr:nth-child(4)', 2400);
  await click('#reset', 1200);

  // 장면 6: 투수 P01의 체력 응답을 바꿔 같은 흐름을 보여 준다.
  await cap('투수도 같은 방식이다. P01은 구위와 체력이 좋은 삼진형 에이스에 가깝다');
  await click('#group-switch [data-group="pitcher"]', 1200);
  await hover('#type-title', 1600);
  await hover('#target-main .target-name', 1600);
  await cap('세 명이 모두 체력을 1점으로 낮추면 짧게 던지는 맞혀 잡는 불펜(80%)에 가까워진다');
  for (const r of [0, 1, 2]) {
    await click(cell('s_stamina', r), 300);
    await click(score(1), 600);
  }
  await hover('#type-title', 2000);
  await cap('KBO로 좁히면 KT 박영현의 2023 시즌이 목표가 되고, 키울 능력은 체력이다');
  await click(league('KBO'), 2600);
  await hover('#growth-summary', 2400);

  // 장면 7: 팀 방향 탭에서 부원 전체 결과로 정한 방향과 유지율을 보여 준다.
  await cap('팀 방향 탭은 예시 야구부 17명 전체로 미리 계산한 타순, 훈련, 작전, 투수 운용이다');
  await click('#tab-team', 1600);
  await hover('#team-lineup tbody tr:nth-child(1)', 1600);
  await hover('#team-strategy tbody tr:nth-child(3)', 1800);
  await cap('설문을 조금씩 흔들어도 80% 이상 같은 결론이 나오는 것만 방향으로 제시하고, 나머지는 참고로 둔다');
  await hover('#team-summary tbody tr:nth-child(1)', 1600);
  await hover('#team-summary tbody tr:nth-child(4)', 1600);
  await hover('#team-summary tbody tr:nth-child(8)', 2000);
  await cap('팀 유형은 부원들의 유형 확률 평균으로 정하며, 왜 그쪽에 가까운지 근거를 함께 적는다');
  await hover('#team-why', 2400);
  await hover('#team-comp', 2400);

  // 끝 안내 화면으로 정리한다.
  await cap('');
  await card(`<h1>정리</h1>
    <ul><li>설문 세 명의 평균 점수로 유형 확률을 낸다(평가자 3명 기준 정확도 75%)</li>
    <li>같은 유형에서 성적 상위 20%인 프로 시즌 중 가장 닮은 시즌을 목표로 삼고, 문항 차이로 키울 능력을 정한다</li>
    <li>부원 전체 결과로 정한 팀 방향은 유지율 80% 이상인 결론만 방향으로 제시한다</li></ul>
    <p class="small">전제: 설문 점수가 프로 리그 안 백분위에 대응한다. 기록지 없이 설문만으로 계산한다.</p>`);
  await wait(5700);

  // 프레임마다 다음 프레임까지의 시간을 붙여 ffmpeg로 30fps, 1080p mp4를 만든다.
  const end = Date.now() / 1000;
  await cdp.send('Page.stopScreencast');
  await page.waitForTimeout(300);
  await browser.close();
  const lines = [];
  frames.forEach((f, i) => {
    const next = i + 1 < frames.length ? frames[i + 1].t : end;
    lines.push(`file '${path.join(OUT, f.name)}'`, `duration ${Math.max(0.001, next - f.t).toFixed(4)}`);
  });
  lines.push(`file '${path.join(OUT, frames[frames.length - 1].name)}'`);
  const list = path.join(TMP, 'list.txt');
  fs.writeFileSync(list, lines.join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list,
    '-vf', 'fps=30,scale=1920:1080:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-crf', '18',
    '-preset', 'slow', '-movflags', '+faststart', VIDEO]);
  fs.rmSync(TMP, { recursive: true, force: true });
  console.log('저장:', path.relative(ROOT, VIDEO), `(${(end - frames[0].t).toFixed(1)}초)`);
})();
