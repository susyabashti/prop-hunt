// First-person arms: loads a pair of gloved hands and bends them into the grips solved for each weapon.
import * as THREE from 'three';
import { GLTFLoader } from './lib/GLTFLoader.js';

const gltf = new GLTFLoader(), tex = new THREE.TextureLoader(), BASE = new URL('./assets/', import.meta.url).href;
// How a pair is held up to be looked at: fingers a little curled, thumbs in.
const fan = rows => Object.fromEntries(['index', 'middle', 'ring', 'pinky'].flatMap((f, i) => ['proximal', 'intermediate', 'distal'].map((p, k) => [`${f}-finger-phalanx-${p}`, [rows[i][k], 0, 0]])));
export const REST_HANDS = {
  up: new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(-1, 0, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0))),
  left: { at: [-.066, 0, 0], apart: [-.135, .015, 0], lean: -58, tilt: [-6, 16, 9], bend: { ...fan([[8, 10, 6], [12, 14, 8], [16, 18, 10], [20, 22, 12]]), 'thumb-metacarpal': [4, 8, 12] } },
  right: { at: [.066, 0, .012], apart: [.135, .015, .012], lean: 58, tilt: [-6, -22, -9], bend: { ...fan([[14, 20, 12], [20, 28, 16], [26, 34, 18], [30, 38, 20]]), 'thumb-metacarpal': [8, 10, 16] } },
};
export const GLOVE_ZONES = ['main', 'panel', 'pad', 'trim', 'lining', 'metal', 'thread', 'skin', 'nail'];
const AXES = new THREE.Matrix3(0, 0, 1, 1, 0, 0, 0, 1, 0), rad = THREE.MathUtils.degToRad, cuts = new Map();

export function loadCut(id) {
  if (cuts.has(id)) return cuts.get(id);
  const job = (async () => {
    const [{ glb }, mask, detail] = await Promise.all([fetch(`${BASE}hands-${id}.json`).then(r => r.json()), tex.loadAsync(`${BASE}hands-${id}-masks.webp`), tex.loadAsync(`${BASE}hands-${id}-detail.webp`)]);
    const g = await gltf.parseAsync(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, '');
    for (const t of [mask, detail]) { t.flipY = true; t.colorSpace = THREE.NoColorSpace; } mask.minFilter = mask.magFilter = THREE.LinearFilter; mask.generateMipmaps = false;
    const sides = {}; for (const side of ['left', 'right']) {
      const root = g.scene.getObjectByName(side), bones = {}, rest = {}, seat = {}, mesh = {};
      root.traverse(o => { if (o.isBone) { const n = o.name.replace(side + '-', ''); bones[n] = o; rest[n] = o.quaternion.clone(); seat[n] = o.position.clone(); } if (o.isSkinnedMesh) { mesh[o.name.replace(side + '-', '')] = o; o.frustumCulled = false; o.castShadow = o.receiveShadow = true;
        const u = o.geometry.getAttribute('uv'), v = new Float32Array(u.count * 2); for (let i = 0; i < u.count; i++) { v[2 * i] = u.getX(i); v[2 * i + 1] = 1 - u.getY(i); } o.geometry.setAttribute('uv', new THREE.BufferAttribute(v, 2));
        const z = o.geometry.getAttribute('_zone'), f = new Float32Array(u.count); if (z) for (let i = 0; i < u.count; i++) f[i] = z.getX(i); o.geometry.setAttribute('zone', new THREE.BufferAttribute(f, 1)); } });
      sides[side] = { root, bones, rest, seat, mesh, sign: side === 'left' ? 1 : -1 };
    }
    return { id, sides, mask, detail };
  })();
  cuts.set(id, job); return job;
}
// What the finish compositor needs: a "weapon" made of one flat mesh.
const box = { x: 100, y: 60 };
export function gloveSubject(cut, def) {
  return { def: { glove: true, zones: GLOVE_ZONES, axes: AXES, mm: [290, 290], focus: { x: 60, y: 0, h: 80 }, art: { w: 220, x: 60, y: 0 }, ...def }, mask: cut.mask, detail: cut.detail, half: 12, origin: new THREE.Vector3(), max: new THREE.Vector3(box.x, 0, 0), min: new THREE.Vector3(-box.x, 0, 0),
    art: def.artOf, uvMeshes: mat => { const m = new THREE.Mesh(cut.sides.left.mesh.glove.geometry, mat); m.frustumCulled = false; return [m]; } };
}
// A Hunter's forearms and sleeves, finished surfaces and all. They move on the bones of whichever gloves are worn.
const arms = new Map(), REST = new THREE.Matrix4();
export function loadArm(who) {
  if (!arms.has(who)) arms.set(who, (async () => {
    const [{ glb }, ...maps] = await Promise.all([fetch(`${BASE}arm-${who}.json`).then(r => r.json()), ...['color', 'normal', 'orm'].map(n => tex.loadAsync(`${BASE}arm-${who}-${n}.webp`))]);
    for (const t of maps) { t.flipY = false; t.wrapS = THREE.RepeatWrapping; t.anisotropy = 8; } maps[0].colorSpace = THREE.SRGBColorSpace;
    const [map, normalMap, orm] = maps, mat = new THREE.MeshStandardMaterial({ map, normalMap, aoMap: orm, roughnessMap: orm, metalnessMap: orm, metalness: 0, roughness: 1, normalScale: new THREE.Vector2(1, -1) });
    const g = await gltf.parseAsync(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, ''), shape = {};
    for (const side of ['left', 'right']) { shape[side] = g.scene.getObjectByName(side + '-arm').geometry; shape[side].setAttribute('uv1', shape[side].getAttribute('uv')); }
    return { who, mat, shape };
  })());
  return arms.get(who);
}
export function wearArm(cut, arm) {
  for (const [name, side] of Object.entries(cut.sides)) {
    if (!side.mesh.arm) { const m = side.mesh.arm = new THREE.SkinnedMesh(arm.shape[name], arm.mat); m.frustumCulled = false; m.castShadow = m.receiveShadow = true; side.root.add(m); m.bind(new THREE.Skeleton([side.bones.wrist, side.bones.forearm], [REST, REST]), REST); }
    side.mesh.arm.geometry = arm.shape[name]; side.mesh.arm.material = arm.mat;
  }
}
const q = new THREE.Quaternion(), e = new THREE.Euler();
// angles: { bone: [flex, spread, twist] } in degrees, the same for either hand
export function bend(side, angles) {
  for (const n in side.bones) { const a = angles[n], b = side.bones[n]; b.position.copy(side.seat[n]); b.quaternion.copy(side.rest[n]); if (a) b.quaternion.multiply(q.setFromEuler(e.set(rad(a[0]), rad(a[1] || 0) * side.sign, rad(a[2] || 0) * side.sign, 'YXZ'))); }
}

