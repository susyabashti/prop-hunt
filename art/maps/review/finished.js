// A finished map that can be walked through in the browser. The game draws the same model with its own light.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Walker } from './walk.js';
import { Cloth } from './cloth.js';

const $ = (id) => document.getElementById(id);
const canvas = $('view'), stage = $('stage');
const renderer = start();
const camera = new THREE.PerspectiveCamera(68, 1, 0.06, 900);
const orbit = new OrbitControls(camera, canvas);
Object.assign(orbit, { enabled: false, enableDamping: true, maxPolarAngle: 1.45, minDistance: 8, maxDistance: 120 });
const scene = new THREE.Scene();
const look = { yaw: 0, pitch: 0 }, keys = new Set(), stick = { x: 0, y: 0 };
let map, walker, cloth, wheels, above = false, dirty = true, tiny = false, jump = false, shown = true;
const rooms = { value: [] }, lamps = [];

// Without WebGL there is no walk, but the pictures are still worth seeing.
function start() {
  try {
    const r = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 0.95;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.shadowMap.autoUpdate = false;
    return r;
  } catch { return null; }
}

// Published pages cannot fetch a model, so it travels as squeezed text.
async function unpack(text) {
  const bytes = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

// Rooms get little of the sky's light. Each is a box from corner to corner with the share it does get, and the light fades in towards its openings.
function dimmed(material) {
  material.onBeforeCompile = (s) => {
    s.uniforms.rooms = rooms;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vPlace;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvec4 place = vec4(transformed, 1.0);\n#ifdef USE_INSTANCING\nplace = instanceMatrix * place;\n#endif\nvPlace = (modelMatrix * place).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vPlace;\nuniform vec4 rooms[${rooms.value.length}];`)
      .replace('#include <lights_fragment_end>', `float open = 1.0;
        for (int i = 0; i < ${rooms.value.length / 2}; i++) { vec3 d = min(vPlace - rooms[i * 2].xyz, rooms[i * 2 + 1].xyz - vPlace); open = min(open, mix(1.0, rooms[i * 2].w, smoothstep(-0.05, 0.9, min(d.x, d.z)) * step(-0.12, d.y))); }
        irradiance *= open;
        #if defined(USE_ENVMAP) && defined(STANDARD)
        iblIrradiance *= open; radiance *= open;
        #endif
        #include <lights_fragment_end>`);
    // A blade of grass is lit from above, whichever side of it is seen, as in the game.
    if (material.name === 'Grass') s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal *= faceDirection;');
  };
  return material;
}

function sky() {
  // The colours of the sky: at the horizon, low down, overhead, and its clouds.
  const [haze, low, top, cloud] = (map.sky ?? [[0.89, 0.8, 0.66], [0.5, 0.68, 0.88], [0.22, 0.42, 0.76], [1, 0.96, 0.89]]).map((c) => `vec3(${c.map((v) => v.toFixed(3))})`);
  const dome = new THREE.Mesh(new THREE.SphereGeometry(700, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec3 d;
      float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); vec4 h = fract(sin(vec4(dot(i,vec2(127.1,311.7)),dot(i+vec2(1,0),vec2(127.1,311.7)),dot(i+vec2(0,1),vec2(127.1,311.7)),dot(i+vec2(1,1),vec2(127.1,311.7))))*43758.5453); return mix(mix(h.x,h.y,f.x),mix(h.z,h.w,f.x),f.y); }
      void main(){ vec3 v = normalize(d); float h = v.y;
      vec3 c = mix(${haze}, ${low}, smoothstep(0.0, 0.28, h)); c = mix(c, ${top}, smoothstep(0.22, 1.0, h));
      vec2 p = v.xz / max(h + 0.12, 0.05) * 1.3; float k = n(p) * 0.5 + n(p * 2.1) * 0.27 + n(p * 4.3) * 0.15 + n(p * 9.0) * 0.08;
      c = mix(c, ${cloud}, smoothstep(0.52, 0.72, k) * smoothstep(0.03, 0.2, h) * 0.85);
      gl_FragColor = vec4(h < 0.0 ? ${haze} : c, 1.0); }`,
  }));
  dome.renderOrder = -1;
  scene.add(dome);
  // Shiny things need something to reflect.
  const small = new THREE.Scene();
  small.add(dome.clone());
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(small, 0.02, 1, 900).texture;
  scene.environmentIntensity = 0.42;
}

async function build() {
  renderer.toneMappingExposure = map.exposure ?? 0.95;
  scene.fog = new THREE.Fog(map.fog ?? '#dfcdb2', 60, 620);
  rooms.value = map.rooms.flatMap((r) => [new THREE.Vector4(r[0], r[4], r[1], r[6] ?? 0.22), new THREE.Vector4(r[2], r[5], r[3], 0)]);
  sky();
  const sun = new THREE.DirectionalLight('#ffdcb8', 3.9);
  const heading = THREE.MathUtils.degToRad(map.sunHeading), high = THREE.MathUtils.degToRad(34);
  sun.position.set(Math.sin(heading) * Math.cos(high), Math.sin(high), -Math.cos(heading) * Math.cos(high)).multiplyScalar(70);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0003;
  sun.shadow.normalBias = 0.025;
  Object.assign(sun.shadow.camera, { left: -31, right: 31, top: 27, bottom: -27, near: 5, far: 150 });
  scene.add(sun, new THREE.HemisphereLight('#b4c6ea', '#b98f68', 0.38));
  for (let i = 0; i < 6; i++) { const l = new THREE.PointLight('#ffb45e', 0, 6, 1.6); lamps.push(l); scene.add(l); }

  const loader = new GLTFLoader();
  const get = async (url) => (await fetch(url)).json();
  const [model, props] = await Promise.all([get(`${map.id}-model.json`), get(`${map.id}-things.json`)]);
  const sharp = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const finish = (root, still) => root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    const m = o.material;
    for (const k of ['map', 'normalMap', 'roughnessMap']) if (m[k]) m[k].anisotropy = sharp;
    if (still && /^(sea|far)/.test(m.name)) o.castShadow = false;
    if (/^(glow|flame|ember|fall)/.test(m.name)) o.castShadow = false;
    if (/^(pane|glow)$/.test(m.name)) { m.polygonOffset = true; m.polygonOffsetFactor = -2; m.polygonOffsetUnits = -8; }  // Window glass lies right on its wall.
    if (m.name === 'puddle') m.depthWrite = false;
    dimmed(m);
  });
  cloth = new Cloth(model.cloth);
  cloth.uniforms.shadowsMove.value = matchMedia('(pointer: coarse)').matches ? 0 : 1;  // Phones have enough to do without drawing every shadow again.
  for (const part of ['near', 'far', 'loose', 'wheel']) {
    if (!model[part]) continue;
    const { scene: root, animations } = await loader.parseAsync(await unpack(model[part]), '');
    finish(root, true);
    if (part === 'loose') cloth.hang(root);
    if (part === 'wheel') {
      wheels = new THREE.AnimationMixer(root);
      for (const turn of animations) wheels.clipAction(turn).play();
      if (!cloth.uniforms.shadowsMove.value) root.traverse((o) => { o.castShadow = false; });  // They would turn in their own still shadow.
    }
    scene.add(root);
  }

  if (map.waters?.length) fill();
  const kinds = new Map();
  for (const [id, x, y, z, a, b, c, d] of map.objects) {
    if (!kinds.has(id)) kinds.set(id, []);
    kinds.get(id).push(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion(a, b, c, d), new THREE.Vector3(1, 1, 1)));
  }
  await Promise.all([...kinds].map(async ([id, places]) => {
    const root = (await loader.parseAsync(await unpack(props[id]), '')).scene;
    root.updateMatrixWorld(true);
    finish(root);
    root.traverse((o) => {
      if (!o.isMesh) return;
      const many = new THREE.InstancedMesh(o.geometry, o.material, places.length);
      places.forEach((m, i) => many.setMatrixAt(i, m.clone().multiply(o.matrixWorld)));
      many.castShadow = many.receiveShadow = true;
      scene.add(many);
    });
  }));
}

// Water that can be swum in: its surface, each piece of it once, with small waves. The game does much more.
const wet = { time: { value: 0 } };
function fill() {
  const edges = (i) => [...new Set(map.waters.flatMap(({ lo, hi }) => [lo[i], hi[i]]))].sort((a, b) => a - b), xs = edges(0), zs = edges(2);
  const material = new THREE.MeshStandardMaterial({ color: '#1f8ba6', roughness: 0.06, transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false, envMapIntensity: 1.6 });
  material.onBeforeCompile = (s) => {
    s.uniforms.time = wet.time;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vWave;').replace('#include <project_vertex>', '#include <project_vertex>\nvWave = (modelMatrix * vec4(transformed, 1.0)).xz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vWave;\nuniform float time;').replace('#include <normal_fragment_maps>', `
      vec2 slope = vec2(0.0);
      for (int i = 0; i < 6; i++) { float a = float(i) * 2.4, k = 2.1 + float(i) * 1.7; vec2 d = vec2(cos(a), sin(a)); slope += d * cos(dot(d, vWave) * k + time * sqrt(9.8 * k) * 0.5 + a) * 0.030; }
      normal = normalize(normal + (viewMatrix * vec4(slope.x, 0.0, slope.y, 0.0)).xyz);`);
  };
  for (let i = 1; i < xs.length; i++)
    for (let j = 1; j < zs.length; j++) {
      const x = (xs[i - 1] + xs[i]) / 2, z = (zs[j - 1] + zs[j]) / 2, w = map.waters.find(({ lo, hi }) => x > lo[0] && x < hi[0] && z > lo[2] && z < hi[2]);
      if (!w) continue;
      const top = new THREE.Mesh(new THREE.PlaneGeometry(xs[i] - xs[i - 1], zs[j] - zs[j - 1]).rotateX(-Math.PI / 2), material);
      top.position.set(x, w.hi[1], z);
      scene.add(top);
    }
}

// With the eye under water nothing is seen far away.
let under = null;
function soak() {
  const now = !above && walker.depth(camera.position.x, camera.position.y, camera.position.z) > 0;
  if (now === under) return;
  under = now;
  scene.fog.color.set(now ? '#2a8fa8' : map.fog ?? '#dfcdb2');
  scene.fog.near = now ? 0.5 : 60;
  scene.fog.far = now ? 17 : 620;
}

function stand(i) {
  const s = map.stands[i];
  if (above) fly(false);
  walker.at.set(...s.at); walker.speed.set(0, 0, 0); walker.grounded = true;
  look.yaw = s.yaw; look.pitch = s.pitch || 0;
  [...$('spots').children].forEach((b, k) => b.setAttribute('aria-pressed', k === i));
  dirty = true;
}

function fly(on) {
  above = orbit.enabled = on;
  camera.fov = on ? 38 : 68;
  renderer.clippingPlanes = on && map.above ? [new THREE.Plane(new THREE.Vector3(0, -1, 0), map.above.lid)] : [];  // A map that is one room opens like a box.
  stage.classList.toggle('in', !on && stage.classList.contains('in'));
  $('above').setAttribute('aria-pressed', on);
  if (on) {
    orbit.target.set(0, -1, 0);
    const far = Math.max(1, 1.5 / (canvas.clientWidth / canvas.clientHeight));
    camera.position.set(...(map.above?.from ?? [22, 30, 42]).map((v) => v * far));
    [...$('spots').children].forEach((b) => b.setAttribute('aria-pressed', false));
  }
  size();
}

function caption(text) { $('caption').hidden = !text; $('caption').textContent = text; }

function size() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  dirty = true;
}

function move(dt) {
  const on = (...k) => k.some((c) => keys.has(c));
  let x = (on('KeyD', 'ArrowRight') ? 1 : 0) - (on('KeyA', 'ArrowLeft') ? 1 : 0) + stick.x;
  let y = (on('KeyW', 'ArrowUp') ? 1 : 0) - (on('KeyS', 'ArrowDown') ? 1 : 0) + stick.y;
  const l = Math.hypot(x, y);
  if (l > 1) { x /= l; y /= l; }
  if (l > 0.1) { stage.classList.add('in'); caption(''); }
  const v = on('ShiftLeft', 'ShiftRight') || Math.hypot(stick.x, stick.y) > 0.92 ? 6.6 : 4.6;
  const s = Math.sin(look.yaw), c = Math.cos(look.yaw);
  walker.step(dt, (x * c - y * s) * v, (-x * s - y * c) * v, jump, on('KeyC', 'ControlLeft'));
  jump = false;
  const eye = walker.at.y + walker.eye;
  if (Math.abs(camera.position.x - walker.at.x) + Math.abs(camera.position.y - eye) + Math.abs(camera.position.z - walker.at.z) > 1e-4) dirty = true;
  camera.position.set(walker.at.x, eye, walker.at.z);
  camera.rotation.set(look.pitch, look.yaw, 0, 'YXZ');
}

function light(now) {
  const near = map.lamps.map((l) => ({ l, d: Math.hypot(l.at[0] - camera.position.x, (l.at[1] - camera.position.y) * 2, l.at[2] - camera.position.z) })).sort((a, b) => a.d - b.d);
  lamps.forEach((p, i) => {
    const { l } = near[i];
    p.position.set(...l.at);
    p.color.set(l.colour);
    p.distance = l.radius * 1.3;
    p.intensity = 9 * l.strength * (l.flicker ? 0.94 + 0.06 * Math.sin(now * 0.011 + i * 2) * Math.sin(now * 0.017 + i) : 1);
  });
}

// The wheels turn, the wind blows, and whoever walks brushes the cloth they pass.
function blow(dt) {
  if (!above) cloth.pass(walker.at, Math.hypot(walker.speed.x, walker.speed.z), walker.tall, tiny ? 0.5 : 1);
  cloth.step(dt);
  wheels?.update(dt);
  wet.time.value += dt;
  if (cloth.uniforms.shadowsMove.value) renderer.shadowMap.needsUpdate = true;
  dirty = true;
}

let last = 0;
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000 || 0);
  last = now;
  if (above) { if (orbit.update()) dirty = true; } else move(dt);
  if (shown) blow(dt);
  if (dirty) { dirty = false; light(now); soak(); renderer.render(scene, camera); }
}

function pictures() {
  for (const list of ['game', 'shots']) {
    if (map[list]) $(list).innerHTML = map[list].map(([file, name, says]) => `<figure><img src="img/${file}.webp" alt="${says}" width="1600" height="900" loading="lazy"><figcaption>${name}</figcaption></figure>`).join('');
  }
}

function wire() {
  $('spots').innerHTML = map.stands.map((s) => `<button aria-pressed="false">${s.name}</button>`).join('');
  [...$('spots').children].forEach((b, i) => { b.onclick = () => { stand(i); canvas.focus({ preventScroll: true }); }; });
  $('tiny').onclick = () => { tiny = !tiny; tiny ? walker.small() : walker.big(); $('tiny').setAttribute('aria-pressed', tiny); if (above) fly(false); dirty = true; canvas.focus({ preventScroll: true }); };
  $('above').onclick = () => { fly(!above); if (!above) stand(0); };
  $('jump').onpointerdown = () => { jump = true; };
  $('wind').onclick = () => { $('wind').setAttribute('aria-pressed', cloth.wind()); canvas.focus({ preventScroll: true }); };
  new IntersectionObserver(([e]) => { shown = e.isIntersecting; }).observe(canvas);
  $('above').hidden = map.roofed ?? false;  // From above, a house is only its roof.
  const touch = matchMedia('(pointer: coarse)').matches;
  $('stick').hidden = $('jump').hidden = !touch;
  caption(touch ? 'Left circle to walk, drag to look around.' : 'Click the picture, then W A S D to walk, Shift to sprint, Space to jump, ' + (map.waters?.length ? 'C to dive, ' : '') + 'drag to look around.');
  canvas.addEventListener('keydown', (e) => {
    if (above) return;
    if (e.code === 'Space') { if (!e.repeat) jump = true; e.preventDefault(); return; }
    if (e.code.startsWith('Arrow')) e.preventDefault();
    keys.add(e.code);
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { if (!above) { drag = [e.pointerId, e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); } });
  canvas.addEventListener('pointermove', (e) => {
    if (above || drag?.[0] !== e.pointerId) return;
    look.yaw += (e.clientX - drag[1]) * 0.0045;
    look.pitch = Math.max(-1.3, Math.min(1.3, look.pitch + (e.clientY - drag[2]) * 0.0045));
    drag = [e.pointerId, e.clientX, e.clientY];
    dirty = true;
  });
  for (const t of ['pointerup', 'pointercancel']) canvas.addEventListener(t, () => { drag = null; });
  const pad = $('stick'), knob = pad.firstElementChild;
  const steer = (e) => {
    const r = pad.getBoundingClientRect();
    let x = (e.clientX - r.left - r.width / 2) / 46, y = (e.clientY - r.top - r.height / 2) / 46;
    const l = Math.hypot(x, y);
    if (l > 1) { x /= l; y /= l; }
    stick.x = x; stick.y = -y;
    knob.style.transform = `translate(${x * 34}px, ${y * 34}px)`;
  };
  pad.addEventListener('pointerdown', (e) => { pad.setPointerCapture(e.pointerId); steer(e); });
  pad.addEventListener('pointermove', (e) => { if (pad.hasPointerCapture(e.pointerId)) steer(e); });
  for (const t of ['pointerup', 'pointercancel']) pad.addEventListener(t, () => { stick.x = stick.y = 0; knob.style.transform = ''; });
  new ResizeObserver(size).observe(canvas);
  // The buttons may take two rows. What the caption says has to stay above them.
  const bar = stage.querySelector('.bar');
  new ResizeObserver(() => stage.style.setProperty('--bar', `${bar.offsetHeight}px`)).observe(bar);
}

try {
  map = await (await fetch('map.json')).json();
  pictures();
  if (!renderer) throw new Error('WebGL is not available');
  walker = new Walker(map);
  wire();
  await build();
  stand(0);
  size();
  renderer.shadowMap.needsUpdate = true;
  $('wait').hidden = true;
  if (new URLSearchParams(location.search).has('still')) window.page = { THREE, map, scene, camera, renderer, walker, stand, fly, look, frame, light, cloth, wheels, blow, dirty: () => { dirty = true; } };
  else renderer.setAnimationLoop(frame);
} catch (e) {
  document.querySelector('.bar').style.display = 'none';
  $('wait').textContent = 'The 3D view could not start in this browser. The pictures below show the map.';
  console.error(e);
}
