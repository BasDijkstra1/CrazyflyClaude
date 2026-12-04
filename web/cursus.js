// Tabblad "Les": interactieve cursus uit cursus/<les>/les.json (zie gui/cursus.py, tools/maak_cursus.py).
// Een les start nooit motoren of een vlucht: dit scherm meet en toont alleen. Alle tekst gaat via textContent.
const root = document.getElementById('view-les');
const MOVE_DEG = 5, HOLD_MS = 4000, DROP_MS = 1500, LIVE = ['connected', 'flying', 'mission', 'testing'];

let data = { lessen: [], events: {}, stable_s: 2, auto_next_s: 10 };
let progress = { sim: {}, hw: {} };
let sim = null;            // null tot de server de modus meldt: tot dan beoordelen we niets
let S = null;              // laatste state-bericht
let li = 0, si = 0;        // gekozen les en stap
let msg = '';              // korte melding onder de knoppen
const since = {}, lastTrue = {}, hist = [];
let dropSince = {}, doneAt = 0, stay = false, saveFail = false;
const ticked = {};
const manual = new Set(); // met de hand afgevinkte stappen: die vervallen niet als de meting ontbreekt         // vinkjes van een checklist (alleen in dit scherm)

// ---------------------------------------------------------------- hulp

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, '');
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) el.append(k.nodeType ? k : document.createTextNode(String(k)));
  return el;
}

const mode = () => (sim ? 'sim' : 'hw');
const lesson = () => data.lessen[li];
const stepOf = (l, i) => l && l.steps[i];
const status = (l, s) => ((progress[mode()][l.lesson_id] || {})[s.id]) || null;
const handmatig = s => s.kind === 'checklist' || s.kind === 'veiligheid';
const settled = (l, s) => s.kind === 'uitleg' || !!status(l, s);

function inline(parent, text) {          // **vet** en `code`; de rest blijft gewone tekst
  for (const part of text.split(/(\*\*[^*]+\*\*|`[^`]+`)/)) {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) parent.append(h('strong', {}, part.slice(2, -2)));
    else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) parent.append(h('code', {}, part.slice(1, -1)));
    else if (part) parent.append(document.createTextNode(part));
  }
}

function markdown(text) {
  const box = h('div', { class: 'cur-text' });
  let list = null, para = null;
  const end = () => { list = null; para = null; };
  for (const raw of text.split('\n')) {
    const line = raw.trimEnd();
    if (!line.trim()) { end(); continue; }
    if (/^\|[\s:|-]+\|?$/.test(line.trim())) continue;
    const head = line.match(/^#{1,6}\s+(.*)$/);
    const item = line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)$/);
    if (head) { end(); const e = h('h4', {}); inline(e, head[1]); box.append(e); }
    else if (item) {
      if (!list) { list = h('ul', {}); box.append(list); para = null; }
      const li2 = h('li', {}); inline(li2, item[1].replace(/^\[[ x]\]\s*/, '')); list.append(li2);
    } else {
      if (!para) { para = h('p', {}); box.append(para); list = null; } else para.append(document.createElement('br'));
      inline(para, line.replace(/^>\s?/, '').replace(/^\|/, '').replace(/\|$/, '').replace(/\|/g, ' · '));
    }
  }
  return box;
}

const mediaUrl = (lesid, src) => `/cursus/${encodeURIComponent(lesid)}/${src.split('/').map(encodeURIComponent).join('/')}`;

// ---------------------------------------------------------------- metingen

function drone() {
  if (!S || !S.drones) return null;
  const all = Object.values(S.drones);
  return all.find(d => LIVE.includes(d.status)) || all[0] || null;
}

const age = d => (d && d.updated ? S.t - d.updated : Infinity);

// "Houd vast": een waarneming blijft HOLD_MS waar, zodat 2 s stabiel haalbaar is na bijvoorbeeld een kanteling.
function hold(key, raw) {
  const now = performance.now();
  if (raw) lastTrue[key] = now;
  return now - (lastTrue[key] || -1e9) < HOLD_MS;
}

function movement(d) {
  const now = performance.now();
  hist.push([now, d.roll, d.pitch]);
  while (hist.length && now - hist[0][0] > 3000) hist.shift();
  const span = i => Math.max(...hist.map(x => x[i])) - Math.min(...hist.map(x => x[i]));
  return hist.length > 3 && (span(1) >= MOVE_DEG || span(2) >= MOVE_DEG);
}

function holds(name) {
  if (!S) return false;
  const d = drone();
  const live = !!d && LIVE.includes(d.status);
  const fresh = live && age(d) < 2;
  switch (name) {
    case 'usb_detected': return (S.radio_count || 0) >= 1;
    case 'assigned_drone_connected': return live;
    case 'telemetry_received': return fresh;
    case 'telemetry_changed': return hold(name, fresh && movement(d));
    case 'battery_read': return fresh && d.vbat > 0;
    case 'flow_deck_detected': return live && Array.isArray(d.decks) && d.decks.some(x => x.id === 'bcFlow2');
    case 'link_quality': return live && d.link != null;
    case 'controller_input': {
      const g = S.gamepad;
      const moved = !!g && (Object.values(g.buttons || {}).some(Boolean) || Object.values(g.axes || {}).some(v => Math.abs(v) > 0.2));
      return hold(name, moved);
    }
    default: return false;
  }
}

function meterValue(key) {
  const d = drone();
  const num = (v, n, u) => (v == null || !isFinite(v) ? '—' : `${v.toFixed(n)}${u}`);
  switch (key) {
    case 'radio_count': return S ? String(S.radio_count || 0) : '—';
    case 'status': return d ? d.status : 'geen drone';
    case 'vbat': return d ? num(d.vbat, 2, ' V') : '—';
    case 'link': return d && d.link != null ? `${Math.round(d.link)} %` : '—';
    case 'roll': return d ? num(d.roll, 1, '°') : '—';
    case 'pitch': return d ? num(d.pitch, 1, '°') : '—';
    case 'yaw': return d ? num(d.yaw, 1, '°') : '—';
    case 'decks': return d && Array.isArray(d.decks) ? (d.decks.map(x => x.id).join(', ') || 'geen') : '—';
    case 'telemetry_age': return d ? num(age(d), 1, ' s') : '—';
    default: return '—';
  }
}

const LABELS = { radio_count: 'Crazyradio', status: 'Drone', vbat: 'Accu', link: 'Link quality', roll: 'Roll', pitch: 'Pitch',
                 yaw: 'Yaw', decks: 'Decks', telemetry_age: 'Telemetry' };

// ---------------------------------------------------------------- voortgang

async function save(l, s, st) {
  const m = mode();
  const mine = (progress[m][l.lesson_id] = progress[m][l.lesson_id] || {});
  if (st) mine[s.id] = st; else delete mine[s.id];
  try {
    const r = await fetch('/api/cursus/voortgang', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: m, lesson: l.lesson_id, step: s.id, status: st }) });
    const j = await r.json();
    saveFail = !j.ok;
  } catch (e) { saveFail = true; }
  draw();
}

function done(l, s) { stay = false; doneAt = performance.now(); return save(l, s, 'gedaan'); }

function go(n) {
  const l = lesson();
  if (!l || n < 0 || n >= l.steps.length) return;
  const target = l.steps[n];
  if (n < si && target.kind !== 'uitleg' && status(l, target)) save(l, target, null);   // terug = opnieuw doen
  stay = n < si; si = n; doneAt = status(l, target) ? performance.now() : 0; msg = '';
  draw();
}

function firstBlocked(l) {
  const i = l.steps.findIndex(s => !settled(l, s));
  return i < 0 ? l.steps.length - 1 : i;
}

// Elke state-tik: stap afvinken na STABLE_S, wegvallen van een toestand ongeldig maken, daarna eventueel doorgaan.
function tick() {
  const l = lesson();
  if (!l || sim === null || !S) return;
  const now = performance.now();
  for (const s of l.steps) {
    if (!s.event || handmatig(s)) continue;
    const ok = holds(s.event);
    const key = mode() + s.event;
    if (ok) { since[key] = since[key] || now; dropSince[key] = 0; } else { since[key] = 0; dropSince[key] = dropSince[key] || now; }
    if (status(l, s) === 'gedaan' && data.events[s.event] && !manual.has(l.lesson_id + '/' + s.id) && !ok && now - dropSince[key] > DROP_MS) {
      save(l, s, null);                                  // usb eruit, verbinding weg: de stap geldt niet meer
      msg = 'Een eerdere stap is niet meer geldig: de verbinding is weggevallen.';
    }
  }
  const s = stepOf(l, si);
  if (s && s.event && !handmatig(s) && !status(l, s) && since[mode() + s.event] && now - since[mode() + s.event] >= data.stable_s * 1000) done(l, s);
  if (s && s.veilig_doorgaan && status(l, s) === 'gedaan' && !stay && doneAt && now - doneAt >= data.auto_next_s * 1000
      && si < l.steps.length - 1 && holds(s.event)) go(si + 1);
  updateMeter();
}

// ---------------------------------------------------------------- tekenen

function railIcon(l, s) {
  const st = status(l, s);
  return st === 'gedaan' ? '✓' : st === 'overgeslagen' ? '↷' : s.kind === 'uitleg' ? '·' : '○';
}

function updateMeter() {
  const box = root.querySelector('.cur-meter');
  const s = stepOf(lesson(), si);
  if (!box || !s) return;
  box.replaceChildren(...s.meter.map(k => h('span', { class: 'cur-m' }, h('span', { class: 'muted' }, LABELS[k] + ': '), meterValue(k))));
}

function stepCard(l, s) {
  const st = status(l, s);
  const card = h('section', { class: 'cur-card' });
  const kindText = { uitleg: 'Uitleg', automatisch: 'Wordt vanzelf herkend', checklist: 'Checklist', veiligheid: 'Veiligheid: altijd zelf bevestigen' }[s.kind];
  card.append(h('div', { class: 'cur-kind muted' }, kindText), h('h2', {}, s.titel));
  for (const m of s.media) {
    const url = mediaUrl(l.lesson_id, m.src);
    card.append(m.type === 'video'
      ? h('video', { class: 'cur-media', src: url, controls: true, preload: 'none', playsinline: true, 'aria-label': m.alt })
      : h('img', { class: 'cur-media', src: url, alt: m.alt, loading: 'lazy' }));
  }
  if (s.tekst) card.append(markdown(s.tekst));
  if (s.kind === 'checklist') {
    const key = l.lesson_id + '/' + s.id;
    const boxes = (ticked[key] = ticked[key] || s.items.map(() => !!st));
    card.append(h('ul', { class: 'cur-checks' }, s.items.map((it, i) => h('li', {}, h('label', {},
      h('input', { type: 'checkbox', checked: boxes[i], disabled: !!st, onchange: e => { boxes[i] = e.target.checked; draw(); } }), ' ', it)))));
  }
  if (s.hints.length) card.append(h('details', { class: 'cur-hints' }, h('summary', {}, 'Hint'), s.hints.map(x => h('p', {}, x))));
  if (s.meter.length) card.append(h('div', { class: 'cur-meter' }));
  const bar = h('div', { class: 'cur-bar' });
  const stateText = st === 'gedaan' ? '✓ Gedaan' : st === 'overgeslagen' ? '↷ Overgeslagen' : s.kind === 'uitleg' ? '' : '○ Nog niet gedaan';
  bar.append(h('span', { class: 'cur-state' + (st === 'gedaan' ? ' ok' : '') }, stateText));
  if (!st && s.kind === 'automatisch') bar.append(h('span', { class: 'muted' }, s.event ? `Wacht op: ${s.event.replace(/_/g, ' ')}` : ''));
  if (!st && s.kind === 'checklist') {
    const all = (ticked[l.lesson_id + '/' + s.id] || []).every(Boolean);
    bar.append(h('button', { class: 'btn btn-primary btn-sm', disabled: !all, onclick: () => done(l, s) }, 'Alles gecontroleerd'));
  }
  if (!st && s.kind === 'veiligheid') bar.append(h('button', { class: 'btn btn-primary btn-sm', onclick: () => done(l, s) }, 'Ik heb dit zelf gecontroleerd'));
  if (!st && s.kind === 'automatisch') {
    bar.append(h('button', { class: 'btn btn-sm', onclick: () => { manual.add(l.lesson_id + '/' + s.id); done(l, s); } }, 'Zelf afvinken'));
    bar.append(h('button', { class: 'btn btn-ghost btn-sm', onclick: () => save(l, s, 'overgeslagen') }, 'Overslaan'));
  }
  if (s.veilig_doorgaan && st === 'gedaan' && !stay && si < l.steps.length - 1) {
    bar.append(h('span', { class: 'cur-auto' }, 'Gaat automatisch door'),
      h('button', { class: 'btn btn-sm', onclick: () => go(si + 1) }, 'Nu door'),
      h('button', { class: 'btn btn-ghost btn-sm', onclick: () => { stay = true; draw(); } }, 'Blijf hier'));
  }
  card.append(bar);
  const nav = h('div', { class: 'cur-bar' },
    h('button', { class: 'btn btn-ghost btn-sm', disabled: si === 0, onclick: () => go(si - 1) }, '← Vorige'),
    h('button', { class: 'btn btn-sm', disabled: si >= l.steps.length - 1 || !settled(l, s), onclick: () => go(si + 1) }, 'Volgende →'));
  if (!settled(l, s) && si < l.steps.length - 1) nav.append(h('span', { class: 'muted' }, 'Rond deze stap eerst af.'));
  card.append(nav);
  if (msg) card.append(h('p', { class: 'cur-msg' }, msg));
  if (saveFail) card.append(h('p', { class: 'cur-msg' }, 'Voortgang kon niet worden opgeslagen.'));
  return card;
}

function draw() {
  if (!root) return;
  if (!data.lessen.length) {
    root.replaceChildren(h('div', { class: 'cur-empty muted' }, 'Geen lessen gevonden. Maak ze met: python tools/maak_cursus.py'));
    return;
  }
  const l = lesson();
  const side = h('aside', { class: 'cur-side' },
    h('div', { class: 'cur-title' }, 'Les ', h('span', { class: 'cur-proto' }, 'prototype')),
    h('div', { class: 'cur-badge' }, sim ? 'Simulatie' : 'Echte drone', ' (voortgang apart)'),
    h('div', { class: 'cur-lessons' }, data.lessen.map((x, i) => {
      const n = x.steps.filter(s => status(x, s)).length;
      return h('button', { class: 'cur-lesbtn' + (i === li ? ' active' : ''), onclick: () => { li = i; si = Math.min(firstBlocked(x), x.steps.length - 1); stay = false; doneAt = 0; msg = ''; draw(); } },
        h('span', {}, x.titel), h('span', { class: 'muted' }, `${n}/${x.steps.length}`));
    })),
    h('ol', { class: 'cur-rail' }, l.steps.map((s, i) => h('li', {},
      h('button', { class: 'cur-step' + (i === si ? ' active' : ''), disabled: i > firstBlocked(l), onclick: () => go(i) },
        h('span', { class: 'cur-ic' }, railIcon(l, s)), ' ', s.titel)))));
  root.replaceChildren(side, h('div', { class: 'cur-main' }, stepCard(l, l.steps[si])));
  updateMeter();
}

// ---------------------------------------------------------------- start

function connect() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onclose = () => { S = null; setTimeout(connect, 1500); };
  ws.onmessage = e => {
    let m; try { m = JSON.parse(e.data); } catch (x) { return; }
    if (m.type === 'config') { const first = sim === null; sim = !!m.sim; if (first) draw(); }
    else if (m.type === 'state') { S = m; tick(); }
  };
}

async function load() {
  try {
    data = await (await fetch('/api/cursus')).json();
    progress = await (await fetch('/api/cursus/voortgang')).json();
  } catch (e) { data = { lessen: [], events: {}, stable_s: 2, auto_next_s: 10 }; }
  if (data.lessen.length) si = Math.min(firstBlocked(data.lessen[0]), data.lessen[0].steps.length - 1);
  draw();
}

document.querySelector('.tabs button[data-view="les"]')?.addEventListener('click', async () => {
  try { progress = await (await fetch('/api/cursus/voortgang')).json(); } catch (e) { /* oude voortgang blijft */ }
  draw();
});
load();
connect();
