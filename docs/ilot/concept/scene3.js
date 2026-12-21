// Ilot, concept 3: the end of the game at dusk. From the porch of the first cabin, the island
// grown into a city on reclaimed land, its lights in the bay, wind turbines out at sea.
import {
  THREE, makeWorld, mat, glow, mesh, box, beam, terrain, instanced, tf, lumpy, treeParts, rng, fbm, ss, gauss,
  jitterColor, hull, palm, panel, text, compass, prompt, crosshair, W, H,
} from './common.js';

const platform = (x, z) => ss(-12, 4, x) * (1 - ss(250, 268, x)) * ss(-575, -560, z) * (1 - ss(-392, -378, z));
function height(x, z) {
  // The headland of the cabin, in front.
  let h = 4.5 * gauss(x + 2, z - 6, 14) + 3 * gauss(x + 20, z - 2, 16) - 5;
  h = Math.max(h, -6);
  // The old island, left and behind.
  h = Math.max(h, 52 * gauss(x + 140, z + 470, 80) + 30 * gauss(x + 50, z + 600, 70) + 34 * gauss(x - 170, z + 680, 100) + 16 * gauss(x + 210, z + 330, 50) - 4);
  const land = ss(-1, 4, h);
  h += (fbm(x * 0.03, z * 0.03) - 0.5) * 6 * land;
  // Reclaimed land, flat behind its sea wall.
  const p = platform(x, z);
  h = Math.max(h, h * (1 - p) + 2.6 * p);
  return h;
}
function colorAt(x, y, z, ny) {
  const n = fbm(x * 0.1, z * 0.1);
  if (platform(x, z) > 0.6 && y < 3.2) return n > 0.5 ? 0x5a5c62 : 0x52545a;
  if (y < 0.6) return 0x7c6e5a;
  if (ny < 0.7) return n > 0.5 ? 0x5e5850 : 0x544e46;
  return n > 0.6 ? 0x3e5c34 : n > 0.35 ? 0x36522e : 0x2f4a2a;
}

function windowTexture(seed, warm) {
  const r = rng(seed);
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const g = c.getContext('2d');
  g.fillStyle = '#05070a'; g.fillRect(0, 0, 256, 256);
  const cells = 8, cw = 256 / cells;
  for (let i = 0; i < cells; i += 1) for (let j = 0; j < cells; j += 1) {
    const on = r();
    if (on < 0.64) continue;
    const t = r();
    g.fillStyle = warm ? (t < 0.75 ? '#ffcf8a' : '#ffe6c0') : (t < 0.5 ? '#ffd9a0' : t < 0.85 ? '#cfe4ff' : '#9fd0ff');
    g.globalAlpha = 0.2 + (on - 0.64) * 2;
    g.fillRect(i * cw + 4, j * cw + 6, cw - 8, cw - 12);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
function tower(g, x, y, z, w, d, h, material, ry = 0) {
  const geo = new THREE.BoxGeometry(w, h, d);
  const uv = geo.attributes.uv;
  // faces: +x, -x, +y, -y, +z, -z, 4 vertices each
  for (let f = 0; f < 6; f += 1) {
    const su = (f < 2 ? d : w) / 24, sv = (f === 2 || f === 3 ? d : h) / 24;
    for (let k = 0; k < 4; k += 1) { const i = f * 4 + k; uv.setXY(i, uv.getX(i) * su, uv.getY(i) * sv); }
  }
  const m = mesh(geo, material, { x, y: y + h / 2, z, ry });
  g.add(m);
  return m;
}
function turbine(g, x, z, h, angle, redLight) {
  const t = new THREE.Group(); t.position.set(x, 0, z); g.add(t);
  t.add(mesh(new THREE.CylinderGeometry(0.9, 1.7, h, 10), mat(0xd8dbe0, { r: 0.5 }), { y: h / 2 }));
  t.add(box(2, 2, 5, mat(0xd8dbe0, { r: 0.5 }), { y: h + 0.6, z: -0.6 }));
  const hub = new THREE.Group(); hub.position.set(0, h + 0.6, 2.2); t.add(hub);
  for (let k = 0; k < 3; k += 1) {
    const b = new THREE.Group(); b.rotation.z = angle + k * Math.PI * 2 / 3; hub.add(b);
    b.add(box(1.2, h * 0.55, 0.25, mat(0xe8ebf0, { r: 0.45 }), { y: h * 0.28 }));
  }
  t.add(mesh(new THREE.SphereGeometry(0.6, 8, 6), redLight, { y: h + 2.0, cast: false }));
}

export async function build() {
  const world = makeWorld({
    sunElevation: -0.6, sunAzimuth: 168, exposure: 0.95, turbidity: 9, rayleigh: 2.8, mie: 0.008, mieG: 0.9,
    sunColor: 0xff8a5a, sunIntensity: 0.9, hemiSky: 0x6070a8, hemiGround: 0x3a2e3a, hemiIntensity: 0.55,
    fogColor: 0x5a4a66, fogNear: 300, fogFar: 1800, waterColor: 0x0d2436, waterAlpha: 0.97, distortion: 1.2, waterSize: 1.6,
    waterSunColor: 0xff9a6a, shadowFocus: new THREE.Vector3(0, 0, -10), shadowRadius: 50, bloom: 0.55, bloomRadius: 0.7, bloomThreshold: 0.82,
    lift: [0.03, 0.02, 0.07], gain: [1.03, 0.98, 1.04], saturation: 1.15, contrast: 1.08, vignette: 0.4, fov: 58, envIntensity: 0.35,
  });
  const { scene, camera } = world;
  const g = new THREE.Group(); scene.add(g);
  const r = rng(77);

  g.add(terrain(height, colorAt, { x0: -380, x1: 460, z0: -820, z1: 40, nx: 380, nz: 380 }));

  // The sea wall around the reclaimed land, with its row of lights.
  const concrete = mat(0x7a7c82, { r: 0.8 });
  g.add(box(268, 4.2, 3, concrete, { x: 128, y: 0.6, z: -380 }));
  g.add(box(3, 4.2, 190, concrete, { x: 262, y: 0.6, z: -474 }));
  const lampMat = glow(0xffd8a0, 7);
  for (let x = -6; x <= 258; x += 7) g.add(mesh(new THREE.SphereGeometry(0.5, 8, 6), lampMat, { x, y: 3.8, z: -379, cast: false }));

  // Towers: a business district rising to a crown in the middle of the platform.
  const towers = [windowTexture(1, false), windowTexture(2, false), windowTexture(3, true)];
  const glass = towers.map((t, i) => new THREE.MeshStandardMaterial({ color: [0x1a2230, 0x222a36, 0x2a241f][i], roughness: 0.22, metalness: 0.75, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: 0.85 }));
  const neon = [glow(0xff3aa8, 9), glow(0x35e0ff, 9), glow(0xffa030, 9), glow(0x9a6aff, 9)];
  const red = glow(0xff2a1a, 10);
  for (let i = 0; i < 95; i += 1) {
    const x = 6 + r() * 248, z = -560 + r() * 170;
    const c = gauss(x - 120, z + 480, 85);
    const hgt = 12 + 105 * c * (0.5 + r() * 0.7) + r() * 16;
    const w = 10 + r() * 14, d = 10 + r() * 14;
    tower(g, x, 2.6, z, w, d, hgt, glass[i % 3], (r() - 0.5) * 0.2);
    if (hgt > 70 && r() < 0.6) g.add(mesh(new THREE.SphereGeometry(0.7, 8, 6), red, { x, y: 2.6 + hgt + 1.5, z, cast: false }));
    if (r() < 0.35) g.add(box(w * 0.7, 1.4, 0.3, neon[i % 4], { x, y: 6 + r() * 8, z: z + d / 2 + 0.3, cast: false }));
  }
  // The headquarters: the tallest, with a crown of light and the player's name in neon.
  {
    const x = 132, z = -466;
    tower(g, x, 2.6, z, 24, 24, 150, glass[0]);
    tower(g, x, 152.6, z, 16, 16, 20, glass[1]);
    g.add(mesh(new THREE.ConeGeometry(8, 28, 4), mat(0x2a3040, { r: 0.3, m: 0.8 }), { x, y: 186, z, ry: Math.PI / 4 }));
    g.add(beam(new THREE.Vector3(x, 198, z), new THREE.Vector3(x, 214, z), 0.4, mat(0xb0b4bc, { m: 0.8, r: 0.3 })));
    g.add(mesh(new THREE.SphereGeometry(1.2, 10, 8), red, { x, y: 215, z, cast: false }));
    for (const yy of [152, 172]) g.add(box(25, 0.7, 25, neon[1], { x, y: yy, z, cast: false }));
    g.add(box(20, 4, 0.6, neon[2], { x, y: 136, z: z + 12.4, cast: false }));
  }
  // Cranes in the port and lit boats in the bay.
  const orange = mat(0xd8742a, { r: 0.6 });
  for (const [x, z] of [[214, -392], [236, -400]]) {
    g.add(box(2, 48, 2, orange, { x, y: 26, z }));
    g.add(box(46, 2, 2, orange, { x: x - 12, y: 50, z, ry: 0.4 }));
  }
  for (let k = 0; k < 9; k += 1) {
    const bx = -60 + r() * 280, bz = -80 - r() * 280;
    const b = new THREE.Group(); b.position.set(bx, -0.4, bz); b.rotation.y = r() * 6; g.add(b);
    b.add(mesh(hull(7, 2.4, 1.4, -3.5, 3.5), mat(0xe8e6e0, { r: 0.5 })));
    b.add(box(2.6, 1.3, 1.7, mat(0xdad8d2), { x: -0.6, y: 2.1 }));
    b.add(mesh(new THREE.SphereGeometry(0.25, 8, 6), lampMat, { x: 1.5, y: 2.2, cast: false }));
  }
  // The bridge from the old island to the new land.
  {
    const deck = mat(0x8a8c92, { r: 0.6 });
    const z = -405;
    g.add(box(170, 1.6, 7, deck, { x: -95, y: 14, z, ry: 0.0 }));
    for (const x of [-170, -120, -70, -20]) g.add(box(3, 18, 5, deck, { x, y: 5, z }));
    for (let x = -178; x <= -12; x += 5) g.add(mesh(new THREE.SphereGeometry(0.4, 6, 5), glow(0xbfe0ff, 7), { x, y: 15.6, z: z + 3.2, cast: false }));
  }
  // Old town on the hills, warm windows.
  const warm = new THREE.MeshStandardMaterial({ color: 0x8a7a68, roughness: 0.8, emissive: 0xffffff, emissiveMap: towers[2], emissiveIntensity: 0.7 });
  for (let i = 0; i < 160; i += 1) {
    const x = -260 + r() * 250, z = -620 + r() * 260;
    const y = height(x, z);
    if (y < 4 || y > 45 || platform(x, z) > 0.1) continue;
    tower(g, x, y - 1, z, 6 + r() * 6, 5 + r() * 5, 5 + r() * 7, warm, r() * 3);
  }
  // Wind turbines out at sea, on the right.
  for (let k = 0; k < 8; k += 1) turbine(g, 230 + k * 42 + r() * 20, -260 - k * 55 - r() * 30, 70, r() * 3, red);

  // The first lighthouse, still on its rock in the bay.
  {
    const x = -70, z = -210;
    g.add(mesh(lumpy(new THREE.DodecahedronGeometry(8, 1), 2, 4), mat(0x4e4a46), { x, y: -2, z, s: [1.4, 0.7, 1.2] }));
    g.add(mesh(new THREE.CylinderGeometry(1.8, 2.6, 16, 12), mat(0xe8e4dc), { x, y: 11, z }));
    g.add(mesh(new THREE.CylinderGeometry(1.3, 1.3, 2, 10), glow(0xfff0c8, 10), { x, y: 20, z, cast: false }));
    g.add(mesh(new THREE.ConeGeometry(1.8, 2, 10), mat(0x9a3028), { x, y: 22, z }));
  }

  // Trees on the hills and around the cabin.
  const T = treeParts();
  const crowns = [];
  for (let i = 0; i < 3000; i += 1) {
    const x = -360 + r() * 420, z = -800 + r() * 820;
    const y = height(x, z);
    if (y < 3 || y > 80 || platform(x, z) > 0.05) continue;
    const s = 0.9 + r();
    crowns.push(tf(x, y + 2.4 * s, z, 2.3 * s, 2.6 * s, 2.3 * s, r() * 6));
  }
  g.add(instanced([{ geo: T.crown, mat: mat(0xffffff) }], crowns, [(i) => jitterColor(0x2e4a2a, 0.35, rng(i + 2))]));

  // The cabin's porch, where the player stands.
  const wood = mat(0x6a5644), woodDark = mat(0x4a3c30);
  const py = height(0, 6) + 0.6;
  for (let k = 0; k < 9; k += 1) g.add(box(0.5, 0.1, 7, k % 3 === 0 ? woodDark : wood, { x: -2.2 + k * 0.55, y: py, z: 4 }));
  for (const x of [-2.4, 2.4]) g.add(box(0.18, 1.3, 0.18, woodDark, { x, y: py + 0.65, z: 0.6 }));
  g.add(box(5.2, 0.6, 0.3, woodDark, { x: 0, y: py - 0.25, z: 0.6 }));
  g.add(box(5, 0.12, 0.14, woodDark, { x: 0, y: py + 1.2, z: 0.6 }));
  g.add(box(5, 0.09, 0.1, woodDark, { x: 0, y: py + 0.62, z: 0.6 }));
  // the old rod leaning on the rail, a lantern on the post, the roof's edge above
  // the cabin's wall on the left, its window still lit, and the old rod against it
  g.add(box(0.3, 3.4, 8, woodDark, { x: -3.0, y: py + 1.7, z: 2.0 }));
  for (let k = 0; k < 6; k += 1) g.add(box(0.34, 0.06, 8, wood, { x: -3.0, y: py + 0.4 + k * 0.55, z: 2.0, cast: false }));
  g.add(box(0.1, 0.8, 0.9, glow(0xffb468, 1.1), { x: -2.84, y: py + 1.9, z: -0.2, cast: false }));
  for (const [yy, zz, hh, dd] of [[1.9, -0.2, 0.06, 0.95], [1.9, -0.2, 0.86, 0.06]]) g.add(box(0.12, hh, dd, woodDark, { x: -2.83, y: py + yy, z: zz, cast: false }));
  g.add(beam(new THREE.Vector3(-2.7, py, -1.6), new THREE.Vector3(-2.85, py + 3.2, -1.2), 0.016, mat(0x3d2818)));
  g.add(palm(-6, height(-6, -9) , -9, { h: 11, lean: 5, ry: -0.9, trunk: mat(0x4a3e34), frond: mat(0x243c24, { extra: { side: THREE.DoubleSide } }), nut: mat(0x3a2c20), seed: 12 }));
  g.add(box(0.3, 0.4, 0.3, glow(0xffb060, 5), { x: -2.4, y: py + 1.55, z: 0.6, cast: false }));
  const ll = new THREE.PointLight(0xffa050, 5, 8, 1.6); ll.position.set(-2.4, py + 1.6, 0.9); scene.add(ll);
  // a palm leaning over the porch, rocks and grass below it
  g.add(palm(-7, height(-7, 2), 2, { h: 10, lean: 3.5, ry: -0.4, trunk: mat(0x5a4c40), frond: mat(0x2f4f2e, { extra: { side: THREE.DoubleSide } }), nut: mat(0x3a2c20), seed: 9 }));
  const rocks = [];
  for (let i = 0; i < 80; i += 1) {
    const x = -40 + r() * 80, z = -40 + r() * 26;
    const y = height(x, z);
    if (y > 1.2 || y < -2) continue;
    const s = 0.4 + r() * 1.4;
    rocks.push(tf(x, y, z, s * 1.4, s * 0.8, s, r() * 6, r(), r()));
  }
  g.add(instanced([{ geo: lumpy(new THREE.DodecahedronGeometry(1, 0), 0.3, 6), mat: mat(0xffffff) }], rocks, [(i) => jitterColor(0x5a544e, 0.3, rng(i))]));

  camera.position.set(0.3, py + 1.7, 3.4);
  camera.lookAt(40, 34, -470);
  return { world, name: 'ilot-3-empire', hud };
}

function hud(ctx) {
  panel(ctx, 32, 28, 720, 62, 31);
  [['💰', '412,6 Md'], ['📈', '+2,3 %/j'], ['🏙️', '20 400 hab.'], ['⚡', '98 % vert']].forEach(([icon, n], i) => {
    text(ctx, icon, 64 + i * 176, 60, { size: 26, shadow: false });
    text(ctx, n, 94 + i * 176, 61, { size: 22, weight: 600 });
  });
  text(ctx, 'Le numérique', W - 44, 50, { size: 30, weight: 700, align: 'right', color: '#ffe2ad' });
  text(ctx, "Empereur de l'archipel", W - 44, 86, { size: 21, align: 'right' });
  text(ctx, 'An 214 · 20 h 05', W - 44, 114, { size: 19, align: 'right', color: '#e8e2d6cc' });
  panel(ctx, W - 444, 142, 412, 96, 16);
  text(ctx, '◆ Devenir la 1ʳᵉ fortune du monde', W - 422, 170, { size: 22, weight: 600, color: '#ffe2ad' });
  text(ctx, 'Classement : 2ᵉ · encore 18,4 Md', W - 422, 200, { size: 19 });
  ctx.fillStyle = 'rgba(255,255,255,0.18)'; ctx.beginPath(); ctx.roundRect(W - 422, 216, 368, 8, 4); ctx.fill();
  ctx.fillStyle = '#ffcf7a'; ctx.beginPath(); ctx.roundRect(W - 422, 216, 368 * 0.957, 8, 4); ctx.fill();
  compass(ctx, W / 2, 30, 12);
  crosshair(ctx);
  prompt(ctx, 'E', "S'asseoir et regarder la nuit tomber", W / 2, H - 96);
}
