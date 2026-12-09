// Waarschuwing voor een lege accu: alleen een band op het scherm. Geen geluid en geen actie op de drone.
// Alles wat je wilt aanpassen staat hier bovenaan.
// De waarschuwing gaat op de ruwe spanning (niet op het geschatte percentage): zo verberg je nooit een echt lege accu.
// Een niveau gaat pas aan (of uit) als de spanning HOLD_MS aaneengesloten onder (of boven) de grens zat.
export const LOW_V = 3.50;   // V, onder deze spanning: "bijna leeg" (tijdens het vliegen zakt de spanning kort door de belasting)
export const EMPTY_V = 3.35; // V, onder deze spanning: "leeg"
const CLEAR_V = 3.55;     // V, de waarschuwing verdwijnt pas boven deze spanning (voorkomt flikkeren)
const HOLD_MS = 1500;     // ms, zo lang moet de spanning laag (of weer goed) blijven
const TEXT_LOW = 'Accu bijna leeg: land de drone en laad de accu op of vervang hem.';
const TEXT_EMPTY = 'Accu leeg: laad de accu op in het laadstation of vervang hem. Een drone met een buzzer gaat nu piepen.';

const band = document.getElementById('accu-warn');
const level = {};        // drone -> 0 (geen), 1 (bijna leeg), 2 (leeg): wat nu geldt, met hysterese
const closed = {};       // drone -> niveau dat de gebruiker heeft gesloten

const pending = {};      // drone -> { to, since }: een nieuw niveau dat nog HOLD_MS moet standhouden

function wanted(prev, v) {
  if (v < EMPTY_V) return 2;
  if (v < LOW_V) return Math.max(prev, 1);
  return prev && v < CLEAR_V ? prev : 0;           // tussen LOW_V en CLEAR_V blijft een lopende waarschuwing staan
}

function levelFor(n, prev, v, now) {
  const to = wanted(prev, v);
  if (to === prev) { delete pending[n]; return prev; }
  if (!pending[n] || pending[n].to !== to) pending[n] = { to, since: now };
  if (now - pending[n].since < HOLD_MS) return prev;
  delete pending[n];
  return to;
}

// drones: { naam: { live, volt } } met volt de ruwe accuspanning in V
export function updateBatteryWarning(drones) {
  if (!band) return;
  const names = Object.keys(drones);
  for (const n of names) {
    const d = drones[n];
    if (d.live && !Number.isFinite(d.volt)) continue;     // ongeldige meting (NaN, ontbreekt): niets veranderen
    if (!d.live) delete pending[n];
    level[n] = d.live ? levelFor(n, level[n] || 0, d.volt, Date.now()) : 0;
    if (level[n] === 0) closed[n] = 0;                  // weer in orde: sluiten vergeten
  }
  for (const n of names) if (closed[n] && level[n] > closed[n]) closed[n] = 0;   // verslechterd: komt terug
  const rows = names.filter(n => level[n] > 0 && !(closed[n] >= level[n]));
  const multi = names.length > 1;
  const key = '#' + rows.map(n => n + level[n]).join('|');
  if (band.dataset.key === key) return;                 // niets veranderd: niet opnieuw opbouwen
  band.dataset.key = key;
  band.replaceChildren(...rows.map(n => {
    const row = document.createElement('div');
    row.className = 'accu-row' + (level[n] === 2 ? ' empty' : '');
    row.setAttribute('role', 'alert');
    const t = document.createElement('span');
    t.className = 'accu-text';
    t.textContent = (multi ? `Drone ${n}: ` : '') + (level[n] === 2 ? TEXT_EMPTY : TEXT_LOW);
    const x = document.createElement('button');
    x.className = 'btn btn-ghost btn-sm';
    x.textContent = '✕';
    x.title = 'Sluiten';
    x.setAttribute('aria-label', 'Waarschuwing sluiten');
    x.onclick = () => { closed[n] = level[n]; band.dataset.key = ''; updateBatteryWarning(last); };
    row.append(t, x);
    return row;
  }));
  band.classList.toggle('hidden', rows.length === 0);
  document.documentElement.style.setProperty('--accu-h', rows.length ? band.offsetHeight + 'px' : '0px');
}
let last = {};
export const feedBatteryWarning = d => { last = d; updateBatteryWarning(d); };
