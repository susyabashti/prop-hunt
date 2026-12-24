// One renderer, many views. Every picture on the page is drawn here under the shared plaza light,
// then copied to the canvas that asked for it.
import * as THREE from 'three';
import { Compositor, weaponMaterial } from './finish.js';
import { loadWeapon, needArt } from './model.js';

// From the shared art foundations, Active Hunt light.
export const SUN = { color: '#ffe0c5', intensity: 3.4, elevation: 34, azimuth: -40 };
const rad = THREE.MathUtils.degToRad;

export class Studio {
  constructor() {
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.0; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.setClearColor(0, 0);
    this.scene = new THREE.Scene(); this.cam = new THREE.PerspectiveCamera(20, 2, .02, 20);
    this.sun = new THREE.DirectionalLight(SUN.color, SUN.intensity); this.sun.castShadow = true; const s = this.sun.shadow; s.mapSize.set(2048, 2048); s.bias = -.00025; s.normalBias = .0012; s.radius = 3;
    this.scene.add(this.sun, this.sun.target); this.rig = new THREE.Group(); this.scene.add(this.rig);
    this.comp = new Compositor(r); this.pool = []; this.w = this.h = 0;
  }
  async init() {
    // The plaza's light as one picture: colour in the top half, its power-of-two exponent in the bottom half.
    const img = await new THREE.ImageLoader().loadAsync(new URL('./assets/plaza-light.webp', import.meta.url).href), w = img.width, h = img.height / 2;
    const ctx = Object.assign(document.createElement('canvas'), { width: w, height: h * 2 }).getContext('2d', { willReadFrequently: true }); ctx.drawImage(img, 0, 0);
    const px = ctx.getImageData(0, 0, w, h * 2).data, half = new Uint16Array(w * h * 4), low = w * h * 4;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4, o = ((h - 1 - y) * w + x) * 4, k = 2 ** (px[low + i] - 136); for (let c = 0; c < 3; c++) half[o + c] = THREE.DataUtils.toHalfFloat(Math.min(65000, px[i + c] * k)); half[o + 3] = 15360; }
    const t = new THREE.DataTexture(half, w, h, THREE.RGBAFormat, THREE.HalfFloatType); t.minFilter = t.magFilter = THREE.LinearFilter; t.colorSpace = THREE.LinearSRGBColorSpace; t.mapping = THREE.EquirectangularReflectionMapping; t.needsUpdate = true;
    const p = new THREE.PMREMGenerator(this.r); this.env = p.fromEquirectangular(t).texture; this.scene.environment = this.env; t.dispose(); p.dispose();
  }
  // A "look" is a weapon plus finish, wear and pattern number, painted into its own textures.
  async look(def, finish, { wear = .02, seed = 1, size = 2048 } = {}) {
    const [weapon] = await Promise.all([loadWeapon(def), needArt(finish)]);
    const target = this.pool.find(p => !p.busy && p.width === size) || Object.assign(this.comp.target(size), {}); if (!this.pool.includes(target)) this.pool.push(target); target.busy = true;
    const L = { weapon, finish, wear, seed, target, mat: weaponMaterial(), dirty: true, free() { target.busy = false; L.mat.dispose(); } };
    L.mat.apply(target, finish); return L;
  }
  set(L, o) { Object.assign(L, o); if (o.finish !== undefined) L.mat.apply(L.target, o.finish); L.dirty = true; }
  // pose: {yaw, pitch, roll, zoom, x, y, sunAz, sunEl, sun, sky, move: {part: [x,y,z]}, held, foot}
  // foot is the share of the height kept free at the bottom, for buttons
  draw(L, w, h, pose = {}) {
    const { r, rig, cam, sun, scene } = this, W = L.weapon;
    if (L.dirty) { this.comp.paint(L.target, W, L.finish, L.wear, L.seed); L.dirty = false; }
    if (w > this.w || h > this.h) { this.w = Math.max(this.w, w); this.h = Math.max(this.h, h); r.setPixelRatio(1); r.setSize(this.w, this.h, false); }
    rig.children.length = 0; rig.add(W.root);
    // "at" slides the turning point from the middle of the weapon (0) to its main panel (1)
    const F = W.def.focus, near = pose.at || 0; W.root.position.copy(W.mid).negate(); W.root.position.y -= F.y / 1000 * near; W.root.position.z -= F.x / 1000 * near; for (const m of W.meshes) { m.material = L.mat; const mv = pose.move?.[m.name]; m.position.set(mv?.[0] || 0, mv?.[1] || 0, mv?.[2] || 0); }
    // yaw 0 shows the ejection side with the muzzle to the right
    rig.rotation.set(0, 0, 0); rig.position.set(0, 0, 0);
    const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(rad(pose.pitch || 0), rad((pose.yaw || 0)), 0, 'XYZ'));
    const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rad(90), 0)), roll = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), rad(pose.roll || 0)), spin = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), rad(pose.spin || 0));
    const rest = q.clone().multiply(roll).multiply(flat); rig.quaternion.copy(q.multiply(spin).multiply(roll).multiply(flat));
    const hub = pose.spin && W.sockets.ring ? W.sockets.ring.clone().add(W.root.position) : null, slip = hub ? hub.clone().applyQuaternion(rest).sub(hub.clone().applyQuaternion(rig.quaternion)) : new THREE.Vector3();
    cam.aspect = w / h;
    const long = Math.max(W.size.z, W.size.y * .9), fitW = long * 1.10, fitH = Math.max(W.size.y, long * .30) * 1.22; cam.fov = 20; const half = Math.tan(rad(10));
    const foot = pose.foot || 0, dist = Math.max(fitH / (1 - foot) / 2 / half, fitW / 2 / half / cam.aspect) / (pose.zoom || 1) + W.size.x;
    if (pose.held) { this.held(W, pose); } else { cam.position.set(0, 0, dist); cam.lookAt(0, 0, 0); rig.position.set((pose.x || 0) * W.size.z, (pose.y || 0) * W.size.y + foot * half * dist, 0).add(slip); }
    const az = rad(pose.sunAz ?? SUN.azimuth), el = rad(pose.sunEl ?? SUN.elevation), R = Math.max(W.size.z, W.size.y) * (.62 + .4 * near);
    sun.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(2).add(rig.position); sun.target.position.copy(rig.position); sun.target.updateMatrixWorld(); sun.intensity = SUN.intensity * (pose.sun ?? 1);
    const c = sun.shadow.camera; c.left = c.bottom = -R; c.right = c.top = R; c.near = .5; c.far = 3.5; c.updateProjectionMatrix();
    scene.environmentIntensity = 2.0 * (pose.sky ?? 1); scene.environmentRotation.set(0, az - rad(SUN.azimuth), 0);
    cam.updateProjectionMatrix(); r.setViewport(0, 0, w, h); r.setScissor(0, 0, w, h); r.setScissorTest(true); r.setRenderTarget(null); r.setClearColor(0, 0); r.clear(); r.render(scene, cam);
  }
  held(W, pose) {
    // first person: weapon low and right, pointing at the crosshair, turning around the hand
    const { cam, rig } = this, h = pose.hold || {}, small = W.size.z < .4, blade = W.def.slot === 'Melee';
    const g = (blade && h.spin && W.sockets.ring || W.sockets.grip).clone().add(W.root.position);
    cam.fov = 50; cam.position.set(0, 0, 0); cam.rotation.set(0, 0, 0);
    const base = new THREE.Quaternion().setFromEuler(blade ? new THREE.Euler(rad(18), rad(180 + 62), rad(-8), 'YXZ') : new THREE.Euler(rad(2.5), rad(180 + 5), rad(-3), 'YXZ'));
    const turn = new THREE.Quaternion().setFromEuler(new THREE.Euler(rad((h.pitch || 0) + (pose.sway?.[1] || 0)), rad((h.yaw || 0) * (blade ? .35 : 1) + (pose.sway?.[0] || 0)), rad(h.roll || 0), 'YXZ'));
    rig.quaternion.copy(turn.multiply(base)).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), rad(h.spin || 0)));
    const at = new THREE.Vector3((blade ? .10 : .125) + (h.x || 0), (small ? -.135 : -.165) + (h.y || 0), (small ? -.40 : -.36) + (h.z || 0)); rig.position.copy(at.sub(g.applyQuaternion(rig.quaternion)));
  }
  blit(ctx, w, h) { ctx.clearRect(0, 0, w, h); ctx.drawImage(this.r.domElement, 0, this.h - h, w, h, 0, 0, w, h); }
}
