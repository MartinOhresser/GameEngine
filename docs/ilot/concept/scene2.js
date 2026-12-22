// Ilot, concept 2: the iron age village at the golden hour, seen from the end of a pier.
import {
  THREE, mergeGeometries, makeWorld, mat, glow, mesh, box, beam, gableRoof, terrain, instanced, tf, lumpy,
  treeParts, smoke, motes, rng, fbm, ss, gauss, jitterColor, deg, panel, text, compass, prompt, crosshair, W, H,
} from './common.js';

// ---------------------------------------------------------------- the island
const inFields = (x, z) => ss(18, 30, x) * (1 - ss(82, 95, x)) * ss(-92, -80, z) * (1 - ss(-30, -20, z));
function height(x, z) {
  const dx = x / 155, dz = (z + 85) / 100;
  const r = Math.hypot(dx, dz);
  let h = 12 * (1 - ss(0.55, 1.02, r)) - 6 * ss(0.92, 1.35, r);
  h += 26 * gauss(x + 22, z + 128, 38) + 62 * gauss(x - 85, z + 190, 58) + 40 * gauss(x + 125, z + 175, 48);
  h += 18 * gauss(x - 58, z + 62, 30);
  // The lighthouse point, on the left.
  h += 9 * gauss(x + 57, z + 8, 13) + 6 * gauss(x + 50, z - 4, 18);
  const land = ss(-2, 5, h);
  h += (fbm(x * 0.035, z * 0.035) - 0.5) * 6 * land;
  const f = inFields(x, z);
  if (f > 0) h = h * (1 - f) + (Math.floor(h / 1.7) * 1.7 + 0.2) * f;
  return h;
}
function colorAt(x, y, z, ny) {
  const n = fbm(x * 0.08, z * 0.08);
  if (y < 0.4) return n > 0.5 ? 0xc8b48a : 0xbfa982;
  if (y < 1.8) return n > 0.5 ? 0xe6d3a3 : 0xdcc897;
  if (ny < 0.7 || y > 52) return n > 0.5 ? 0x8d8478 : 0x7b7368;
  const f = inFields(x, z);
  if (f > 0.5 && ny > 0.9) {
    const step = Math.floor(y / 1.7) + Math.floor(x / 14);
    return [0xd8b04a, 0x8bab4c, 0xe0c060, 0x6e9440, 0xc99a3e][((step % 5) + 5) % 5];
  }
  if (y > 30) return n > 0.5 ? 0x8f9c58 : 0x7d8a4c;
  return n > 0.62 ? 0x8fae4c : n > 0.4 ? 0x77a043 : 0x67913d;
}

// ---------------------------------------------------------------- buildings
const M = {
  stone: mat(0xb3a894), stoneDark: mat(0x8c8273), plaster: mat(0xeadfc8), plaster2: mat(0xe5cfa8),
  timber: mat(0x4e3524), wood: mat(0x8a6444), woodLight: mat(0x8f7a62), plank: mat(0x6c5948),
  terracotta: mat(0xa9583b), slate: mat(0x5d6470), thatch: mat(0xb89654), red: mat(0xa8322c),
  white: mat(0xf1ede4), black: mat(0x2b2622), door: mat(0x4a3020),
  window: glow(0xffa24a, 3.2), lamp: glow(0xffc070, 3.5), lens: glow(0xfff0c8, 8),
  cloth: [mat(0xb8402e), mat(0x2f6a8a), mat(0xd9a640), mat(0x6c8a3c)],
  skin: mat(0xc58f68), metal: mat(0x6f6a64, { r: 0.4, m: 0.8 }), fish: mat(0xb9c4cc, { r: 0.25, m: 0.7 }),
};

function house(g, x, y, z, ry, { w = 6, d = 5, h = 3.2, roof = M.terracotta, wall = M.plaster, chimney = false, upper = true } = {}) {
  const hs = new THREE.Group();
  hs.position.set(x, y, z); hs.rotation.y = ry;
  hs.add(box(w + 0.4, 2.2, d + 0.4, M.stoneDark, { y: -0.6 }));             // foundation into the slope
  hs.add(box(w, 1.4, d, M.stone, { y: 1.2 }));                              // stone ground floor
  if (upper) {
    hs.add(box(w, h - 1.4, d, wall, { y: 1.9 + (h - 1.4) / 2 }));
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) hs.add(box(0.22, h - 1.4, 0.22, M.timber, { x: sx * w / 2, y: 1.9 + (h - 1.4) / 2, z: sz * d / 2 }));
    hs.add(box(w + 0.1, 0.18, d + 0.1, M.timber, { y: 1.95 }));
    hs.add(box(0.16, h - 1.4, 0.06, M.timber, { y: 1.9 + (h - 1.4) / 2, z: d / 2 + 0.02 }));
  }
  const top = upper ? 1.9 + h - 1.4 : 1.9;
  const roofG = gableRoof(w, d, Math.max(1.6, d * 0.42), 0.45, roof, wall);
  roofG.position.y = top; hs.add(roofG);
  // windows and door on the front (+z) and the side
  hs.add(box(0.9, 1.6, 0.08, M.door, { x: -w * 0.25, y: 1.3, z: d / 2 + 0.03 }));
  const wy = upper ? top - 0.85 : 1.3;
  for (const wx of [w * 0.12, w * 0.34]) hs.add(box(0.7, 0.75, 0.06, M.window, { x: wx, y: wy, z: d / 2 + 0.04, cast: false }));
  hs.add(box(0.06, 0.75, 0.7, M.window, { x: w / 2 + 0.04, y: wy, z: 0, cast: false }));
  if (chimney) hs.add(box(0.7, 2.2, 0.7, M.stone, { x: w * 0.3, y: top + 1.2, z: -d * 0.15 }));
  g.add(hs);
  return hs;
}

function lighthouse(g, x, y, z) {
  const lh = new THREE.Group(); lh.position.set(x, y, z);
  lh.add(mesh(new THREE.CylinderGeometry(3.4, 3.8, 2, 10), M.stoneDark, { y: 1 }));
  lh.add(mesh(new THREE.CylinderGeometry(1.7, 2.6, 15, 14), M.white, { y: 9.5 }));
  for (const [yy, rr] of [[5.5, 2.33], [10.5, 2.0]]) lh.add(mesh(new THREE.CylinderGeometry(rr - 0.12, rr + 0.02, 2.2, 14), M.red, { y: yy }));
  lh.add(mesh(new THREE.CylinderGeometry(2.4, 2.4, 0.35, 14), M.black, { y: 17.1 }));
  lh.add(mesh(new THREE.CylinderGeometry(1.25, 1.25, 1.9, 10), M.lens, { y: 18.2, cast: false }));
  lh.add(mesh(new THREE.ConeGeometry(1.7, 1.8, 10), M.red, { y: 20.0 }));
  const light = new THREE.PointLight(0xffd59a, 60, 40, 1.6); light.position.set(0, 18.2, 0); lh.add(light);
  lh.add(box(1.1, 2, 0.1, M.door, { y: 2.6, z: 2.45 }));
  g.add(lh);
}

function windmill(g, x, y, z, ry, t0) {
  const wm = new THREE.Group(); wm.position.set(x, y, z); wm.rotation.y = ry;
  wm.add(mesh(new THREE.CylinderGeometry(2.1, 3.0, 9, 12), M.plaster, { y: 4.5 }));
  wm.add(mesh(new THREE.ConeGeometry(2.7, 3.2, 12), M.thatch, { y: 10.6 }));
  wm.add(box(1, 1.9, 0.1, M.door, { y: 1, z: 2.9 }));
  const hub = new THREE.Group(); hub.position.set(0, 8.6, 2.5); wm.add(hub);
  for (let i = 0; i < 4; i += 1) {
    const arm = new THREE.Group(); arm.rotation.z = i * Math.PI / 2 + t0;
    arm.add(box(0.28, 8, 0.28, M.timber, { y: 4 }));
    arm.add(box(1.6, 5.6, 0.06, M.plaster2, { x: 0.95, y: 5, cast: true }));
    hub.add(arm);
  }
  g.add(wm);
}

function hull(len, beamW, depth, xa, xb) {
  const geo = new THREE.BoxGeometry(xb - xa, depth, beamW, 26, 6, 10);
  geo.translate((xa + xb) / 2, depth / 2, 0);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i += 1) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const t = x / (len / 2);
    const taper = t > 0 ? 1 - Math.pow(t, 2.2) : 1 - 0.45 * Math.pow(-t, 3);
    const yn = y / depth;
    p.setZ(i, z * Math.max(0.04, taper * (0.22 + 0.78 * Math.sqrt(yn))));
    p.setY(i, y + Math.pow(Math.abs(t), 2.2) * 0.9 * yn);
  }
  geo.computeVertexNormals();
  return geo;
}

function shipInRepair(g, x, z, ry) {
  const sh = new THREE.Group(); sh.position.set(x, -0.6, z); sh.rotation.y = ry;
  const len = 18, bw = 5.6, dp = 3.4;
  sh.add(mesh(hull(len, bw, dp, -len / 2, len * 0.12), M.plank));
  sh.add(box(len * 0.98, 0.35, 0.35, M.timber, { y: 0.15 }));                  // keel
  for (let k = 0; k < 7; k += 1) {                                              // bare ribs
    const xr = len * 0.14 + k * 1.05;
    const t = xr / (len / 2);
    const half = (bw / 2) * Math.max(0.12, 1 - Math.pow(t, 2.2));
    const rib = new THREE.Mesh(new THREE.TorusGeometry(half, 0.12, 4, 10, Math.PI), M.woodLight);
    rib.position.set(xr, dp + Math.pow(t, 2.2) * 0.9, 0);
    rib.rotation.set(0, Math.PI / 2, Math.PI);
    rib.scale.set(1, (dp + 0.3) / half, 1);
    rib.castShadow = true; sh.add(rib);
  }
  sh.add(beam(new THREE.Vector3(len / 2 - 0.2, 0.3, 0), new THREE.Vector3(len / 2 + 0.6, dp + 1.6, 0), 0.18, M.timber));
  sh.add(beam(new THREE.Vector3(-1.5, dp, 0), new THREE.Vector3(-1.5, dp + 11, 0), 0.22, M.wood));    // mast
  sh.add(beam(new THREE.Vector3(-1.5, dp + 8, -3.2), new THREE.Vector3(-1.5, dp + 8, 3.2), 0.12, M.wood));
  // scaffolding on the near side
  for (let k = 0; k < 5; k += 1) {
    const xs = -6 + k * 4;
    sh.add(beam(new THREE.Vector3(xs, -1, 4.2), new THREE.Vector3(xs, dp + 2.4, 4.2), 0.1, M.woodLight));
  }
  sh.add(box(18, 0.12, 1.1, M.plank, { x: 2, y: dp - 0.2, z: 4.0 }));
  sh.add(box(18, 0.12, 1.1, M.plank, { x: 2, y: 1.2, z: 4.0 }));
  g.add(sh);
  return sh;
}

function person(g, x, y, z, color, { ry = 0, scale = 1, carry = false } = {}) {
  const p = new THREE.Group(); p.position.set(x, y, z); p.rotation.y = ry; p.scale.setScalar(scale);
  p.add(mesh(new THREE.CapsuleGeometry(0.28, 0.75, 3, 8), color, { y: 0.78 }));
  p.add(mesh(new THREE.SphereGeometry(0.2, 10, 8), M.skin, { y: 1.55 }));
  p.add(mesh(new THREE.CylinderGeometry(0.3, 0.34, 0.45, 8), color, { y: 0.25 }));
  if (carry) p.add(box(0.6, 0.45, 0.5, M.wood, { y: 1.95 }));
  g.add(p);
}

function lantern(g, world, x, y, z, light) {
  g.add(beam(new THREE.Vector3(x, y - 0.2, z), new THREE.Vector3(x, y + 2.4, z), 0.07, M.timber));
  g.add(box(0.7, 0.08, 0.08, M.timber, { x: x + 0.3, y: y + 2.4, z }));
  g.add(box(0.28, 0.38, 0.28, M.lamp, { x: x + 0.55, y: y + 2.1, z, cast: false }));
  if (light) {
    const l = new THREE.PointLight(0xffb060, 7, 11, 1.8);
    l.position.set(x + 0.55, y + 2.0, z);
    world.scene.add(l);
  }
}

// ---------------------------------------------------------------- the scene
export async function build() {
  const world = makeWorld({
    sunElevation: 7.5, sunAzimuth: -62, exposure: 0.52, turbidity: 7, rayleigh: 2.2, mie: 0.007, mieG: 0.86,
    sunColor: 0xffb877, sunIntensity: 3.6, hemiSky: 0x9cb4d6, hemiGround: 0x7a6044, hemiIntensity: 0.75,
    fogColor: 0xd9b48e, fogNear: 140, fogFar: 760, waterColor: 0x1b5868, waterAlpha: 0.84, distortion: 2.0,
    shadowFocus: new THREE.Vector3(-5, 0, -10), shadowRadius: 115, bloom: 0.42, bloomRadius: 0.6, bloomThreshold: 0.88,
    lift: [0.03, 0.035, 0.06], gain: [1.04, 1.0, 0.95], saturation: 1.12, contrast: 1.06, vignette: 0.34, fov: 60,
  });
  const { scene, camera } = world;
  const g = new THREE.Group(); scene.add(g);
  const r = rng(20261221);

  g.add(terrain(height, colorAt, { x0: -230, x1: 230, z0: -300, z1: 60, nx: 320, nz: 250 }));

  // Far islands on the horizon.
  for (const [x, z, s, hgt] of [[-420, -620, 90, 40], [380, -700, 120, 55], [620, -420, 70, 26], [-700, -300, 60, 18]]) {
    g.add(mesh(lumpy(new THREE.ConeGeometry(1, 1, 9, 3), 0.18, x | 0), mat(0x6f7f74), { x, y: -2, z, s: [s, hgt, s * 0.7], cast: false }));
  }

  // The village: rows of houses climbing the slope, facing the sea.
  const roofs = [M.terracotta, M.terracotta, M.slate, M.thatch, M.terracotta];
  const walls = [M.plaster, M.plaster2, M.plaster, M.stone];
  const placed = [];
  for (let row = 0; row < 6; row += 1) {
    const zr = -6 - row * 9.5;
    for (let col = 0; col < 7; col += 1) {
      const x = -44 + col * 10.5 + (row % 2) * 5 + (r() - 0.5) * 3;
      const z = zr + (r() - 0.5) * 3;
      if (x > 14 && row < 2) continue;              // the market by the quay
      if (Math.abs(x + 9) < 7 && Math.abs(z + 31) < 7) continue; // the hall
      const y = height(x, z);
      if (y < 2.2) continue;
      placed.push([x, z]);
      house(g, x, y, z, (r() - 0.5) * 0.35, {
        w: 5 + r() * 2.5, d: 4.2 + r() * 1.5, h: 3 + r() * 1.3, roof: roofs[(row + col) % roofs.length],
        wall: walls[(row * 3 + col) % walls.length], chimney: r() > 0.55, upper: r() > 0.18,
      });
    }
  }
  // The hall with its bell tower.
  {
    const x = -9, z = -31, y = height(x, z);
    house(g, x, y, z, 0.05, { w: 12, d: 7, h: 4.6, roof: M.slate, wall: M.stone, upper: true });
    const tw = new THREE.Group(); tw.position.set(x + 7.5, y, z - 1); g.add(tw);
    tw.add(box(3.2, 13, 3.2, M.stone, { y: 5.5 }));
    tw.add(box(3.4, 0.3, 3.4, M.stoneDark, { y: 9.2 }));
    tw.add(box(1.2, 1.6, 0.1, M.window, { y: 10.4, z: 1.62, cast: false }));
    tw.add(mesh(new THREE.ConeGeometry(2.6, 4.2, 4), M.slate, { y: 14.1, ry: Math.PI / 4 }));
  }
  // The forge, glowing, with dark smoke.
  {
    const x = 6, z = -16, y = height(x, z);
    house(g, x, y, z, -0.2, { w: 6.5, d: 5, upper: false, roof: M.slate, chimney: true });
    g.add(box(2, 1.6, 0.1, glow(0xff6a1a, 6), { x: x + 0.6, y: y + 1.1, z: z + 2.6, ry: -0.2, cast: false }));
    const fl = new THREE.PointLight(0xff7a30, 30, 16, 1.6); fl.position.set(x + 0.6, y + 1.4, z + 4); scene.add(fl);
    smoke(world, x + 2, y + 5, z - 1, { count: 50, height: 22, spread: 3.5, color: 0x6b625c, size: 5, opacity: 0.28, seed: 9 });
  }
  // Chimney smoke over the village.
  for (const [i, [x, z]] of placed.slice(0, 40).entries()) {
    if (i % 6 !== 2) continue;
    smoke(world, x + 1.5, height(x, z) + 7, z, { count: 26, height: 14, spread: 2.2, color: 0xe6dccf, size: 3.5, opacity: 0.22, seed: 30 + i });
  }

  // The quay, the market and the ship.
  g.add(box(38, 3.2, 9, M.stone, { x: 28, y: -0.4, z: 10 }));
  g.add(box(38.4, 0.3, 9.4, M.stoneDark, { x: 28, y: 1.3, z: 10 }));
  for (let k = 0; k < 4; k += 1) {
    const x = 16 + k * 5.5;
    g.add(box(3.4, 0.9, 2, M.wood, { x, y: 1.9, z: 4 + (k % 2) }));
    g.add(box(4, 0.08, 2.8, M.cloth[k % 4], { x, y: 3.9, z: 4 + (k % 2), rx: -0.12 }));
    for (const sx of [-1.8, 1.8]) g.add(beam(new THREE.Vector3(x + sx, 1.45, 4 + (k % 2) - 1.2), new THREE.Vector3(x + sx, 3.95, 4 + (k % 2) - 1.2), 0.06, M.timber));
  }
  for (let k = 0; k < 5; k += 1) g.add(box(0.6, 0.6, 0.6, M.woodLight, { x: 36 + (k % 3) * 0.7, y: 1.75 + Math.floor(k / 3) * 0.6, z: 12.5, ry: k }));
  for (let k = 0; k < 6; k += 1) g.add(box(7, 0.14, 0.4, M.woodLight, { x: 42, y: 1.55 + k * 0.15, z: 8 + (k % 3) * 0.45 }));
  shipInRepair(g, 27, 25, 0.08);

  // The lighthouse on its point.
  lighthouse(g, -57, height(-57, -8), -8);

  // The windmill on the hill and the terraced fields.
  windmill(g, -22, height(-22, -128), -128, 0.5, 0.35);
  for (let k = 0; k < 14; k += 1) {
    const x = 30 + r() * 50, z = -85 + r() * 55;
    if (inFields(x, z) < 0.8) continue;
    const y = height(x, z);
    g.add(mesh(new THREE.CylinderGeometry(0.7, 0.8, 1, 8), M.thatch, { x, y: y + 0.5, z }));
    g.add(mesh(new THREE.ConeGeometry(0.8, 0.7, 8), M.thatch, { x, y: y + 1.35, z }));
  }

  // Trees, scattered on the land outside the village and the fields.
  const T = treeParts();
  const broad = [], pines = [], cyp = [];
  for (let i = 0; i < 2600; i += 1) {
    const x = -220 + r() * 440, z = -290 + r() * 320;
    const y = height(x, z);
    if (y < 2.5 || y > 70) continue;
    if (inFields(x, z) > 0.1) continue;
    if (x > -52 && x < 26 && z > -66 && z < 6 && r() > 0.12) continue;  // village: a few trees only
    if (Math.abs(x + 57) < 8 && Math.abs(z + 8) < 8) continue;
    const e = 0.6;
    const ny = Math.abs(height(x + e, z) - height(x - e, z)) + Math.abs(height(x, z + e) - height(x, z - e));
    if (ny > 1.5) continue;
    const s = 0.8 + r() * 0.7;
    if (y > 28 || r() < 0.25) pines.push(tf(x, y - 0.2, z, 2.2 * s, 3.6 * s, 2.2 * s, r() * 6));
    else if (r() < 0.2) cyp.push(tf(x, y - 0.2, z, 0.9 * s, 1.6 * s, 0.9 * s, r() * 6));
    else broad.push(tf(x, y, z, s, s, s, r() * 6));
  }
  const green = (i, base) => jitterColor(base, 0.35, rng(i * 7 + 1));
  const crownT = broad.map((t) => tf(t.p.x, t.p.y + 3.2 * t.s.y, t.p.z, 2.4 * t.s.x, 2.0 * t.s.y, 2.4 * t.s.z, t.p.x));
  g.add(instanced([{ geo: T.trunk, mat: mat(0x5a4030) }], broad.map((t) => tf(t.p.x, t.p.y, t.p.z, t.s.x * 1.4, t.s.y * 3.4, t.s.z * 1.4))));
  g.add(instanced([{ geo: T.crown, mat: mat(0xffffff) }], crownT, [(i) => green(i, [0x5f8a3a, 0x6e9640, 0x557f36, 0x7a9a42][i % 4])]));
  g.add(instanced([{ geo: T.pine, mat: mat(0xffffff) }], pines, [(i) => green(i, 0x3f6a3a)]));
  g.add(instanced([{ geo: T.cypress, mat: mat(0xffffff) }], cyp, [(i) => green(i, 0x3d5e34)]));

  // Rocks along the shore.
  const rocks = [];
  for (let i = 0; i < 900; i += 1) {
    const x = -200 + r() * 400, z = -260 + r() * 300;
    const y = height(x, z);
    if (y < -1.2 || y > 1.6) continue;
    if (x > 8 && x < 48 && z > 4 && z < 16) continue;
    const s = 0.4 + r() * r() * 2.4;
    rocks.push(tf(x, y - 0.2, z, s * 1.3, s * 0.8, s, r() * 6, r(), r()));
  }
  g.add(instanced([{ geo: lumpy(new THREE.DodecahedronGeometry(1, 0), 0.3, 5), mat: mat(0xffffff) }], rocks, [(i) => jitterColor(0x8d857a, 0.3, rng(i))]));

  // Grass tufts on the slopes near the shore.
  const tufts = [];
  for (let i = 0; i < 3500; i += 1) {
    const x = -120 + r() * 200, z = -70 + r() * 90;
    const y = height(x, z);
    if (y < 2 || inFields(x, z) > 0.2) continue;
    const s = 0.5 + r() * 0.5;
    tufts.push(tf(x, y, z, s * 1.6, s * (0.5 + r() * 0.4), s * 1.6, r() * 6));
  }
  g.add(instanced([{ geo: new THREE.ConeGeometry(0.25, 0.9, 4).translate(0, 0.45, 0), mat: mat(0xffffff), cast: false }], tufts, [(i) => jitterColor(0x6f9a3e, 0.35, rng(i + 99))]));

  // The pier the player stands on, from the shore to the open water.
  const px = -6;
  for (let zz = 12; zz <= 66; zz += 0.62) g.add(box(3.4, 0.12, 0.56, (Math.round(zz * 10) % 3 === 0) ? M.woodLight : M.plank, { x: px + (r() - 0.5) * 0.06, y: 1.3, z: zz, ry: (r() - 0.5) * 0.03 }));
  for (let zz = 14; zz <= 66; zz += 4) for (const sx of [-1.7, 1.7]) g.add(beam(new THREE.Vector3(px + sx, -3, zz), new THREE.Vector3(px + sx, 1.9, zz), 0.16, M.timber));
  g.add(box(0.12, 0.12, 54, M.timber, { x: px - 1.75, y: 1.35, z: 39 }));
  g.add(box(0.12, 0.12, 54, M.timber, { x: px + 1.75, y: 1.35, z: 39 }));
  for (const [zz, side, light] of [[52, -1, true], [42, 1, true], [32, -1, true], [22, 1, false], [13, -1, false]]) lantern(g, world, px + side * 1.7, 1.35, zz, light);
  // A rowboat tied to the pier and a crate of fish at the player's feet.
  {
    g.add(box(1.0, 0.55, 0.7, M.wood, { x: px - 0.8, y: 1.64, z: 57.5, ry: 0.2 }));
    for (let k = 0; k < 6; k += 1) g.add(mesh(new THREE.SphereGeometry(0.12, 8, 6), M.fish, { x: px - 1.15 + (k % 3) * 0.28, y: 1.95, z: 57.35 + Math.floor(k / 3) * 0.25, s: [1.6, 0.6, 0.7], ry: 0.2 + k * 0.3 }));
    g.add(mesh(new THREE.CylinderGeometry(0.35, 0.3, 0.5, 10), M.wood, { x: px + 1.1, y: 1.6, z: 58.4 }));
  }

  // Villagers.
  const cloth = M.cloth;
  person(g, px + 0.4, 1.36, 34, cloth[1], { ry: 0.1 });
  person(g, px - 0.6, 1.36, 21, cloth[2], { ry: 2.9, carry: true });
  person(g, 20, 1.45, 6, cloth[0], { ry: 0.5 });
  person(g, 24, 1.45, 7.5, cloth[3], { ry: -2.4 });
  person(g, 31, 1.45, 12, cloth[1], { ry: 1.1, carry: true });
  person(g, 33.5, -0.6 + 3.4 + 0.0, 29, cloth[2], { ry: 1.6 });
  person(g, 26, 1.2 + 0.0, 29.2, cloth[0], { ry: 1.6 });
  for (let k = 0; k < 10; k += 1) {
    const [x, z] = placed[(k * 5 + 3) % placed.length];
    const xx = x + 3.5, zz = z + 4;
    person(g, xx, height(xx, zz), zz, cloth[k % 4], { ry: r() * 6 });
  }

  // Gulls.
  for (let k = 0; k < 7; k += 1) {
    const gull = new THREE.Group();
    gull.position.set(-30 + k * 9 + r() * 6, 24 + r() * 12, -10 - r() * 50);
    gull.add(box(1.1, 0.06, 0.25, mat(0x2a2622), { x: -0.5, rz: 0.35 }));
    gull.add(box(1.1, 0.06, 0.25, mat(0x2a2622), { x: 0.5, rz: -0.35 }));
    g.add(gull);
  }

  // Golden dust over the water near the player.

  // The player's fishing rod, held below the bottom right of the view.
  const arm = new THREE.Group(); camera.add(arm);
  arm.add(beam(new THREE.Vector3(0.62, -0.62, -0.55), new THREE.Vector3(2.4, 1.05, -3.3), 0.011, mat(0x3d2818), 6));
  arm.add(beam(new THREE.Vector3(0.62, -0.62, -0.55), new THREE.Vector3(0.8, -0.95, -0.3), 0.02, mat(0x2a1c12), 6));
  arm.traverse((o) => { o.castShadow = false; });

  camera.position.set(px + 0.8, 2.95, 63.5);
  camera.lookAt(px + 8, 7.2, -40);

  return { world, name: 'ilot-2-village', hud };
}

function hud(ctx) {
  // Resources, top left.
  panel(ctx, 32, 28, 590, 62, 31);
  const res = [['🪵', '248'], ['🪨', '132'], ['⛓️', '41'], ['🐟', '18'], ['🍞', '64']];
  res.forEach(([icon, n], i) => {
    text(ctx, icon, 64 + i * 112, 60, { size: 26, shadow: false });
    text(ctx, n, 92 + i * 112, 61, { size: 23, weight: 600 });
  });
  // Era and role, top right.
  text(ctx, 'Âge du fer', W - 44, 50, { size: 30, weight: 700, align: 'right', color: '#ffe2ad' });
  text(ctx, 'Chef de village · 34 habitants', W - 44, 86, { size: 21, align: 'right' });
  text(ctx, 'Jour 212 · 18 h 42', W - 44, 114, { size: 19, align: 'right', color: '#e8e2d6cc' });
  // Compass.
  compass(ctx, W / 2, 30, 352);
  // Current objective, right, under the era.
  panel(ctx, W - 444, 142, 412, 96, 16);
  text(ctx, '◆ Réparer la caravelle', W - 422, 170, { size: 22, weight: 600, color: '#ffe2ad' });
  text(ctx, 'Planches de chêne  3 / 5', W - 422, 200, { size: 19 });
  ctx.fillStyle = 'rgba(255,255,255,0.18)'; ctx.beginPath(); ctx.roundRect(W - 422, 216, 368, 8, 4); ctx.fill();
  ctx.fillStyle = '#ffcf7a'; ctx.beginPath(); ctx.roundRect(W - 422, 216, 368 * 0.6, 8, 4); ctx.fill();
  // Value of the stores (barter: no money before the age of silver and gold), bottom right.
  text(ctx, 'Valeur des réserves  3 412', W - 44, H - 74, { size: 22, weight: 600, align: 'right' });
  text(ctx, 'Âge suivant : 34 / 40 habitants', W - 44, H - 44, { size: 18, align: 'right', color: '#e8e2d6cc' });
  // Interaction and crosshair.
  crosshair(ctx);
  prompt(ctx, 'E', 'Pêcher', W / 2, H - 96);
}
