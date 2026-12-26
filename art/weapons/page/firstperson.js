// First person: the weapon in gloved hands, played from the same clips the game uses.
// Everything lives in view space, with the eye at the origin looking along -z.
import * as THREE from 'three';
import { GLTFLoader } from './lib/GLTFLoader.js';
import { Recoil } from './recoil.js';

const gltf = new GLTFLoader(), BASE = new URL('./assets/', import.meta.url).href, files = new Map(), rad = THREE.MathUtils.degToRad;
export const IDLE = ['inspect', 0];   // every clip starts and ends in this pose

// { fov, recoil, clips: { name: { length, events: [{ time, name }], tracks: [{ node, slot, read }] } } }
export function loadClips(id) {
  if (!files.has(id)) files.set(id, (async () => {
    const { glb, fov, recoil, clips } = await (await fetch(`${BASE}${id}-clips.json`)).json(), g = await gltf.parseAsync(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, '');
    for (const a of g.animations) clips[a.name].tracks = a.tracks.map(t => { const dot = t.name.lastIndexOf('.'), read = t.createInterpolant(); return { node: t.name.slice(0, dot), slot: t.name.endsWith('quaternion') ? 3 : 0, size: t.getValueSize(), read: time => read.evaluate(time) }; });
    return { fov, recoil, clips };
  })());
  return files.get(id);
}

const a = new THREE.Quaternion(), b = new THREE.Quaternion(), turn = new THREE.Euler();
// Where a joint is once what it hangs on is at "on", and the other way round. Both are [x, y, z, and a quaternion].
const placed = (on, v) => { const q = new THREE.Quaternion(...on.slice(3)); return [...new THREE.Vector3(...v).applyQuaternion(q).add(new THREE.Vector3(...on)).toArray(), ...q.multiply(b.fromArray(v, 3)).toArray()]; };
const seenFrom = (on, v) => { const q = new THREE.Quaternion(...on.slice(3)).invert(); return [...new THREE.Vector3(...v).sub(new THREE.Vector3(...on)).applyQuaternion(q).toArray(), ...q.multiply(b.fromArray(v, 3)).toArray()]; };
const partWay = (f, v, t) => { for (let i = 0; i < 3; i++) v[i] = f[i] + (v[i] - f[i]) * t; a.fromArray(f, 3).slerp(b.fromArray(v, 3), t).toArray(v, 3); return v; };
export class FirstPerson {
  constructor() { this.root = new THREE.Group(); this.hub = new THREE.Group(); this.hub.name = 'weapon'; this.root.add(this.hub); this.now = new Map(); this.from = null; }
  // weapon: loaded model, set: its clips, cut: loaded gloves. Models are shared between views, so this
  // takes them back before every picture.
  wear(weapon, set, cut) {
    const parts = [weapon.root, cut.sides.left.root, cut.sides.right.root]; for (const p of parts) if (p.parent !== this.hub) this.hub.add(p);
    const key = weapon.def.id + '/' + cut.id; if (this.key === key) return; this.key = key; this.set = set; this.weapon = weapon; this.recoil = new Recoil(set.recoil); this.from = null; this.now.clear(); this.hub.children = parts;
    this.rest = new Map([['weapon', { node: this.hub, at: [0, 0, 0, 0, 0, 0, 1] }]]);
    // A second magazine, for clips in which the hand brings the new one while the old one is still in the weapon.
    if (!weapon.spare) weapon.spare = Object.values(set.clips).some(c => c.events.some(e => e.name === 'spare')) ? weapon.meshes.filter(m => m.name === 'magazine' || m.name === 'rounds').map(m => { const s = m.clone(); s.name = m.name.replace('magazine', 'spare').replace('rounds', 'spare-rounds'); s.visible = false; s.like = m; m.parent.add(s); return s; }) : [];
    for (const m of [...weapon.meshes, ...weapon.spare]) this.rest.set(m.name, { node: m, at: [0, 0, 0, 0, 0, 0, 1] });
    for (const [name, side] of Object.entries(cut.sides)) { this.rest.set(name, { node: side.root, at: [0, 0, 0, 0, 0, 0, 1] }); for (const [n, o] of Object.entries(side.bones)) this.rest.set(o.name, { node: o, at: [...side.seat[n].toArray(), ...side.rest[n].toArray()] }); }
  }
  // Remember the pose on screen, so the next clip can ease in from it.
  hold() { this.from = new Map([...this.now].map(([k, v]) => [k, v.slice()])); }
  // Put everything where a clip has it at one moment. mix: how far the ease from the held pose has come. apart: the left hand
  // is off the weapon meanwhile, so it moves past it and not along with it, as in game/play/carry.cpp.
  pose(name, t, { mix = 1, apart = false, yaw = 0, pitch = 0, x = 0, y = 0, z = 0 } = {}) {
    const clip = this.set.clips[name]; t = Math.min(t, clip.length);
    for (const [k, r] of this.rest) { let v = this.now.get(k); if (!v) this.now.set(k, v = [...r.at]); else for (let i = 0; i < 7; i++) v[i] = r.at[i]; }
    for (const c of clip.tracks) { const v = this.now.get(c.node); if (!v) continue; const s = c.read(t); for (let i = 0; i < c.size; i++) v[c.slot + i] = s[i]; }
    const when = name => clip.events.find(e => e.name === name)?.time ?? Infinity; for (const s of this.weapon.spare) s.material = s.like.material, s.visible = t >= when('spare') && t < when('swap');
    const on = this.now.get('weapon'), wrist = this.now.get('left-wrist'), was = mix < 1 && this.from, hand = was && apart && partWay(placed(was.get('weapon'), was.get('left-wrist')), placed(on, wrist), mix);
    if (was) for (const [k, v] of this.now) if (was.has(k)) partWay(was.get(k), v, mix);
    if (hand) seenFrom(on, hand).forEach((x, i) => { wrist[i] = x; });
    this.recoil.putOn(this.now);
    this.weapon.root.position.set(0, 0, 0); this.weapon.root.quaternion.identity();
    for (const [k, r] of this.rest) { const v = this.now.get(k); r.node.position.fromArray(v); r.node.quaternion.fromArray(v, 3); }
    this.root.position.set(x, y, z); this.root.quaternion.setFromEuler(turn.set(rad(pitch), rad(yaw), 0, 'YXZ')); this.root.updateMatrixWorld(true);
  }
  // A named point on the weapon, in view space, with the barrel direction.
  point(name) { const s = this.weapon.sockets[name]; return s && s.clone().applyMatrix4(this.hub.matrixWorld); }
  way(x, y, z) { return new THREE.Vector3(x, y, z).transformDirection(this.hub.matrixWorld); }
  // around: walk round one hand instead of looking through the player's eyes. { at: [sockets to try], yaw, pitch } with yaw 0 in front of the muzzle and 90 on the left.
  camera(cam, w, h, around) {
    cam.up.set(0, 1, 0);
    if (around) {
      const at = this.point(around.at.find(n => this.weapon.sockets[n])), y = rad(around.yaw), p = rad(around.pitch), far = .62 * Math.max(1, 1.5 * h / w);
      cam.position.copy(at).addScaledVector(this.way(Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)), far); cam.up.copy(this.way(0, 1, 0)); cam.lookAt(at); cam.aspect = w / h; cam.fov = 26; cam.near = .02; return;
    }
    cam.position.set(0, 0, 0); cam.quaternion.identity(); cam.aspect = w / h; const wide = Math.tan(rad(this.set.fov / 2)) * 1.5; cam.fov = Math.max(this.set.fov, 2 * Math.atan(wide / cam.aspect) * 180 / Math.PI); cam.near = .02; }
}
