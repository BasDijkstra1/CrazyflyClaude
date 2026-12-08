// BETA: camerabeeld van het AI-deck onderin de 3D-weergave. Alleen actief als het aan staat in Instellingen.
// Het paneel haalt zelf beelden op (hoogstens ~15 per seconde); de 3D-weergave en de besturing merken er niets van.
const FRAME_MS = 66;      // ~15 beelden per seconde
const STATUS_MS = 1000;
const $ = id => document.getElementById(id);

export function initAideck() {
  const panel = $('aideck-panel'), img = $('aideck-img'), msg = $('aideck-msg');
  if (!panel) return;
  let timer = null, busy = false, seq = -1;

  $('aideck-toggle').addEventListener('click', () => {
    const collapsed = panel.classList.toggle('collapsed');
    $('aideck-toggle').setAttribute('aria-expanded', String(!collapsed));
  });

  async function frame() {
    if (busy || panel.classList.contains('collapsed') || document.hidden) return;
    busy = true;
    try {
      const r = await fetch('/api/aideck/frame', { cache: 'no-store' });
      if (r.status === 200) {
        const url = URL.createObjectURL(await r.blob());
        const old = img.src;
        img.src = url;
        img.hidden = false;
        if (old.startsWith('blob:')) URL.revokeObjectURL(old);
      }
    } catch (e) { /* geen beeld: stil verder */ }
    busy = false;
  }

  async function status() {
    try {
      const s = await (await fetch('/api/aideck/status', { cache: 'no-store' })).json();
      panel.classList.toggle('hidden', !s.enabled);
      if (!s.enabled) { img.hidden = true; return; }
      const live = s.state === 'connected' && s.seq !== seq;
      seq = s.seq;
      if (!live) img.hidden = true;
      msg.textContent = s.note || 'Geen AI deck verbinding';
      const cs = $('cam-status');
      if (cs) cs.textContent = s.state === 'off' ? 'Camera staat uit' : `${msg.textContent}${s.state === 'connected' ? ` (${s.fps} fps)` : ''}`;
      $('aideck-stats').textContent = s.state === 'connected' ? `${s.fps} fps · gemist ${s.missed}`
        : s.state === 'linked' ? `${s.bytes} bytes` : '';
    } catch (e) { /* server weg: de rest van de app meldt dat al */ }
  }

  status();
  document.addEventListener('aideck-refresh', status);
  setInterval(status, STATUS_MS);
  timer = setInterval(frame, FRAME_MS);
}
