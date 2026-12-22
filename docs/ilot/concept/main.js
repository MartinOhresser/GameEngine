// Runs one concept scene: ?scene=1|2|3, &frames=N (frames rendered before the capture), &save=1
// (POST the picture, HUD included, to the local server), &hud=0 (without HUD), &t=<seconds>.
// Frames are rendered in a plain loop, so that a tab in the background renders as well.
import { W, H } from './common.js';

const q = new URLSearchParams(location.search);
const which = q.get('scene') ?? '2';
const frames = Number(q.get('frames') ?? 30);
const status = document.getElementById('status');
const say = (s) => { status.textContent = s; document.title = s; };

try {
  const mod = await import(`./scene${which}.js`);
  const scene = await mod.build();
  await scene.world.ready;
  const hud = document.getElementById('hud').getContext('2d');
  hud.clearRect(0, 0, W, H);
  if (q.get('hud') !== '0') scene.hud(hud);
  const t0 = Number(q.get('t') ?? 12);
  for (let n = 0; n < frames; n += 1) scene.world.frame(t0 + n / 60);
  if (q.get('save') === '1') {
    const out = document.createElement('canvas');
    out.width = W; out.height = H;
    const g = out.getContext('2d');
    g.drawImage(document.getElementById('gl'), 0, 0, W, H);
    g.drawImage(document.getElementById('hud'), 0, 0, W, H);
    const r = await fetch(`/save?name=${scene.name}${q.get('hud') === '0' ? '-nohud' : ''}.png`, { method: 'POST', body: out.toDataURL('image/png') });
    say(await r.text());
  } else {
    say(`rendered ${which}`);
  }
} catch (e) {
  say(`error: ${e.message}`);
  console.error(e);
}
