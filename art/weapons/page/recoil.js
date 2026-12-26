// How the weapon jumps in the hands at a shot: game/play/recoil.cpp once more, with the same numbers from roster/recoil.py.
// Every shot pushes it and springs bring it back, so a burst adds up. The elbows stay nearly where they are.
import * as THREE from 'three';

const STEP = .002, BURST = .25, HAMMER = .07, HELD_DOWN = .35, FOREARM = .25, ELBOW = .35, RAD = Math.PI / 180;
const Q = (v, at = 3) => new THREE.Quaternion().fromArray(v, at), V = v => new THREE.Vector3(v[0], v[1], v[2]), turn = (x, y, z, by) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(x, y, z), by);
// From -1 to 1, the same for the same shot.
function chance(shot, what) {
  let v = (Math.imul(shot, 0x9E3779B9) + Math.imul(what, 0x85EBCA6B)) >>> 0;
  v = Math.imul(v ^ (v >>> 15), 0x2C1B3C6D) >>> 0; v = Math.imul(v ^ (v >>> 12), 0x297A2D39) >>> 0;
  return ((v ^ (v >>> 15)) >>> 8) / 8388608 - 1;
}

export class Recoil {
  constructor(numbers) { this.n = numbers; this.back = [0, 0]; this.up = [0, 0]; this.side = [0, 0]; this.roll = [0, 0]; this.push = 0; this.since = 10; this.knock = this.burst = this.shots = 0; }
  get busy() { return this.n && this.since < 1; }
  shot() {
    const n = this.n; if (!n) return;
    this.burst = this.since < BURST ? this.burst + 1 : 1; this.shots++;
    const firm = (this.burst > 2 ? n.braced : 1) * (this.since < HAMMER ? HELD_DOWN : 1); this.push = firm * (1 + .4 * n.loose * chance(this.shots, 1));
    this.back[1] += n.back[0] * this.push; this.up[1] += n.up[0] * firm * (1 + n.loose * chance(this.shots, 2));
    this.side[1] -= n.side[0] * firm * (.25 + chance(this.shots, 3)); this.roll[1] += n.roll[0] * firm * (.35 + chance(this.shots, 4));
    this.since = this.knock = 0;
  }
  update(seconds) {
    const n = this.n; if (!n || this.since > 3) return;
    for (let left = Math.min(seconds, .1); left > 1e-9; left -= STEP) {
      const step = Math.min(left, STEP);
      for (; this.knock < n.knocks.length && n.knocks[this.knock][0] <= this.since; this.knock++) { this.back[1] += n.back[0] * this.push * n.knocks[this.knock][1]; this.up[1] += n.up[0] * this.push * n.knocks[this.knock][2]; }
      for (const k of ['back', 'up', 'side', 'roll']) { const s = this[k]; s[1] += (-n[k][1] * s[0] - n[k][2] * s[1]) * step; s[0] += s[1] * step; }
      this.since += step;
    }
  }
  // now: where each node is, as [x, y, z, and a quaternion] by name. The arms are children of the wrists, and those of the weapon.
  putOn(now) {
    if (!this.n || this.since > 3) return;
    const about = V(this.n.about), by = turn(0, 1, 0, this.side[0] * RAD).multiply(turn(-1, 0, 0, this.up[0] * RAD)).multiply(turn(0, 0, -1, this.roll[0] * RAD));
    const move = about.clone().sub(about.clone().applyQuaternion(by)); move.z -= this.back[0];
    const weapon = now.get('weapon'), was = Q(weapon), wasAt = V(weapon), is = was.clone().multiply(by), isAt = wasAt.clone().add(move.applyQuaternion(was));
    isAt.toArray(weapon); is.toArray(weapon, 3);
    for (const side of ['left', 'right']) {
      const wrist = now.get(side + '-wrist'), arm = now.get(side + '-forearm'); if (!wrist || !arm) continue;
      const hand = Q(wrist), start = V(arm).applyQuaternion(hand).add(V(wrist)), along = new THREE.Vector3(0, 0, -FOREARM).applyQuaternion(hand.clone().multiply(Q(arm)));
      const end = start.clone().add(along), before = end.clone().applyQuaternion(was).add(wasAt), carried = end.applyQuaternion(is).add(isAt), from = start.applyQuaternion(is).add(isAt);
      const bend = new THREE.Quaternion().setFromUnitVectors(carried.clone().sub(from).normalize(), before.lerp(carried, ELBOW).sub(from).normalize()), held = is.clone().multiply(hand);
      held.clone().invert().multiply(bend).multiply(held).multiply(Q(arm)).normalize().toArray(arm, 3);
    }
  }
}
