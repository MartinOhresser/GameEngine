// Contact sheet of glTF models under a warm low sun, rendered by three.js. Query parameters:
//   models=<path of a models.json, from the repository root>   (required)
//   light=planche|aube|soir   cols=6   cell=400x320   lod=0   only=name,name   title=...
//   hero=<name>      one model, large (1600x900), instead of the sheet
//   hide=name,name   nodes left out (lights off, the other state of a model)
//   attach=socket:file.glb   another model held by socket_<socket>, by its socket_grip
//   anim=name,name   models posed by these animations: frames=8 cells across each duration, or t=seconds
//   turn=35          the side the camera looks from, in degrees from the front (+z)
//   view=oeil        from the eye of a person standing dist metres away (eye=1.7, dist=2.5)
//   view=fps         held in front of the eye by its socket_grip (hold=x,y,z  tilt=degrees)
//   save=<folder/name.png>   POST the picture to serve.py, which writes it (and a JPEG beside it)
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Sky } from 'three/addons/objects/Sky.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const PRESETS = {
  // A readable warm afternoon, for contact sheets.
  planche: {
    sunElevation: 15, sunTurn: -60, sunColor: 0xffcf9e, sunIntensity: 3.8, exposure: 0.55, turbidity: 4,
    rayleigh: 2.0, mie: 0.005, mieG: 0.8, hemiSky: 0xc4cede, hemiGround: 0xa08460, hemiIntensity: 1.5,
    env: 0.55, ground: 0xd8c59c, fog: 0xd8c4b4, bloom: 0.25, bloomThreshold: 6,
  },
  // A warm dawn: the sun just above the horizon, pink haze.
  aube: {
    sunElevation: 7, sunTurn: -70, sunColor: 0xffb08a, sunIntensity: 2.6, exposure: 0.55, turbidity: 3,
    rayleigh: 2.6, mie: 0.004, mieG: 0.8, hemiSky: 0xa7b8e0, hemiGround: 0x8a7050, hemiIntensity: 0.95,
    env: 0.7, ground: 0xcfbb92, fog: 0xd8b8b8, bloom: 0.34, bloomThreshold: 2.4,
  },
  // The golden hour: low orange sun, hazy sky.
  soir: {
    sunElevation: 9, sunTurn: -50, sunColor: 0xffb877, sunIntensity: 3.6, exposure: 0.55, turbidity: 7,
    rayleigh: 2.2, mie: 0.007, mieG: 0.86, hemiSky: 0x9cb4d6, hemiGround: 0x7a6044, hemiIntensity: 0.75,
    env: 0.55, ground: 0x8fae4c, fog: 0xd9b48e, bloom: 0.32, bloomThreshold: 3.2,
  },
};

const q = new URLSearchParams(location.search);
const status = document.getElementById('status');
const say = (s) => { status.textContent = s; document.title = s; };
const deg = THREE.MathUtils.degToRad;

function makeStage(width, height, preset) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = preset.exposure;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, width / height, 0.01, 20000);
  const sky = new Sky();
  sky.scale.setScalar(15000);
  const su = sky.material.uniforms;
  su.turbidity.value = preset.turbidity;
  su.rayleigh.value = preset.rayleigh;
  su.mieCoefficient.value = preset.mie;
  su.mieDirectionalG.value = preset.mieG;
  scene.add(sky);

  const sun = new THREE.DirectionalLight(preset.sunColor, preset.sunIntensity);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0004;
  sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight(preset.hemiSky, preset.hemiGround, preset.hemiIntensity));

  const ground = new THREE.Mesh(new THREE.CircleGeometry(1, 64),
    new THREE.MeshStandardMaterial({ color: preset.ground, roughness: 0.95 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);

  const composer = new EffectComposer(renderer,
    new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples: 4 }));
  composer.setPixelRatio(1);
  composer.setSize(width, height);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(width, height), preset.bloom, 0.55, preset.bloomThreshold));
  composer.addPass(new OutputPass());

  const pmrem = new THREE.PMREMGenerator(renderer);
  let envDone = false;

  return {
    renderer,
    // Frames the object from the front-right, a little above (or as options.view asks).
    shoot(object, options) {
      const { view, turn, eye, distance } = options;
      let subject = object;
      if (view === 'fps') subject = held(object, eye, options.hold, options.tilt);
      scene.add(subject);
      const box = new THREE.Box3().setFromObject(subject);
      const sphere = box.getBoundingSphere(new THREE.Sphere());
      const r = Math.max(sphere.radius, 0.02);
      const target = sphere.center.clone();
      let dist;
      if (view === 'fps') {
        camera.fov = 60;
        camera.position.set(0, eye, 0);
        target.set(0, eye - 0.14, -1);
        dist = 1.5;
      } else if (view === 'oeil') {
        // Standing distance metres away from the nearest side of the object.
        camera.fov = 55;
        const dir = new THREE.Vector3(Math.sin(deg(turn)), 0, Math.cos(deg(turn)));
        const half = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
        const exit = Math.min(half.x / Math.max(Math.abs(dir.x), 1e-6), half.z / Math.max(Math.abs(dir.z), 1e-6));
        dist = exit + distance;
        camera.position.copy(sphere.center).addScaledVector(dir, dist);
        camera.position.y = eye;
        target.y = Math.min(target.y, eye + 0.3 * distance);
      } else {
        camera.fov = 30;
        const dir = new THREE.Vector3().setFromSphericalCoords(1, deg(90 - 17), deg(turn));
        dist = (r / Math.sin(deg(camera.fov / 2))) * 1.02;
        camera.position.copy(sphere.center).addScaledVector(dir, dist);
      }
      camera.near = view ? 0.05 : dist / 200;
      camera.far = Math.max(20000, dist * 20);
      camera.lookAt(target);
      camera.updateProjectionMatrix();

      const sunDir = new THREE.Vector3().setFromSphericalCoords(1, deg(90 - preset.sunElevation), deg(turn + preset.sunTurn));
      su.sunPosition.value.copy(sunDir);
      if (!envDone) {
        const envScene = new THREE.Scene();
        const skyCopy = new Sky();
        // The sky without its sun disc: the sun light already lights the models; its disc baked
        // into the environment would light them twice and burn out what is white.
        const around = sky.material.clone();
        around.uniforms.showSunDisc.value = 0;
        skyCopy.material = around;
        skyCopy.scale.setScalar(15000);
        envScene.add(skyCopy);
        scene.environment = pmrem.fromScene(envScene).texture;
        scene.environmentIntensity = preset.env;
        envDone = true;
      }
      sun.target.position.copy(sphere.center);
      sun.position.copy(sphere.center).addScaledVector(sunDir, r * 6);
      const sc = sun.shadow.camera;
      const ext = r * 2.6;
      sc.left = -ext; sc.right = ext; sc.top = ext; sc.bottom = -ext;
      sc.near = r * 0.5; sc.far = r * 14;
      sc.updateProjectionMatrix();
      sun.shadow.needsUpdate = true;
      ground.scale.setScalar(r * 60);
      scene.fog = view ? new THREE.Fog(preset.fog, 40, 300) : new THREE.Fog(preset.fog, dist * 2.5, dist * 14);

      composer.render();
      scene.remove(subject);
      return renderer.domElement;
    },
  };
}

// The object brought in front of the eye by its socket_grip, tilted away from the viewer.
function held(object, eye, hold, tilt) {
  object.updateMatrixWorld(true);
  const grip = object.getObjectByName('socket_grip');
  const at = grip ? grip.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3();
  object.position.sub(at);
  const pivot = new THREE.Group();
  pivot.add(object);
  pivot.rotation.x = -deg(tilt);
  pivot.position.set(hold[0], eye + hold[1], -hold[2]);
  return pivot;
}

// Puts tool in the socket of object, so that the tool's socket_grip lands on it (axes included).
function attach(object, socket, tool) {
  const hand = object.getObjectByName(`socket_${socket}`);
  if (!hand) return;
  const copy = tool.clone(true);
  copy.updateMatrixWorld(true);
  const grip = copy.getObjectByName('socket_grip');
  if (grip) copy.applyMatrix4(grip.matrixWorld.clone().invert());
  hand.add(copy);
}

function prepare(gltf, hidden) {
  const root = gltf.scene;
  root.traverse((o) => {
    if (hidden.has(o.name)) o.visible = false;
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  return root;
}

function label(g, x, y, w, lines) {
  g.fillStyle = 'rgba(12,14,18,0.82)';
  g.fillRect(x, y, w, 40);
  g.fillStyle = '#f4efe6';
  g.font = '600 15px system-ui, sans-serif';
  g.fillText(lines[0], x + 10, y + 17);
  g.fillStyle = '#c9c2b6';
  g.font = '12px system-ui, sans-serif';
  g.fillText(lines[1], x + 10, y + 33);
}

async function main() {
  const manifestPath = q.get('models');
  if (!manifestPath) throw new Error('?models=<path of models.json>');
  const preset = PRESETS[q.get('light') ?? 'planche'];
  if (!preset) throw new Error(`light: ${Object.keys(PRESETS).join(', ')}`);
  const base = `/${manifestPath.replace(/^\/+/, '').replace(/[^/]*$/, '')}`;
  const manifest = await (await fetch(`/${manifestPath.replace(/^\/+/, '')}`)).json();
  const only = q.get('only') ? new Set(q.get('only').split(',')) : null;
  const lod = Number(q.get('lod') ?? 0);
  const hero = q.get('hero');
  const hidden = new Set((q.get('hide') ?? '').split(',').filter(Boolean));
  const view = q.get('view');
  const options = {
    view, turn: Number(q.get('turn') ?? 35), eye: Number(q.get('eye') ?? 1.7), distance: Number(q.get('dist') ?? 2.5),
    tilt: Number(q.get('tilt') ?? 40), hold: (q.get('hold') ?? '0.26,-0.34,0.62').split(',').map(Number),
  };

  const items = [];
  const anims = q.get('anim')?.split(',') ?? [];
  const frames = Number(q.get('frames') ?? 1);
  for (const m of manifest.models) {
    if (only && !only.has(m.name)) continue;
    if (hero && m.name !== hero) continue;
    m.variants.forEach((v, i) => {
      const f = v.files[Math.min(lod, v.files.length - 1)];
      const size = v.max.map((x, k) => x - v.min[k]);
      const name = m.variants.length > 1 ? `${m.name} ${'abcdefghij'[i]}` : m.name;
      if (anims.length === 0) {
        items.push({ name, file: f.file,
          info: `${f.triangles} tri · ${size.map((s) => s.toFixed(s < 1 ? 2 : 1)).join(' × ')} m` });
        return;
      }
      for (const anim of anims) {
        const clip = v.animations?.find((a) => a.name === anim);
        for (let k = 0; clip && k < frames; k += 1) {
          const t = q.has('t') ? Number(q.get('t')) : (clip.duration * k) / (clip.loop ? frames : Math.max(frames - 1, 1));
          items.push({ name, file: f.file, anim, time: Math.min(t, clip.duration * 0.999),
            info: `${anim} · ${t.toFixed(2)} s / ${clip.duration.toFixed(2)} s` });
        }
      }
    });
  }
  if (items.length === 0) throw new Error('no model');

  const [cw, ch] = hero ? [1600, 900] : (q.get('cell') ?? '400x320').split('x').map(Number);
  const cols = hero ? Math.min(items.length, 2) : Math.min(Number(q.get('cols') ?? 6), items.length);
  const rows = Math.ceil(items.length / cols);
  const head = 56;
  const sheet = document.getElementById('sheet');
  sheet.width = cols * cw;
  sheet.height = head + rows * ch;
  const g = sheet.getContext('2d');
  g.fillStyle = '#15171b';
  g.fillRect(0, 0, sheet.width, sheet.height);
  g.fillStyle = '#f4efe6';
  g.font = '700 24px system-ui, sans-serif';
  g.fillText(q.get('title') ?? `${manifest.kit} — ${items.length} modèles`, 16, 36);

  const stage = makeStage(cw, ch, preset);
  const loader = new GLTFLoader();
  const [socket, toolFile] = (q.get('attach') ?? '').split(':');
  const tool = toolFile ? prepare(await loader.loadAsync(`${base}${toolFile}`), hidden) : null;
  for (const [k, item] of items.entries()) {
    say(`${k + 1}/${items.length} ${item.file}`);
    const gltf = await loader.loadAsync(`${base}${item.file}`);
    const x = (k % cols) * cw;
    const y = head + Math.floor(k / cols) * ch;
    const object = prepare(gltf, hidden);
    if (tool) attach(object, socket, tool);
    if (item.anim) {
      const mixer = new THREE.AnimationMixer(object);
      mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, item.anim)).play();
      mixer.setTime(item.time);
    }
    g.drawImage(stage.shoot(object, options), x, y, cw, ch);
    label(g, x, y + ch - 40, cw, [item.name, item.info]);
    g.strokeStyle = '#15171b';
    g.lineWidth = 2;
    g.strokeRect(x, y, cw, ch);
  }

  const save = q.get('save');
  if (save) {
    const r = await fetch(`/save?path=${encodeURIComponent(save)}`, { method: 'POST', body: sheet.toDataURL('image/png') });
    say(await r.text());
  } else {
    say(`done: ${items.length} models`);
  }
}

main().catch((e) => { say(`error: ${e.message}`); console.error(e); });
