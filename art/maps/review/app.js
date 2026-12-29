import { THREE, FLOORS, build, drawRoute } from './world.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { Walker } from './walk.js';

const $ = (id) => document.getElementById(id);
const MAP = document.documentElement.dataset.map;
const canvas = $('view'), stage = $('stage'), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
const camera = new THREE.PerspectiveCamera(36, 1, 0.08, 900);
const orbit = new OrbitControls(camera, canvas);
Object.assign(orbit, { enableDamping: true, maxPolarAngle: 1.45, minDistance: 8, maxDistance: 260, enablePan: true });

let map, world, walker, view, route = null, walking = false, dirty = true, tiny = false;
const look = { yaw: 0, pitch: 0 }, keys = new Set(), stick = { x: 0, y: 0 };
let jump = false;

function framed() {
  const narrow = Math.max(1, 1.6 / (canvas.clientWidth / canvas.clientHeight));
  const own = map.open.cameras?.[view];                                      // Where a map is looked at from, if not as usual.
  const at = own?.at || { all: [0, -3.4, 0], upper: [0, 0, -1], ground: [0, -1, 1], lower: [0, -3, 5] }[view];
  const from = own?.from || { all: [27, 38, 57], upper: [12, 50, 42], ground: [9, 56, 38], lower: [8, 44, 38] }[view];
  orbit.target.set(...at);
  camera.position.set(at[0] + from[0] * narrow, at[1] + from[1] * narrow, at[2] + from[2] * narrow);
  orbit.update();
}

function show(next, move = true) {
  view = next;
  const top = { all: 3, upper: 2, ground: 1, lower: 0 }[view];
  FLOORS.forEach((f, i) => { world.floors[f].visible = i <= top; });
  renderer.toneMappingExposure = walking ? map.open.walkLight : map.open.light || 1;
  world.floors.around.visible = walking;                                      // The houses across the street would hide the model.
  for (const b of $('floors').children) b.setAttribute('aria-pressed', b.dataset.v === view);
  if (move) framed();
  renderer.shadowMap.needsUpdate = dirty = true;
}

function pick(i) {
  route = i === null || route?.i === i ? null : { i, t: 0, ...drawRoute(world, map.loops[i].path) };
  if (!route) drawRoute(world, null);
  [...$('routes').children].forEach((b, k) => b.setAttribute('aria-pressed', route?.i === k));
  caption(route ? map.loops[i].says : '');
  if (route) { if (walking) leave(); show(map.open.view); stage.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' }); }
  dirty = true;
}

function caption(text) { $('caption').hidden = !text; $('caption').textContent = text; }

function enter() {
  if (route) pick(null);
  walking = true;
  show('all', false);
  walker.at.set(...map.open.walkFrom); walker.speed.set(0, 0, 0); walker.grounded = true;
  look.yaw = -THREE.MathUtils.degToRad(map.open.walkYaw); look.pitch = 0.02;
  orbit.enabled = false;
  camera.fov = 68; size();
  stage.classList.add('in');
  $('look').hidden = true; $('walking').hidden = false;
  const touch = matchMedia('(pointer: coarse)').matches;
  $('stick').hidden = $('jump').hidden = !touch;
  caption(touch ? 'Left circle to walk, drag to look around.' : 'W A S D to walk, Shift to sprint, Space to jump, ' + (map.waters?.length ? 'C to dive, ' : '') + 'drag to look around.');
  setTimeout(() => { if (walking) caption(''); }, 6000);
  canvas.focus({ preventScroll: true });
}

function leave() {
  world.under(false);
  walking = false; orbit.enabled = true; camera.fov = 36; keys.clear(); stick.x = stick.y = 0;
  stage.classList.remove('in');
  $('look').hidden = false; $('walking').hidden = $('stick').hidden = $('jump').hidden = true;
  caption(''); size(); show(map.open.view);
}

function size() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  dirty = true;
}

const label = new THREE.Vector3();
function names() {
  const hide = walking || !!route;
  $('names').style.display = hide ? 'none' : '';
  if (hide) return;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  for (const s of $('names').children) {
    const p = map.places[s.dataset.i], seen = view === 'all' ? p.loud && map.open.view === 'all' : p.floor === view;
    label.set(p.at[0], p.at[1] + (view === 'all' ? 2.4 : 1.2), p.at[2]).project(camera);
    s.style.display = seen && Math.abs(label.x) < 1 && Math.abs(label.y) < 0.98 ? '' : 'none';
    s.style.transform = `translate(${((label.x + 1) / 2) * w}px, ${((1 - label.y) / 2) * h}px) translate(-50%, -50%)`;
  }
}

function move(dt) {
  const on = (...k) => k.some((c) => keys.has(c));
  let x = (on('KeyD', 'ArrowRight') ? 1 : 0) - (on('KeyA', 'ArrowLeft') ? 1 : 0) + stick.x;
  let y = (on('KeyW', 'ArrowUp') ? 1 : 0) - (on('KeyS', 'ArrowDown') ? 1 : 0) + stick.y;
  const l = Math.hypot(x, y);
  if (l > 1) { x /= l; y /= l; }
  const v = on('ShiftLeft', 'ShiftRight') || Math.hypot(stick.x, stick.y) > 0.92 ? 6.6 : 4.6;
  const s = Math.sin(look.yaw), c = Math.cos(look.yaw);
  walker.step(dt, (x * c - y * s) * v, (-x * s - y * c) * v, jump, on('KeyC', 'ControlLeft'));
  jump = false;
  camera.position.set(walker.at.x, walker.at.y + walker.eye, walker.at.z);
  world.under(walker.depth(...camera.position.toArray()) > 0);
  camera.rotation.set(look.pitch, look.yaw, 0, 'YXZ');
}

let last = 0;
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000 || 0);
  last = now;
  if (walking) { move(dt); dirty = true; }
  else if (orbit.update()) dirty = true;
  if (route) {
    route.t = (route.t + dt / Math.max(3, map.loops[route.i].seconds)) % 1;
    route.runner.position.copy(route.curve.getPointAt(calm ? 0 : route.t));
    dirty = true;
  }
  if (dirty) { dirty = false; renderer.render(world.scene, camera); names(); }
}

function wire() {
  const views = map.levels.map((l) => [l.floor, l.button]);
  views.splice(map.open.view === 'all' ? 0 : views.length, 0, ['all', map.open.button]);
  $('floors').innerHTML = views.map(([v, n]) => `<button data-v="${v}">${n}</button>`).join('');
  $('floors').onclick = (e) => { const v = e.target.dataset.v; if (v) { if (route) pick(null); show(v); } };
  $('routes').innerHTML = map.loops.map((l) => `<button aria-pressed="false"><b>${l.name}</b><span>${l.says}</span><i>${l.seconds} seconds, ${l.metres} metres</i></button>`).join('');
  [...$('routes').children].forEach((b, i) => { b.onclick = () => pick(i); });
  $('names').innerHTML = map.places.map((p, i) => `<span data-i="${i}" class="${p.loud ? '' : 'quiet'}">${p.name}</span>`).join('');
  for (const f of ['upper', 'ground', 'lower']) $('p-' + f).innerHTML = map.places.filter((p) => p.floor === f).map((p) => `<dt>${p.name}</dt><dd>${p.says}</dd>`).join('');
  $('facts').innerHTML = map.facts.map(([n, t]) => `<p><b>${n}</b>${t}</p>`).join('');
  $('walk').onclick = enter;
  $('leave').onclick = leave;
  $('tiny').onclick = () => { tiny = !tiny; tiny ? walker.small() : walker.big(); $('tiny').setAttribute('aria-pressed', tiny); canvas.focus({ preventScroll: true }); };
  $('jump').onpointerdown = () => { jump = true; };
  addEventListener('keydown', (e) => {
    if (!walking) return;
    if (e.code === 'Escape') return leave();
    if (e.code === 'Space') { if (!e.repeat) jump = true; e.preventDefault(); return; }
    if (e.code.startsWith('Arrow')) e.preventDefault();
    keys.add(e.code);
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { if (walking) { drag = [e.pointerId, e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); } });
  canvas.addEventListener('pointermove', (e) => {
    if (!walking || drag?.[0] !== e.pointerId) return;
    look.yaw += (e.clientX - drag[1]) * 0.0045;
    look.pitch = Math.max(-1.3, Math.min(1.3, look.pitch + (e.clientY - drag[2]) * 0.0045));
    drag = [e.pointerId, e.clientX, e.clientY];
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
  const watch = new ResizeObserver(size);
  watch.observe(canvas);
}

try {
  map = await (await fetch(MAP + '.json')).json();
  world = await build(map, MAP + '-props.json', { sea: map.open.sea });
  walker = new Walker(map);
  wire();
  size();
  show(map.open.view);
  $('wait').hidden = true;
  if (new URLSearchParams(location.search).has('still')) window.page = { THREE, map, world, camera, renderer, walker, show, pick, enter, look, orbit, frame, names };
  else renderer.setAnimationLoop(frame);
} catch (e) {
  $('wait').textContent = 'The 3D model could not start in this browser. The pictures below show each level.';
  console.error(e);
}
