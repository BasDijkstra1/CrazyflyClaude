// BETA: camerabeeld van het AI-deck. Eén bron van beelden, twee plekken: het paneel in de 3D-weergave
// (verschuifbaar, schaalbaar, inklapbaar) en een vast vak in het Scripts-tabblad (#sc-cam).
const FRAME_MS = 66;      // ~15 beelden per seconde
const STATUS_MS = 1000;
const KEY = 'aideck-panel-v1';
const $ = id => document.getElementById(id);

function load() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } }
function save(o) { try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) { /* privé-modus: niet erg */ } }

export function initAideck() {
  const panel = $('aideck-panel'), msg = $('aideck-msg');
  if (!panel) return;
  const imgs = [$('aideck-img'), $('sc-cam-img')].filter(Boolean);
  const st = Object.assign({ x: null, y: null, w: 220, collapsed: false, big: false }, load());
  const host = panel.parentElement;
  let busy = false, seq = -1, live = false;

  function clamp() {                       // het paneel blijft altijd binnen de 3D-weergave
    const H = host.clientWidth, V = host.clientHeight;
    const w = Math.min(Math.max(st.w, 160), Math.max(H - 8, 160));
    st.w = w;
    const pw = st.big ? H - 16 : w;
    panel.style.width = `${pw}px`;
    const ph = panel.offsetHeight;
    let x = st.x ?? 12, y = st.y ?? V - ph - 62;   // standaard: linksonder, boven Roll/Pitch/Yaw
    if (st.big) { x = 8; y = Math.max(8, V - ph - 8); }
    panel.style.left = `${Math.min(Math.max(x, 0), Math.max(H - pw, 0))}px`;
    panel.style.top = `${Math.min(Math.max(y, 0), Math.max(V - ph, 0))}px`;
  }
  function apply() {
    panel.classList.toggle('collapsed', st.collapsed);
    $('aideck-toggle').setAttribute('aria-expanded', String(!st.collapsed));
    $('aideck-big').textContent = st.big ? '⤡' : '⤢';
    clamp();
  }
  const collapse = () => { st.collapsed = !st.collapsed; save(st); apply(); };
  $('aideck-toggle').addEventListener('click', collapse);
  $('aideck-head').addEventListener('dblclick', e => { if (!e.target.closest('button')) collapse(); });
  $('aideck-big').addEventListener('click', () => { st.big = !st.big; save(st); apply(); });

  // slepen aan de kop
  $('aideck-head').addEventListener('pointerdown', e => {
    if (e.target.closest('button') || st.big) return;
    const r = panel.getBoundingClientRect(), h = host.getBoundingClientRect();
    const dx = e.clientX - r.left, dy = e.clientY - r.top;
    const move = ev => { st.x = ev.clientX - h.left - dx; st.y = ev.clientY - h.top - dy; clamp(); };
    const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); st.x = parseFloat(panel.style.left); st.y = parseFloat(panel.style.top); save(st); };
    addEventListener('pointermove', move); addEventListener('pointerup', up);
    e.preventDefault();
  });
  // grootte met het handvat in de hoek
  $('aideck-grip').addEventListener('pointerdown', e => {
    const x0 = e.clientX, w0 = panel.offsetWidth;
    const move = ev => { st.w = w0 + ev.clientX - x0; st.big = false; clamp(); };
    const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); save(st); };
    addEventListener('pointermove', move); addEventListener('pointerup', up);
    e.preventDefault();
  });
  addEventListener('resize', clamp);
  new ResizeObserver(clamp).observe(host);

  async function frame() {
    if (busy || !live || document.hidden) return;
    busy = true;
    try {
      const r = await fetch('/api/aideck/frame', { cache: 'no-store' });
      if (r.status === 200) {
        const url = URL.createObjectURL(await r.blob());
        const old = imgs[0].src;
        imgs.forEach(i => { i.src = url; i.hidden = false; });
        if (old.startsWith('blob:')) URL.revokeObjectURL(old);
        clamp();
      }
    } catch (e) { /* geen beeld: stil verder */ }
    busy = false;
  }

  async function status() {
    try {
      const s = await (await fetch('/api/aideck/status', { cache: 'no-store' })).json();
      panel.classList.toggle('hidden', !s.enabled);
      const sc = $('sc-cam'); if (sc) sc.classList.toggle('hidden', !s.enabled);
      live = s.enabled && s.state === 'connected';
      if (!s.enabled) {
        imgs.forEach(i => { i.hidden = true; });
        const off = $('cam-status');       // ook na Uit: laat zien dat de wifi nog wordt teruggezet, of dat dat mislukte
        if (off) off.textContent = ['Camera uit', s.wifi_note].filter(Boolean).join('. ');
        return;
      }
      if (!live || s.seq === seq) imgs.forEach(i => { i.hidden = !live; });
      seq = s.seq;
      const text = [s.note || (s.state === 'connected' ? '' : 'Geen AI deck verbinding'), s.wifi_note].filter(Boolean).join('. ');
      document.querySelectorAll('.aideck-msg').forEach(m => { m.textContent = text; });
      const stats = s.state === 'connected' ? `${s.fps} fps · gemist ${s.missed}` : s.state === 'linked' ? `${s.bytes} bytes` : '';
      document.querySelectorAll('.aideck-stats').forEach(m => { m.textContent = stats; });
      const cs = $('cam-status');
      if (cs) cs.textContent = s.state === 'off' ? 'Camera staat uit' : `${text || 'Verbonden'}${s.state === 'connected' ? ` (${s.fps} fps)` : ''}`;
      clamp();
    } catch (e) { /* server weg: de rest van de app meldt dat al */ }
  }

  // BETA: herkenning van gebaren en gezichten (alleen tonen). Standaard uit; het proces draait los van de app.
  const gBoxes = $('gest-boxes'), gLine = $('gest-line'), gBtn = $('gest-toggle'), gDbg = $('gest-debug'), gDbgWrap = $('gest-debug-wrap');
  let gOn = false;
  const box = (b, cls, text) => b ? `<div class="gest-box ${cls}" style="left:${b[0] * 100}%;top:${b[1] * 100}%;width:${(b[2] - b[0]) * 100}%;height:${(b[3] - b[1]) * 100}%"><span>${text}</span></div>` : '';
  function gestRender(s) {
    gOn = !!s.enabled;
    gBtn.textContent = `Herkenning: ${gOn ? 'aan' : 'uit'}`;
    gBtn.setAttribute('aria-pressed', String(gOn));
    gLine.classList.toggle('warn', s.state === 'error');
    const r = s.result;
    if (s.state === 'error') gLine.textContent = s.note;
    else if (!gOn) gLine.textContent = '';
    else if (!r) gLine.textContent = s.note || 'Herkenning start…';
    else {
      const face = r.face ? (r.face.present ? 'gezicht: ja' : 'gezicht: nee') : 'gezichten uit';
      gLine.textContent = `${r.gesture_nl} · ${face} · ${r.fps}/s${s.note ? ` · ${s.note}` : ''}`;
    }
    const m = r && r.hand && r.hand.debug;      // per vinger de waarde, zodat echte getallen te melden zijn
    gDbgWrap.hidden = !m;
    if (m) {
      const nm = { index: 'wijs', middle: 'middel', ring: 'ring', pinky: 'pink' };
      gDbg.textContent = [
        ...Object.keys(nm).map(k => `${nm[k]}: ${m.diff[k] >= 0 ? '+' : ''}${m.diff[k].toFixed(2)} ${m.ext[k] ? 'gestrekt' : 'niet'}`),
        `aan > ${m.margin.toFixed(2)}, uit < ${m.margin_off.toFixed(2)}`,
        `vingers: ${r.hand.fingers}, duim: ${m.thumb_ratio.toFixed(2)} (${r.hand.thumb_out ? 'uit' : 'in'}, uit > ${m.thumb_out_at.toFixed(2)})`,
        `wijsvinger hoek: ${m.index_angle.toFixed(0)} graden (90 = omhoog)`,
        `nu: ${r.hand.gesture_now}, stabiel (wat het script krijgt): ${r.gesture}, beelden/s: ${r.fps}`,
      ].join('\n');
    }
    const sLine = $('sc-gest-line'), sDbg = $('sc-gest-debug'), sWrap = $('sc-gest-debug-wrap'), sBoxes = $('sc-gest-boxes');
    if (sLine) {                         // zelfde tekst als bij het paneel; uit: zeg dat de herkenning aan moet
      sLine.classList.toggle('warn', s.state === 'error');
      sLine.textContent = !gOn && s.state !== 'error' ? 'Zet de herkenning aan (knop "Herkenning" bij het camerapaneel in de 3D-weergave) om gebaren te zien.'
        : r && r.hand ? `${gLine.textContent} · vingers: ${r.hand.fingers}` : gLine.textContent;
      sWrap.hidden = gDbgWrap.hidden; sDbg.textContent = gDbg.textContent;
      sBoxes.innerHTML = r ? box(r.hand && r.hand.box, 'hand', esc(r.gesture_nl)) + box(r.face && r.face.box, 'face', 'gezicht') : '';
    }
    gBoxes.innerHTML = r ? box(r.hand && r.hand.box, 'hand', esc(r.gesture_nl)) + box(r.face && r.face.box, 'face', 'gezicht') : '';
  }
  // Scripts-tabblad: dezelfde gegevens (zelfde opvraag), tweede weergave. Toont ook de laatste regel van het script.
  const doing = $('sc-doing');
  window.addEventListener('cf-script-line', e => { if (doing) doing.textContent = e.detail.text; });
  window.addEventListener('cf-script', e => { if (doing && e.detail.event === 'start') doing.textContent = 'start…'; if (doing && /exit|error|emergency/.test(e.detail.event)) doing.textContent = e.detail.event === 'exit' ? 'draait niet' : doing.textContent; });
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  async function gestStatus() {
    if (panel.classList.contains('hidden') && !gOn) return;
    try { gestRender(await (await fetch('/api/gesture/status')).json()); } catch (e) { /* server weg */ }
  }
  gBtn.addEventListener('click', async () => {
    try {
      const r = await (await fetch('/api/gesture', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled: !gOn }) })).json();
      if (r.errors) { gLine.classList.add('warn'); gLine.textContent = r.errors.join('. '); return; }
      gestRender(r);
    } catch (e) { gLine.classList.add('warn'); gLine.textContent = `Geen antwoord van de server (${e.message})`; }
  });

  apply();
  status();
  setInterval(gestStatus, 300);
  document.addEventListener('aideck-refresh', status);
  setInterval(status, STATUS_MS);
  setInterval(frame, FRAME_MS);
}
