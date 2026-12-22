// Ilot, concept 1: the first dawn after the wreck, on the beach.
import {
  THREE, makeWorld, mat, glow, mesh, box, beam, terrain, instanced, tf, lumpy, treeParts, smoke, rng, fbm, ss,
  gauss, jitterColor, hull, palm, panel, text, compass, prompt, crosshair, W, H,
} from './common.js';

// The sea is towards +x and ahead; the island rises on the left.
const shore = (z) => 9 + 7 * Math.sin(z * 0.018) + 4 * Math.sin(z * 0.05 + 1);
function height(x, z) {
  const d = shore(z) - x;                      // > 0 inland
  let h;
  if (d < 0) h = Math.max(-7, d * 0.22 - 0.25 * ss(0, -10, d));
  else h = d * 0.06 + 34 * ss(16, 80, d) + 14 * ss(40, 120, d);
  h += 22 * gauss(x + 70, z + 140, 40) + 9 * gauss(x - 70, z + 200, 22);   // a far headland
  const land = ss(-1, 3, h);
  h += (fbm(x * 0.04, z * 0.04) - 0.5) * (1.2 + 7 * ss(10, 40, d)) * land;
  h += (fbm(x * 0.3, z * 0.3) - 0.5) * 0.12;
  return h;
}
function colorAt(x, y, z, ny) {
  const n = fbm(x * 0.12, z * 0.12);
  if (y < -0.2) return n > 0.5 ? 0xd9c79c : 0xcfbc92;
  if (y < 0.35) return n > 0.5 ? 0xb9a57e : 0xae9a74;
  if (y < 2.2) return n > 0.55 ? 0xd8c59c : 0xcfbb92;
  if (ny < 0.72) return n > 0.5 ? 0x7d7468 : 0x6d665b;
  if (y < 3.6) return n > 0.5 ? 0xc2c07a : 0xa9b06a;
  return n > 0.6 ? 0x4f7f3a : n > 0.35 ? 0x447536 : 0x3a6a30;
}

const M = {
  plank: mat(0x6b5440), plankDark: mat(0x4d3d30), rib: mat(0x5e4936), trunk: mat(0x7a6a58), frond: mat(0x4f8a3a, { extra: { side: THREE.DoubleSide } }),
  nut: mat(0x5a4028), stone: mat(0x8a8277), log: mat(0x5e5040), ash: mat(0x3a3430), leaf: mat(0x55703a, { extra: { side: THREE.DoubleSide } }),
  crate: mat(0x8a6a48), rope: mat(0xc7b08a), sail: mat(0xe3d8c2, { extra: { side: THREE.DoubleSide } }), metal: mat(0x5a5652, { r: 0.45, m: 0.7 }),
  fire1: glow(0xff7a20, 9), fire2: glow(0xffc050, 12),
};

export async function build() {
  const world = makeWorld({
    sunElevation: 5, sunAzimuth: 108, exposure: 0.5, turbidity: 3, rayleigh: 2.6, mie: 0.004, mieG: 0.8,
    sunColor: 0xffb08a, sunIntensity: 2.6, hemiSky: 0xa7b8e0, hemiGround: 0x8a7050, hemiIntensity: 0.95,
    fogColor: 0xd8b8b8, fogNear: 120, fogFar: 800, waterColor: 0x1f7f86, waterAlpha: 0.7, distortion: 1.4, waterSize: 3,
    shadowFocus: new THREE.Vector3(5, 0, -25), shadowRadius: 90, bloom: 0.38, bloomRadius: 0.6, bloomThreshold: 0.92,
    lift: [0.04, 0.03, 0.06], gain: [1.05, 0.99, 0.98], saturation: 1.1, contrast: 1.04, vignette: 0.36, fov: 62, envIntensity: 0.7,
  });
  const { scene, camera } = world;
  const g = new THREE.Group(); scene.add(g);
  const r = rng(1);

  g.add(terrain(height, colorAt, { x0: -170, x1: 150, z0: -320, z1: 40, nx: 300, nz: 320 }));

  // Far islets.
  for (const [x, z, s, hh] of [[260, -520, 60, 22], [120, -760, 110, 40], [420, -300, 40, 12]]) {
    g.add(mesh(lumpy(new THREE.ConeGeometry(1, 1, 9, 3), 0.2, x | 0), mat(0x8a8a9a), { x, y: -2, z, s: [s, hh, s * 0.7], cast: false }));
  }

  // The wreck, lying on its side where the waves left it.
  {
    const wr = new THREE.Group(); wr.position.set(shore(-38) + 4, -0.8, -38); wr.rotation.set(0.05, -0.9, 0.55); g.add(wr);
    const len = 22, bw = 6.4, dp = 4.2;
    wr.add(mesh(hull(len, bw, dp, -len / 2, len * 0.05), M.plank));
    wr.add(box(len, 0.4, 0.4, M.plankDark, { y: 0.15 }));
    for (let k = 0; k < 8; k += 1) {
      const xr = len * 0.08 + k * 1.15;
      const t = xr / (len / 2);
      const half = (bw / 2) * Math.max(0.12, 1 - Math.pow(Math.min(t, 1), 2.2));
      const rib = new THREE.Mesh(new THREE.TorusGeometry(half, 0.14, 4, 10, Math.PI * (k % 3 === 0 ? 0.6 : 1)), M.rib);
      rib.position.set(xr, dp + Math.pow(t, 2.2) * 0.9, 0);
      rib.rotation.set(0, Math.PI / 2, Math.PI);
      rib.scale.set(1, (dp + 0.3) / half, 1);
      rib.castShadow = true; wr.add(rib);
    }
    // the broken mast and a torn sail
    wr.add(beam(new THREE.Vector3(-3, dp, 0), new THREE.Vector3(-3, dp + 7, 0), 0.26, M.plankDark));
    wr.add(beam(new THREE.Vector3(-3, dp + 7, 0), new THREE.Vector3(-1.6, dp + 9.2, 2.5), 0.2, M.plankDark));
    const sail = new THREE.PlaneGeometry(5, 4, 6, 5);
    const sp = sail.attributes.position;
    for (let i = 0; i < sp.count; i += 1) sp.setZ(i, Math.sin(sp.getX(i) * 0.9) * 0.6 + (r() - 0.5) * 0.25);
    sail.computeVertexNormals();
    wr.add(mesh(sail, M.sail, { x: -3.4, y: dp + 4.4, z: 2.4, ry: 0.3 }));
  }
  // Planks, barrels and crates along the water's edge.
  for (let k = 0; k < 22; k += 1) {
    const z = -60 + r() * 70, x = shore(z) - 1 + r() * 5;
    const y = Math.max(height(x, z), -0.3);
    if (k % 4 === 0) g.add(box(0.9, 0.7, 0.9, M.crate, { x, y: y + 0.25, z, ry: r() * 3, rz: (r() - 0.5) * 0.4 }));
    else if (k % 4 === 1) g.add(mesh(new THREE.CylinderGeometry(0.42, 0.38, 1.1, 10), M.crate, { x, y: y + 0.35, z, rz: Math.PI / 2, ry: r() * 3 }));
    else g.add(box(3 + r() * 2.5, 0.12, 0.35, M.plank, { x, y: y + 0.08, z, ry: r() * 3 }));
  }

  // Palms along the beach and on the slope.
  const palms = [];
  for (let i = 0; i < 260; i += 1) {
    const z = -220 + r() * 250;
    const x = shore(z) - 4 - r() * 70;
    const y = height(x, z);
    if (y < 0.8 || y > 40) continue;
    if (Math.abs(x + 4) < 6 && Math.abs(z + 8) < 7) continue;
    palms.push([x, y, z]);
    if (palms.length > 70) break;
  }
  palms.forEach(([x, y, z], i) => g.add(palm(x, y - 0.2, z, { h: 7 + r() * 6, lean: 1 + r() * 3.5, ry: 2.2 + (r() - 0.5) * 2, trunk: M.trunk, frond: M.frond, nut: M.nut, seed: i + 3 })));
  // Two big palms framing the view, on the left.
  g.add(palm(-11, height(-11, -7), -7, { h: 11, lean: 2.6, ry: 0.4, trunk: M.trunk, frond: M.frond, nut: M.nut, seed: 101 }));
  g.add(palm(-14, height(-14, -16), -16, { h: 13, lean: 3, ry: 0.9, trunk: M.trunk, frond: M.frond, nut: M.nut, seed: 102 }));

  // Jungle on the hill.
  const T = treeParts();
  const crowns = [];
  for (let i = 0; i < 3000; i += 1) {
    const z = -300 + r() * 320, x = -170 + r() * 160;
    const y = height(x, z);
    if (y < 4 || y > 70) continue;
    if (x > shore(z) - 18) continue;
    const s = 1 + r() * 1.3;
    crowns.push(tf(x, y + 2.5 * s, z, 2.6 * s, 2.2 * s, 2.6 * s, r() * 6));
  }
  g.add(instanced([{ geo: T.crown, mat: mat(0xffffff) }], crowns, [(i) => jitterColor([0x3f7034, 0x4c7c3a, 0x355f2e][i % 3], 0.35, rng(i + 5))]));
  // Ferns and beach grass.
  const ferns = [];
  for (let i = 0; i < 2500; i += 1) {
    const z = -120 + r() * 140, x = shore(z) - 2 - r() * 40;
    const y = height(x, z);
    if (y < 1.6) continue;
    const s = 0.5 + r() * 0.8;
    ferns.push(tf(x, y, z, s * 1.4, s * 0.6, s * 1.4, r() * 6));
  }
  g.add(instanced([{ geo: new THREE.ConeGeometry(0.6, 1, 5).translate(0, 0.5, 0), mat: mat(0xffffff), cast: false }], ferns, [(i) => jitterColor(0x6c9a40, 0.4, rng(i + 9))]));

  // Rocks in the shallows.
  const rocks = [];
  for (let i = 0; i < 400; i += 1) {
    const z = -200 + r() * 230, x = shore(z) - 6 + r() * 30;
    const y = height(x, z);
    if (y > 0.6 || y < -4) continue;
    const s = 0.3 + r() * r() * 2.2;
    rocks.push(tf(x, y, z, s * 1.4, s * 0.8, s, r() * 6, r(), r()));
  }
  g.add(instanced([{ geo: lumpy(new THREE.DodecahedronGeometry(1, 0), 0.3, 8), mat: mat(0xffffff) }], rocks, [(i) => jitterColor(0x6f6a62, 0.35, rng(i + 3))]));

  // The camp: a lean-to of palm leaves and a fire ringed with stones.
  {
    const cx = -4, cz = -8, cy = height(cx, cz);
    const ring = 9;
    for (let k = 0; k < ring; k += 1) {
      const a = (k / ring) * Math.PI * 2;
      g.add(mesh(lumpy(new THREE.DodecahedronGeometry(0.28, 0), 0.08, k), M.stone, { x: cx + Math.cos(a) * 0.85, y: cy + 0.1, z: cz + Math.sin(a) * 0.85 }));
    }
    g.add(mesh(new THREE.CircleGeometry(0.7, 10), M.ash, { x: cx, y: cy + 0.04, z: cz, rx: -Math.PI / 2 }));
    for (let k = 0; k < 5; k += 1) {
      const a = (k / 5) * Math.PI * 2;
      g.add(beam(new THREE.Vector3(cx + Math.cos(a) * 0.6, cy + 0.05, cz + Math.sin(a) * 0.6), new THREE.Vector3(cx, cy + 0.9, cz), 0.07, M.log));
    }
    g.add(mesh(new THREE.ConeGeometry(0.38, 1.1, 6), M.fire1, { x: cx, y: cy + 0.55, z: cz, cast: false }));
    g.add(mesh(new THREE.ConeGeometry(0.2, 0.75, 6), M.fire2, { x: cx + 0.05, y: cy + 0.45, z: cz + 0.05, cast: false }));
    const fl = new THREE.PointLight(0xff8a3a, 28, 14, 1.6); fl.position.set(cx, cy + 1.0, cz); scene.add(fl);
    smoke(world, cx, cy + 1.2, cz, { count: 60, height: 16, spread: 2.2, color: 0xc8c4cc, size: 3.4, opacity: 0.25, drift: [0.6, -1.2], seed: 4 });
    // lean-to
    const lx = cx - 4.5, lz = cz - 1.5, ly = height(lx, lz);
    g.add(beam(new THREE.Vector3(lx + 1.6, ly, lz + 1.2), new THREE.Vector3(lx + 1.6, ly + 2.3, lz + 1.2), 0.08, M.log));
    g.add(beam(new THREE.Vector3(lx + 1.6, ly, lz - 1.6), new THREE.Vector3(lx + 1.6, ly + 2.3, lz - 1.6), 0.08, M.log));
    g.add(beam(new THREE.Vector3(lx + 1.6, ly + 2.3, lz + 1.6), new THREE.Vector3(lx + 1.6, ly + 2.3, lz - 2.0), 0.07, M.log));
    for (let k = 0; k < 9; k += 1) g.add(box(3.3, 0.05, 0.46, M.leaf, { x: lx + 0.45, y: ly + 1.18 + (r() - 0.5) * 0.06, z: lz + 1.5 - k * 0.42, rz: 0.76, ry: (r() - 0.5) * 0.08 }));
    g.add(box(2.2, 0.15, 1.6, M.leaf, { x: lx + 0.2, y: ly + 0.1, z: lz }));
    g.add(box(0.7, 0.5, 0.6, M.crate, { x: lx + 2.6, y: ly + 0.25, z: lz - 2.2, ry: 0.4 }));
  }


  // On the sand in front of the player: driftwood, shells, a coconut, footprints to the sea.
  {
    const dx = 2.2, dz = 2.5;
    g.add(beam(new THREE.Vector3(dx - 1.6, height(dx - 1.6, dz) + 0.18, dz + 0.4), new THREE.Vector3(dx + 1.9, height(dx + 1.9, dz) + 0.22, dz - 0.6), 0.2, mat(0x9a8a76), 7));
    g.add(beam(new THREE.Vector3(dx + 0.6, height(dx, dz) + 0.3, dz), new THREE.Vector3(dx + 1.2, height(dx, dz) + 0.9, dz + 0.5), 0.06, mat(0x9a8a76), 5));
    g.add(mesh(new THREE.SphereGeometry(0.2, 8, 6), M.nut, { x: -2.4, y: height(-2.4, 4.2) + 0.15, z: 4.2 }));
    for (let k = 0; k < 14; k += 1) {
      const x = -4 + r() * 12, z = -4 + r() * 10;
      g.add(mesh(new THREE.ConeGeometry(0.07, 0.12, 5), mat(0xf2e6dc), { x, y: height(x, z) + 0.03, z, rx: Math.PI / 2, ry: r() * 6, cast: false }));
    }
    const print = mat(0xa8936e);
    for (let k = 0; k < 16; k += 1) {
      const t = k / 15;
      const x = -0.8 + t * 9 + (k % 2 ? 0.25 : -0.25), z = 7 - t * 14;
      g.add(mesh(new THREE.CircleGeometry(0.11, 7), print, { x, y: height(x, z) + 0.02, z, rx: -Math.PI / 2, s: [1, 1.7, 1], cast: false }));
    }
  }

  // Gulls.
  for (let k = 0; k < 6; k += 1) {
    const gl = new THREE.Group(); gl.position.set(10 + k * 7 + r() * 5, 14 + r() * 10, -40 - r() * 40);
    gl.add(box(1, 0.06, 0.22, mat(0x3a3436), { x: -0.45, rz: 0.4 }));
    gl.add(box(1, 0.06, 0.22, mat(0x3a3436), { x: 0.45, rz: -0.4 }));
    g.add(gl);
  }

  // The player's stone hatchet, low on the right.
  const tool = new THREE.Group(); camera.add(tool);
  const a = new THREE.Vector3(0.5, -0.62, -0.62), b = new THREE.Vector3(0.4, -0.38, -0.8);
  tool.add(beam(a, b, 0.02, mat(0x4a3626), 7));
  tool.add(mesh(lumpy(new THREE.DodecahedronGeometry(0.09, 0), 0.03, 21), mat(0x8f8a84, { r: 0.6 }), { x: b.x - 0.04, y: b.y + 0.01, z: b.z, s: [1.1, 0.55, 0.45], rz: 0.4 }));
  tool.add(mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.06, 8), M.rope, { x: b.x + 0.02, y: b.y - 0.02, z: b.z + 0.01, rz: 0.5 }));
  tool.traverse((o) => { o.castShadow = false; });

  const ex = -1.2, ez = 10;
  camera.position.set(ex, height(ex, ez) + 1.7, ez);
  camera.lookAt(9, 4.4, -45);
  return { world, name: 'ilot-1-naufrage', hud };
}

function hud(ctx) {
  panel(ctx, 32, 28, 330, 62, 31);
  [['🪵', '3'], ['🪨', '2'], ['🐟', '0'], ['🥥', '5']].forEach(([icon, n], i) => {
    text(ctx, icon, 64 + i * 76, 60, { size: 26, shadow: false });
    text(ctx, n, 92 + i * 76, 61, { size: 23, weight: 600 });
  });
  text(ctx, 'Naufrage', W - 44, 50, { size: 30, weight: 700, align: 'right', color: '#ffe2ad' });
  text(ctx, 'Naufragé · seul', W - 44, 86, { size: 21, align: 'right' });
  text(ctx, 'Jour 1 · 6 h 10', W - 44, 114, { size: 19, align: 'right', color: '#e8e2d6cc' });
  panel(ctx, W - 444, 142, 412, 96, 16);
  text(ctx, '◆ Passer la première nuit', W - 422, 170, { size: 22, weight: 600, color: '#ffe2ad' });
  text(ctx, '✓ Allumer un feu    ○ Un abri    ○ À manger', W - 422, 204, { size: 18 });
  compass(ctx, W / 2, 30, 8);
  crosshair(ctx);
  prompt(ctx, 'E', 'Ramasser du bois flotté', W / 2, H - 96);
}
