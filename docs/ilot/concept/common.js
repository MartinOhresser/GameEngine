// Shared pieces of the Ilot concept scenes: renderer, sky, water, light, post-processing,
// noise, terrain and instanced scattering. Concept art only, not engine code.
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { Water } from 'three/addons/objects/Water.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export { THREE, mergeGeometries };
export const W = 1920;
export const H = 1080;
export const deg = THREE.MathUtils.degToRad;

// ---------------------------------------------------------------- random and noise
export function rng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hash2(x, y) {
  let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}
export function noise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y);
  const xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash2(xi, yi), b = hash2(xi + 1, yi), c = hash2(xi, yi + 1), d = hash2(xi + 1, yi + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
export function fbm(x, y, oct = 4) {
  let s = 0, a = 0.5, f = 1, n = 0;
  for (let i = 0; i < oct; i += 1) { s += a * noise(x * f, y * f); n += a; a *= 0.5; f *= 2.03; }
  return s / n;
}
export const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export const gauss = (dx, dz, s) => Math.exp(-(dx * dx + dz * dz) / (2 * s * s));

// ---------------------------------------------------------------- world
export function makeWorld(o) {
  const canvas = document.getElementById('gl');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = o.exposure ?? 0.6;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(o.fov ?? 62, W / H, 0.05, 6000);
  scene.add(camera);

  // Sky and the sun's direction.
  const sky = new Sky();
  sky.scale.setScalar(10000);
  const su = sky.material.uniforms;
  su.turbidity.value = o.turbidity ?? 6;
  su.rayleigh.value = o.rayleigh ?? 1.6;
  su.mieCoefficient.value = o.mie ?? 0.006;
  su.mieDirectionalG.value = o.mieG ?? 0.82;
  const sunDir = new THREE.Vector3().setFromSphericalCoords(1, deg(90 - o.sunElevation), deg(o.sunAzimuth));
  su.sunPosition.value.copy(sunDir);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.add(sky);
  scene.environment = pmrem.fromScene(envScene).texture;
  scene.environmentIntensity = o.envIntensity ?? 0.55;
  scene.add(sky);

  if (o.fogColor !== undefined) scene.fog = new THREE.Fog(o.fogColor, o.fogNear ?? 150, o.fogFar ?? 900);

  // Sun and sky light.
  const sun = new THREE.DirectionalLight(o.sunColor ?? 0xffc890, o.sunIntensity ?? 3.2);
  const focus = o.shadowFocus ?? new THREE.Vector3(0, 0, 0);
  sun.position.copy(focus).addScaledVector(sunDir, 400);
  sun.target.position.copy(focus);
  sun.castShadow = true;
  const sc = sun.shadow.camera;
  const r = o.shadowRadius ?? 120;
  sc.left = -r; sc.right = r; sc.top = r; sc.bottom = -r; sc.near = 10; sc.far = 900;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.04;
  sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  const hemi = new THREE.HemisphereLight(o.hemiSky ?? 0x9fb8d8, o.hemiGround ?? 0x6a5a40, o.hemiIntensity ?? 0.7);
  scene.add(hemi);

  // Water.
  let water = null;
  let ready = Promise.resolve();
  if (o.water !== false) {
    let done;
    ready = new Promise((res) => { done = res; });
    const normals = new THREE.TextureLoader().load(
      'https://cdn.jsdelivr.net/gh/mrdoob/three.js@r170/examples/textures/waternormals.jpg',
      (t) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; done(); }, undefined, () => done());
    water = new Water(new THREE.PlaneGeometry(6000, 6000), {
      textureWidth: 1024, textureHeight: 1024, waterNormals: normals,
      sunDirection: sunDir.clone(), sunColor: o.waterSunColor ?? 0xffe2b8,
      waterColor: o.waterColor ?? 0x1e5a6a, distortionScale: o.distortion ?? 2.2,
      fog: scene.fog !== undefined && scene.fog !== null, alpha: o.waterAlpha ?? 0.86,
    });
    water.material.transparent = true;
    water.material.uniforms.size.value = o.waterSize ?? 2.4;
    water.rotation.x = -Math.PI / 2;
    water.position.y = 0;
    scene.add(water);
  }

  // Post-processing: bloom, then tone mapping, then a colour grade with a vignette.
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }));
  composer.setPixelRatio(1);
  composer.setSize(W, H);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), o.bloom ?? 0.35, o.bloomRadius ?? 0.55, o.bloomThreshold ?? 0.9);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  const grade = new ShaderPass({
    uniforms: {
      tDiffuse: { value: null }, res: { value: new THREE.Vector2(W, H) }, time: { value: 0 },
      lift: { value: new THREE.Vector3(...(o.lift ?? [0.02, 0.03, 0.05])) },
      gain: { value: new THREE.Vector3(...(o.gain ?? [1.04, 1.0, 0.95])) },
      sat: { value: o.saturation ?? 1.08 }, contrast: { value: o.contrast ?? 1.05 },
      vignette: { value: o.vignette ?? 0.32 }, grain: { value: o.grain ?? 0.025 },
    },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `
      uniform sampler2D tDiffuse; uniform vec2 res; uniform float time, sat, contrast, vignette, grain;
      uniform vec3 lift, gain; varying vec2 vUv;
      void main() {
        vec3 c = texture2D(tDiffuse, vUv).rgb;
        c = c * gain + lift * (1.0 - c);
        float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
        c = mix(vec3(l), c, sat);
        c = (c - 0.5) * contrast + 0.5;
        vec2 d = vUv - 0.5; d.x *= res.x / res.y;
        c *= mix(1.0 - vignette, 1.0, smoothstep(1.0, 0.3, length(d)));
        float n = fract(sin(dot(vUv * res + time, vec2(12.9898, 78.233))) * 43758.5453);
        c += (n - 0.5) * grain;
        gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
      }`,
  });
  composer.addPass(grade);

  const updaters = [];
  return {
    renderer, scene, camera, sun, sunDir, water, composer, grade, bloom, updaters, ready,
    frame(t) {
      if (water) water.material.uniforms.time.value = t * 0.6;
      grade.uniforms.time.value = t;
      for (const u of updaters) u(t);
      composer.render();
    },
  };
}

// ---------------------------------------------------------------- materials and meshes
export function mat(color, o = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: o.r ?? 0.85, metalness: o.m ?? 0, flatShading: o.flat ?? true, ...o.extra });
}
export function glow(color, intensity = 3) {
  return new THREE.MeshStandardMaterial({ color: 0x110800, emissive: color, emissiveIntensity: intensity, roughness: 0.6 });
}
export function mesh(geo, material, { x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, s = 1, cast = true, receive = true } = {}) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  m.rotation.set(rx, ry, rz);
  if (typeof s === 'number') m.scale.setScalar(s); else m.scale.set(...s);
  m.castShadow = cast; m.receiveShadow = receive;
  return m;
}
export function box(w, h, d, material, at = {}) { return mesh(new THREE.BoxGeometry(w, h, d), material, at); }

/// A piece of geometry placed from a to b (a beam, a pole, a rope).
export function beam(a, b, radius, material, sides = 6) {
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const m = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, len, sides), material);
  m.position.copy(a).addScaledVector(dir, 0.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

/// A gable roof: ridge along X, length w, depth d, height rh, overhang o. Two slopes and the
/// two triangles of the gables (in the wall material).
export function gableRoof(w, d, rh, o, roofMat, wallMat) {
  const g = new THREE.Group();
  const x0 = -w / 2 - o, x1 = w / 2 + o, zf = d / 2 + o, zb = -d / 2 - o;
  const sl = (zA) => {
    const geo = new THREE.BufferGeometry();
    const p = [x0, 0, zA, x1, 0, zA, x1, rh, 0, x0, 0, zA, x1, rh, 0, x0, rh, 0];
    geo.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    geo.computeVertexNormals();
    const m = new THREE.Mesh(geo, roofMat);
    m.castShadow = true; m.receiveShadow = true;
    return m;
  };
  g.add(sl(zf), sl(zb));
  const tri = new THREE.Shape([new THREE.Vector2(-d / 2, 0), new THREE.Vector2(d / 2, 0), new THREE.Vector2(0, rh * (d / 2) / (d / 2 + o))]);
  const tg = new THREE.ShapeGeometry(tri);
  for (const sx of [-1, 1]) {
    const m = new THREE.Mesh(tg, wallMat);
    m.rotation.y = Math.PI / 2;
    m.position.x = sx * w / 2;
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  }
  return g;
}

// ---------------------------------------------------------------- terrain
/// A flat-shaded height field from x0..x1, z0..z1, coloured face by face by colorAt(x, y, z, ny).
export function terrain(heightAt, colorAt, { x0, x1, z0, z1, nx, nz }) {
  const geo = new THREE.PlaneGeometry(x1 - x0, z1 - z0, nx, nz).toNonIndexed();
  geo.rotateX(-Math.PI / 2);
  geo.translate((x0 + x1) / 2, 0, (z0 + z1) / 2);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i += 1) pos.setY(i, heightAt(pos.getX(i), pos.getZ(i)));
  geo.computeVertexNormals();
  const col = new Float32Array(pos.count * 3);
  const c = new THREE.Color();
  const a = new THREE.Vector3(), b = new THREE.Vector3(), d = new THREE.Vector3(), n = new THREE.Vector3();
  for (let i = 0; i < pos.count; i += 3) {
    a.fromBufferAttribute(pos, i); b.fromBufferAttribute(pos, i + 1); d.fromBufferAttribute(pos, i + 2);
    n.subVectors(d, b).cross(new THREE.Vector3().subVectors(a, b)).normalize();
    if (n.y < 0) n.negate();
    const cx = (a.x + b.x + d.x) / 3, cy = (a.y + b.y + d.y) / 3, cz = (a.z + b.z + d.z) / 3;
    c.set(colorAt(cx, cy, cz, n.y));
    for (let k = 0; k < 3; k += 1) { col[(i + k) * 3] = c.r; col[(i + k) * 3 + 1] = c.g; col[(i + k) * 3 + 2] = c.b; }
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.95 }));
  m.receiveShadow = true; m.castShadow = true;
  return m;
}
export function jitterColor(hex, amount, r) {
  const c = new THREE.Color(hex);
  const hsl = {}; c.getHSL(hsl);
  c.setHSL(hsl.h + (r() - 0.5) * amount * 0.1, Math.min(1, hsl.s * (1 + (r() - 0.5) * amount)), Math.min(1, hsl.l * (1 + (r() - 0.5) * amount)));
  return c;
}

// ---------------------------------------------------------------- instancing
/// Several instanced parts sharing the same matrices (a trunk and a crown).
export function instanced(parts, transforms, colorsFor) {
  const g = new THREE.Group();
  const m4 = new THREE.Matrix4();
  parts.forEach((part, pi) => {
    const im = new THREE.InstancedMesh(part.geo, part.mat, transforms.length);
    transforms.forEach((t, i) => {
      m4.compose(t.p, t.q, t.s);
      im.setMatrixAt(i, m4);
      if (colorsFor && colorsFor[pi]) im.setColorAt(i, colorsFor[pi](i));
    });
    im.castShadow = part.cast ?? true; im.receiveShadow = true;
    g.add(im);
  });
  return g;
}
export function tf(x, y, z, sx, sy, sz, ry = 0, rx = 0, rz = 0) {
  return { p: new THREE.Vector3(x, y, z), q: new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), s: new THREE.Vector3(sx, sy, sz) };
}
export function lumpy(geo, amount, seed) {
  const r = rng(seed);
  const pos = geo.attributes.position;
  const seen = new Map();
  for (let i = 0; i < pos.count; i += 1) {
    const key = `${pos.getX(i).toFixed(3)},${pos.getY(i).toFixed(3)},${pos.getZ(i).toFixed(3)}`;
    if (!seen.has(key)) seen.set(key, [(r() - 0.5) * amount, (r() - 0.5) * amount, (r() - 0.5) * amount]);
    const j = seen.get(key);
    pos.setXYZ(i, pos.getX(i) + j[0], pos.getY(i) + j[1], pos.getZ(i) + j[2]);
  }
  geo.computeVertexNormals();
  return geo;
}
export function treeParts() {
  const trunk = new THREE.CylinderGeometry(0.12, 0.2, 1, 6).translate(0, 0.5, 0);
  const crown = lumpy(new THREE.IcosahedronGeometry(1, 1), 0.35, 7).translate(0, 0, 0);
  const pine = mergeGeometries([
    new THREE.ConeGeometry(1, 1.2, 7).translate(0, 0.6, 0),
    new THREE.ConeGeometry(0.8, 1.1, 7).translate(0, 1.15, 0),
    new THREE.ConeGeometry(0.55, 1.0, 7).translate(0, 1.7, 0),
  ]);
  const cypress = lumpy(new THREE.ConeGeometry(1, 4, 7, 2).translate(0, 2, 0), 0.15, 11);
  return { trunk, crown, pine, cypress };
}

/// A boat's hull along X, length len, beam beamW, depth: only the part from xa to xb (a hull
/// still being built, or broken).
export function hull(len, beamW, depth, xa, xb) {
  const geo = new THREE.BoxGeometry(xb - xa, depth, beamW, 26, 6, 10);
  geo.translate((xa + xb) / 2, depth / 2, 0);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i += 1) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const t = x / (len / 2);
    const taper = t > 0 ? 1 - Math.pow(Math.min(t, 1), 2.2) : 1 - 0.45 * Math.pow(Math.min(-t, 1), 3);
    const yn = y / depth;
    p.setZ(i, z * Math.max(0.04, taper * (0.22 + 0.78 * Math.sqrt(yn))));
    p.setY(i, y + Math.pow(Math.abs(t), 2.2) * 0.9 * yn);
  }
  geo.computeVertexNormals();
  return geo;
}

/// A palm: a curved ringed trunk and drooping fronds.
export function palm(x, y, z, { h = 9, lean = 2.5, ry = 0, trunk, frond, nut, seed = 1 } = {}) {
  const r = rng(seed);
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = ry;
  const n = 9;
  const at = (t) => new THREE.Vector3(lean * t * t, h * t, 0);
  for (let i = 0; i < n; i += 1) {
    const a = at(i / n), b = at((i + 1) / n);
    g.add(beam(a, b, 0.26 - i * 0.012, trunk, 7));
  }
  const top = at(1);
  for (let k = 0; k < 8; k += 1) {
    const geo = new THREE.PlaneGeometry(0.9, 4.2, 1, 8).translate(0, 2.1, 0);
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i += 1) {
      const v = p.getY(i) / 4.2;
      p.setZ(i, -v * v * 2.2);
      p.setX(i, p.getX(i) * (1 - v * 0.85) * (1 + 0.4 * Math.sin(v * 9)));
    }
    geo.computeVertexNormals();
    const leaf = new THREE.Mesh(geo, frond);
    leaf.position.copy(top);
    leaf.rotation.set(-0.5 - r() * 0.5, (k / 8) * Math.PI * 2 + r() * 0.3, 0, 'YXZ');
    leaf.castShadow = true;
    g.add(leaf);
  }
  for (let k = 0; k < 3; k += 1) g.add(mesh(new THREE.SphereGeometry(0.2, 7, 5), nut, { x: top.x + Math.cos(k * 2.1) * 0.3, y: top.y - 0.35, z: Math.sin(k * 2.1) * 0.3 }));
  return g;
}

// ---------------------------------------------------------------- particles
export function softDot() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, 'rgba(255,255,255,1)');
  grd.addColorStop(0.4, 'rgba(255,255,255,0.45)');
  grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd; g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}
/// A plume of smoke from (x, y, z): count puffs rising and spreading, fixed in time t0.
export function smoke(world, x, y, z, { count = 40, height = 14, spread = 3, color = 0xd8d0c8, size = 4, opacity = 0.35, drift = [1.5, 0.3], seed = 1 } = {}) {
  const r = rng(seed);
  const geo = new THREE.BufferGeometry();
  const p = new Float32Array(count * 3);
  const base = [];
  for (let i = 0; i < count; i += 1) base.push({ k: r(), a: r() * Math.PI * 2, j: r() });
  const set = (t) => {
    for (let i = 0; i < count; i += 1) {
      const b = base[i];
      const k = (b.k + t * 0.03) % 1;
      const spreadK = spread * (0.2 + k);
      p[i * 3] = x + Math.cos(b.a) * spreadK * b.j + drift[0] * k * height * 0.4;
      p[i * 3 + 1] = y + k * height;
      p[i * 3 + 2] = z + Math.sin(b.a) * spreadK * b.j + drift[1] * k * height * 0.4;
    }
    geo.attributes.position.needsUpdate = true;
  };
  geo.setAttribute('position', new THREE.BufferAttribute(p, 3));
  set(0);
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ map: softDot(), color, size, transparent: true, opacity, depthWrite: false, sizeAttenuation: true, fog: true }));
  world.updaters.push(set);
  world.scene.add(pts);
  return pts;
}
export function motes(world, center, { count = 120, radius = 12, color = 0xffd890, size = 0.08, seed = 3, opacity = 0.9 } = {}) {
  const r = rng(seed);
  const p = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) {
    p[i * 3] = center.x + (r() - 0.5) * radius * 2;
    p[i * 3 + 1] = center.y + (r() - 0.3) * radius * 0.6;
    p[i * 3 + 2] = center.z + (r() - 0.5) * radius * 2;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(p, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ map: softDot(), color, size, transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending }));
  world.scene.add(pts);
  return pts;
}

// ---------------------------------------------------------------- HUD helpers (canvas 2D)
export function panel(ctx, x, y, w, h, r = 14, alpha = 0.32) {
  ctx.save();
  ctx.fillStyle = `rgba(12,16,22,${alpha})`;
  ctx.beginPath(); ctx.roundRect(x, y, w, h, r); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 1.5; ctx.stroke();
  ctx.restore();
}
export function text(ctx, s, x, y, { size = 22, weight = 500, color = '#f4efe6', align = 'left', shadow = true, font = 'Segoe UI, system-ui, sans-serif' } = {}) {
  ctx.save();
  ctx.font = `${weight} ${size}px ${font}`;
  ctx.textAlign = align; ctx.textBaseline = 'middle';
  if (shadow) { ctx.shadowColor = 'rgba(0,0,0,0.55)'; ctx.shadowBlur = 6; ctx.shadowOffsetY = 1; }
  ctx.fillStyle = color; ctx.fillText(s, x, y);
  ctx.restore();
}
export function compass(ctx, cx, y, heading, w = 520) {
  const marks = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'];
  ctx.save();
  const grd = ctx.createLinearGradient(cx - w / 2, 0, cx + w / 2, 0);
  grd.addColorStop(0, 'rgba(255,255,255,0)'); grd.addColorStop(0.5, 'rgba(255,255,255,0.9)'); grd.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.strokeStyle = grd; ctx.fillStyle = grd; ctx.lineWidth = 2;
  for (let k = Math.ceil((heading - 90) / 5) * 5; k <= heading + 90; k += 5) {
    const a = k - heading;
    const x = cx + (a / 90) * (w / 2);
    const kk = ((k % 360) + 360) % 360;
    const major = kk % 45 === 0;
    ctx.globalAlpha = 1 - Math.abs(a) / 95;
    ctx.beginPath(); ctx.moveTo(x, y + (major ? 0 : 8)); ctx.lineTo(x, y + 16); ctx.stroke();
    if (major) text(ctx, marks[kk / 45], x, y + 34, { size: 18, weight: 600 });
  }
  ctx.globalAlpha = 1;
  ctx.fillStyle = '#ffcf7a';
  ctx.beginPath(); ctx.moveTo(cx - 7, y - 6); ctx.lineTo(cx + 7, y - 6); ctx.lineTo(cx, y + 4); ctx.fill();
  ctx.restore();
}
export function prompt(ctx, key, label, cx, cy) {
  ctx.save();
  ctx.font = '600 26px Segoe UI, system-ui, sans-serif';
  const w = ctx.measureText(label).width + 92;
  panel(ctx, cx - w / 2, cy - 28, w, 56, 28, 0.4);
  ctx.fillStyle = 'rgba(255,235,200,0.95)';
  ctx.beginPath(); ctx.roundRect(cx - w / 2 + 12, cy - 18, 38, 36, 8); ctx.fill();
  text(ctx, key, cx - w / 2 + 31, cy + 1, { size: 22, weight: 700, color: '#1a1410', shadow: false, align: 'center' });
  text(ctx, label, cx - w / 2 + 64, cy + 1, { size: 26, weight: 600 });
  ctx.restore();
}
export function crosshair(ctx) {
  ctx.save();
  ctx.fillStyle = 'rgba(255,255,255,0.85)';
  ctx.beginPath(); ctx.arc(W / 2, H / 2, 3.2, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(W / 2, H / 2, 11, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();
}
