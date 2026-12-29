// Walking through the block model: the same step, jump, swim and speed numbers as the game, on simpler shapes.
import * as THREE from 'three';
import { corners } from './world.js';

const STEP = 0.34, GRAVITY = 19, JUMP = 6.2;
const SWIM = 2.7, DIVE = 2.2, RISE = 2.4, OUT = 8;

export class Walker {
  constructor(map) {
    this.boxes = [...map.solids, ...map.unseen].map((s) => {
      const q = s.turn ? new THREE.Quaternion(...s.turn) : new THREE.Quaternion();
      const leaning = Math.abs(q.x) + Math.abs(q.z) > 1e-3;
      return { s, q, back: q.clone().invert(), leaning, yaw: 2 * Math.atan2(q.y, q.w), x: s.at[0], y: s.at[1], z: s.at[2], w: s.size[0] / 2, h: s.size[1], d: s.size[2] / 2,
        round: s.shape !== 'box', top: s.at[1] + s.size[1], far: Math.hypot(...s.size) };
    });
    this.waters = map.waters || [];
    this.grounds = map.grounds || [];
    this.at = new THREE.Vector3();
    this.speed = new THREE.Vector3();
    this.grounded = true;
    this.big();
  }
  big() { this.r = 0.3; this.tall = 1.75; this.eye = 1.62; this.sunk = 1.3; }
  small() { this.r = 0.2; this.tall = 0.3; this.eye = 0.3; this.sunk = 0.18; }

  // How deep a point is under water, or 0.
  depth(x, y, z) {
    const w = this.waters.find(({ lo, hi }) => x > lo[0] && x < hi[0] && z > lo[2] && z < hi[2] && y > lo[1] - 0.1 && y < hi[1]);
    return w ? w.hi[1] - y : 0;
  }

  // How high uneven ground is at a point and how much its surface faces up, or null where it has a hole.
  land(g, x, z) {
    const i = Math.floor((x - g.at[0]) / g.cell), j = Math.floor((z - g.at[2]) / g.cell);
    if (!g.cover[j]?.[i] || g.cover[j][i] === ' ') return null;
    for (const [a, b, c] of corners(g, i, j)) {
      const d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2]);
      const u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d, v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d;
      if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
      const n = new THREE.Vector3(...b).sub(new THREE.Vector3(...a)).cross(new THREE.Vector3(...c).sub(new THREE.Vector3(...a))).normalize();
      return { y: u * a[1] + v * b[1] + (1 - u - v) * c[1], n };
    }
    return null;
  }
  // A slope that is too steep, or a wall of snow.
  blocked() {
    for (const g of this.grounds) {
      if (g.ceiling) continue;
      const here = this.land(g, this.at.x, this.at.z);
      if (!here || here.y <= this.at.y + 0.02 || here.y > this.at.y + this.tall) continue;
      if (here.n.y > 0.64 && here.y < this.at.y + STEP) continue;
      return here.n;
    }
    return null;
  }

  // How high the surface of a leaning board is under a point, or null.
  surface(b, x, z) {
    const n = new THREE.Vector3(0, 1, 0).applyQuaternion(b.q);
    if (n.y < 0.3) return null;
    const top = new THREE.Vector3(0, b.h, 0).applyQuaternion(b.q).add(new THREE.Vector3(b.x, b.y, b.z));
    const y = top.y - (n.x * (x - top.x) + n.z * (z - top.z)) / n.y;
    const l = new THREE.Vector3(x - b.x, y - b.y, z - b.z).applyQuaternion(b.back);
    return Math.abs(l.x) <= b.w + 0.02 && Math.abs(l.z) <= b.d + 0.02 ? y : null;
  }
  local(b, x, z) {
    const c = Math.cos(b.yaw), s = Math.sin(b.yaw), dx = x - b.x, dz = z - b.z;
    return [dx * c - dz * s, dx * s + dz * c];
  }
  floor(x, z, below) {
    let best = -50;
    for (const g of this.grounds) {
      const here = g.ceiling ? null : this.land(g, x, z);
      if (here && here.y <= below && here.y > best) best = here.y;
    }
    for (const b of this.boxes) {
      if (Math.abs(x - b.x) > b.far || Math.abs(z - b.z) > b.far) continue;
      if (b.leaning) {
        if (b.s.part === 'rail') continue;
        const y = this.surface(b, x, z);
        if (y !== null && y <= below && y > best) best = y;
        continue;
      }
      if (b.top > below || b.top <= best) continue;
      const [lx, lz] = this.local(b, x, z), r = this.r * 0.6;
      if (b.round ? Math.hypot(lx / (b.w + r), lz / (b.d + r)) < 1 : Math.abs(lx) < b.w + r && Math.abs(lz) < b.d + r) best = b.top;
    }
    return best;
  }
  ceiling(x, z) {
    let best = 1e9;
    for (const g of this.grounds) {
      const here = g.ceiling ? this.land(g, x, z) : null;
      if (here && here.y > this.at.y + this.tall * 0.6 && here.y < best) best = here.y;
    }
    for (const b of this.boxes) {
      if (b.leaning || b.y < this.at.y + this.tall * 0.6 || b.y >= best) continue;
      const [lx, lz] = this.local(b, x, z);
      if (Math.abs(lx) < b.w + this.r * 0.5 && Math.abs(lz) < b.d + this.r * 0.5) best = b.y;
    }
    return best;
  }
  push() {
    for (let pass = 0; pass < 3; pass++)
      for (const b of this.boxes) {
        if (b.leaning) continue;
        const foot = this.at.y + (this.grounded ? STEP : 0.05);
        if (b.top <= foot || b.y >= this.at.y + this.tall - 0.3) continue;  // Low ceilings stop a jump, not a step.
        if (Math.abs(this.at.x - b.x) > b.far + 1 || Math.abs(this.at.z - b.z) > b.far + 1) continue;
        let [lx, lz] = this.local(b, this.at.x, this.at.z), ox = lx, oz = lz;
        if (b.round) {
          const l = Math.hypot(lx, lz), want = b.w + this.r;
          if (l >= want || l < 1e-5) continue;
          lx *= want / l; lz *= want / l;
        } else {
          const cx = Math.max(-b.w, Math.min(b.w, lx)), cz = Math.max(-b.d, Math.min(b.d, lz)), dx = lx - cx, dz = lz - cz, l = Math.hypot(dx, dz);
          if (l >= this.r) continue;
          if (l > 1e-5) { lx = cx + (dx / l) * this.r; lz = cz + (dz / l) * this.r; }
          else if (b.w - Math.abs(lx) < b.d - Math.abs(lz)) lx = Math.sign(lx || 1) * (b.w + this.r);
          else lz = Math.sign(lz || 1) * (b.d + this.r);
        }
        const c = Math.cos(b.yaw), s = Math.sin(b.yaw), mx = lx - ox, mz = lz - oz;
        this.at.x += mx * c + mz * s;
        this.at.z += -mx * s + mz * c;
      }
  }
  step(dt, wishX, wishZ, jump, dive = false) {
    const n = Math.max(1, Math.ceil(dt / 0.012)), h = dt / n;
    for (let i = 0; i < n; i++) {
      const deep = this.depth(this.at.x, this.at.y, this.at.z), swims = deep > this.sunk - 0.02;
      if (swims) {
        const l = Math.hypot(wishX, wishZ);
        if (l > SWIM) { wishX *= SWIM / l; wishZ *= SWIM / l; }
        this.grounded = false;
        if (jump && deep < this.sunk + 0.25) { this.speed.y = OUT; jump = false; }
      }
      const k = 1 - Math.exp(-(this.grounded ? 14 : 3) * h);
      this.speed.x += (wishX - this.speed.x) * k;
      this.speed.z += (wishZ - this.speed.z) * k;
      if (jump && this.grounded) { this.speed.y = JUMP; this.grounded = false; jump = false; }
      const before = this.at.clone();
      this.at.x += this.speed.x * h;
      this.at.z += this.speed.z * h;
      this.push();
      const steep = this.grounds.length && this.blocked();
      if (steep) {
        const flat = new THREE.Vector3(steep.x, 0, steep.z).normalize(), into = this.speed.x * flat.x + this.speed.z * flat.z;
        if (into < 0) { this.speed.x -= into * flat.x; this.speed.z -= into * flat.z; }
        this.at.copy(before);
      }
      const ground = this.floor(this.at.x, this.at.z, this.at.y + (this.grounded ? STEP : 0.12));
      if (ground < -40) { this.at.copy(before); continue; }
      if (swims && this.speed.y < RISE + 0.1) {
        const want = dive ? -DIVE : Math.min(RISE, (deep - this.sunk) * 4);
        this.speed.y += (want - this.speed.y) * (1 - Math.exp(-6 * h));
      } else if (!this.grounded) this.speed.y -= GRAVITY * h;
      let y = this.at.y + this.speed.y * h;
      if (this.speed.y > 0 && y + this.tall > this.ceiling(this.at.x, this.at.z)) { this.speed.y = 0; y = this.at.y; }
      if (this.grounded ? this.at.y - ground <= STEP : y <= ground) { this.at.y = ground; this.speed.y = 0; this.grounded = true; }
      else { this.at.y = this.grounded ? this.at.y : y; this.grounded = false; }
    }
  }
}
