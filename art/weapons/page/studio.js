// One renderer, many views. Every picture on the page is drawn here under the shared plaza light,
// then copied to the canvas that asked for it.
import * as THREE from 'three';
import { Compositor, weaponMaterial } from './finish.js';
import { loadWeapon, needArt, artOf } from './model.js';
import { loadCut, loadArm, gloveSubject, wearArm, bend, REST_HANDS } from './hands.js';
import { GLOVE_CUTS } from './data.js';

// From the shared art foundations, Active Hunt light.
export const SUN = { color: '#ffe0c5', intensity: 3.4, elevation: 34, azimuth: -40 };
const rad = THREE.MathUtils.degToRad;

export class Studio {
  constructor() {
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.0; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.setClearColor(0, 0);
    this.scene = new THREE.Scene(); this.cam = new THREE.PerspectiveCamera(20, 2, .02, 20);
    this.sun = new THREE.DirectionalLight(SUN.color, SUN.intensity); this.sun.castShadow = true; const s = this.sun.shadow; s.mapSize.set(2048, 2048); s.bias = -.0006; s.normalBias = .0016; s.radius = 3;
    this.scene.add(this.sun, this.sun.target); this.rig = new THREE.Group(); this.scene.add(this.rig);
    this.flash = new THREE.PointLight('#ffb45e', 0, 1.6, 1.6); this.scene.add(this.flash);   // always present, so a shot never rebuilds the shaders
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
  texture(size) { let t = this.pool.find(p => !p.busy && p.width === size); if (!t) this.pool.push(t = this.comp.target(size)); t.busy = true; return t; }
  // A "look" is a weapon plus finish, wear and pattern number, painted into its own textures.
  async look(def, finish, { wear = .02, seed = 1, size = 2048 } = {}) {
    const [weapon] = await Promise.all([loadWeapon(def), needArt(finish)]); return this.dress(weapon, finish, wear, seed, size);
  }
  // The same for a pair of gloves, on the arms of one Hunter. skin: an entry of GLOVES, of GLOVE_CUTS for the
  // plain pair, or the pair a Hunter owns. arms: whether their sleeves are needed.
  async gloves(skin, hunter, { wear = .02, seed = 1, size = 2048, arms = true } = {}) {
    const base = skin.cut ? GLOVE_CUTS.find(c => c.id === skin.cut) : skin, finish = skin.cut ? skin : null, [cut, arm] = await Promise.all([loadCut(base.model || base.id), arms && loadArm(hunter.id), needArt(finish)]);
    return Object.assign(this.dress(gloveSubject(cut, { id: skin.id, stock: { ...base.stock, skin: hunter.skin, nail: hunter.nail }, artOf }), finish, wear, seed, size), { cut, arm, skin, hunter });
  }
  dress(weapon, finish, wear, seed, size) {
    const target = this.texture(size), L = { weapon, finish, wear, seed, target, mat: weaponMaterial(), dirty: true, free() { target.busy = false; L.mat.dispose(); } }; L.mat.apply(target, finish); return L;
  }
  set(L, o) { Object.assign(L, o); L.dirty = true; }
  paint(L) { if (L.dirty) { this.comp.paint(L.target, L.weapon, L.finish, L.wear, L.seed); L.dirty = false; } }
  wearGloves(G, sleeves) { if (sleeves) wearArm(G.cut, G.arm); for (const s of Object.values(G.cut.sides)) { s.mesh.glove.material = G.mat; s.mesh.glove.morphTargetInfluences[0] = G.hunter.breadth; if (s.mesh.arm) s.mesh.arm.visible = sleeves; } }

  // pose: { yaw, pitch, zoom, at, sunAz, sun, sky, foot }, plus for a weapon in the hands
  // { hands: a FirstPerson, gloves: a glove look, clip, time, view, effects, now }.
  // foot is the share of the height kept free at the bottom, for buttons.
  draw(L, w, h, pose = {}) {
    const { r, rig, cam, sun, scene } = this; this.paint(L); if (pose.gloves) this.paint(pose.gloves);
    if (w > this.w || h > this.h) { this.w = Math.max(this.w, w); this.h = Math.max(this.h, h); r.setPixelRatio(1); r.setSize(this.w, this.h, false); }
    for (const c of [...rig.children]) rig.remove(c); rig.position.set(0, 0, 0); rig.quaternion.identity(); cam.clearViewOffset(); cam.aspect = w / h; this.flash.intensity = 0;
    const paint = L.mat.userData.u.uShiftMode; if (paint.value >= 2) paint.value = (paint.value >= 4 ? 4 : 2) + (pose.hands && !pose.around ? 1 : 0);
    const shade = pose.hands ? this.first(L, w, h, pose) : L.cut ? this.pair(L, pose) : this.alone(L, pose);
    const az = rad(pose.sunAz ?? SUN.azimuth) + shade.turn, el = rad(shade.high ?? SUN.elevation);
    sun.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(2).add(shade.mid); sun.target.position.copy(shade.mid); sun.target.updateMatrixWorld(); sun.intensity = SUN.intensity * (pose.sun ?? 1);
    const c = sun.shadow.camera; c.left = c.bottom = -shade.reach; c.right = c.top = shade.reach; c.near = .5; c.far = 3.5; c.updateProjectionMatrix();
    scene.environmentIntensity = shade.sky * (pose.sky ?? 1); scene.environmentRotation.set(0, az - rad(SUN.azimuth) + (shade.env || 0), 0);
    cam.updateProjectionMatrix(); r.setViewport(0, 0, w, h); r.setScissor(0, 0, w, h); r.setScissorTest(true); r.setRenderTarget(null); r.setClearColor(0, 0); r.clear(); r.render(scene, cam);
  }
  // The weapon by itself. Yaw 0 shows the ejection side with the muzzle to the right.
  alone(L, pose) {
    const { rig, cam } = this, W = L.weapon, F = W.def.focus, near = pose.at || 0; rig.add(W.root);
    // "at" slides the turning point from the middle of the weapon (0) to its main panel (1)
    W.root.quaternion.identity(); W.root.position.copy(W.mid).negate(); W.root.position.y -= F.y / 1000 * near; W.root.position.z -= F.x / 1000 * near;
    for (const m of W.meshes) { m.material = L.mat; m.position.set(0, 0, 0); m.quaternion.identity(); }
    rig.quaternion.setFromEuler(new THREE.Euler(rad(pose.pitch || 0), rad(pose.yaw || 0), 0, 'XYZ')).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rad(90), 0)));
    const foot = pose.foot || 0, half = Math.tan(rad(10)), long = Math.max(W.size.z, W.size.y * .9), dist = Math.max(Math.max(W.size.y, long * .30) * 1.22 / (1 - foot) / 2 / half, long * 1.10 / 2 / half / cam.aspect) / (pose.zoom || 1) + W.size.x;
    cam.fov = 20; cam.near = .02; cam.position.set(0, 0, dist); cam.lookAt(0, 0, 0); rig.position.set((pose.x || 0) * W.size.z, (pose.y || 0) * W.size.y + foot * half * dist, 0);
    return { mid: rig.position, reach: Math.max(W.size.z, W.size.y) * (.62 + .4 * near), sky: 2, turn: 0 };
  }
  // A pair of gloves, backs towards you, each hand turning on its own wrist. With sleeves the arms come in from
  // the lower corners, as they do in the player's view.
  pair(L, pose) {
    const { rig, cam } = this, foot = pose.foot || 0, half = Math.tan(rad(11)), sleeves = !!pose.sleeves, [wide, high] = sleeves ? [.74, .33] : [.30, .235];
    const dist = Math.max(high / (1 - foot) / 2 / half, wide / 2 / half / cam.aspect) / (pose.zoom || 1) + .04; this.wearGloves(L, sleeves);
    for (const [name, side] of Object.entries(L.cut.sides)) {
      const P = REST_HANDS[name], lean = new THREE.Group(), spot = new THREE.Group(), tilt = new THREE.Group(); bend(side, P.bend); side.root.position.set(0, sleeves ? 0 : -.085, 0); side.root.quaternion.copy(REST_HANDS.up); tilt.rotation.set(...P.tilt.map(rad), 'YXZ'); tilt.add(side.root);
      spot.rotation.set(rad(pose.pitch || 0), rad(pose.yaw || 0), 0, 'XYZ'); spot.add(tilt); lean.position.fromArray(sleeves ? P.apart : P.at); if (sleeves) { lean.rotation.z = rad(P.lean); lean.position.x *= 1.2 - .2 * Math.cos(rad(pose.yaw || 0)); /* turned round, the fingers point inwards */ } lean.add(spot); rig.add(lean);
    }
    cam.fov = 22; cam.near = .02; cam.position.set(0, .05, dist); cam.lookAt(0, 0, 0); rig.position.set(pose.x || 0, foot * half * dist, 0);
    return { mid: rig.position, reach: sleeves ? .45 : .22, sky: 2, turn: 0 };
  }
  // In the player's hands. part: only this piece of the view, as { x, y, w, h } from 0 to 1.
  first(L, w, h, pose) {
    const { rig, cam } = this, H = pose.hands, G = pose.gloves; this.wearGloves(G, true);
    for (const m of L.weapon.meshes) m.material = L.mat; H.wear(L.weapon, pose.set, G.cut); H.pose(pose.clip, pose.time, pose.view); rig.add(H.root);
    if (pose.effects) { rig.add(pose.effects.root); this.flash.intensity = pose.effects.update(pose.now, H) * (pose.calm ? 0 : 1); const m = this.flash.intensity && H.point('muzzle'); if (m) this.flash.position.copy(m).addScaledVector(H.way(0, 0, 1), .05); }
    const part = pose.part, W = part ? w / part.w : w, high = part ? h / part.h : h;
    H.camera(cam, W, high, pose.around); if (part) cam.setViewOffset(W, high, part.x * W, part.y * high, w, h); return { mid: new THREE.Vector3(.1, -.15, -.5), reach: .6, high: 49, sky: 1.7, turn: rad(-17), env: rad(197) };
  }
  blit(ctx, w, h) { ctx.clearRect(0, 0, w, h); ctx.drawImage(this.r.domElement, 0, this.h - h, w, h, 0, 0, w, h); }
}
