// What a shot leaves behind: flash, smoke and flying brass. Each piece is worked out from its age alone,
// so any moment can be drawn again. Lengths in metres, times in seconds, everything in view space.
import * as THREE from 'three';

// Case: length and widest radius of the real cartridge. throw: how the weapon flings it (right, up, forward).
const SHOTS = {
  mp5: { flash: .15, smoke: .4, case: { len: .019, r: .00497, throw: [1.5, 1.0, .1] } },
  'm4a1-s': { flash: 0, smoke: .8, case: { len: .0447, r: .0048, neck: .0032, throw: [1.6, .9, -.4] } },
  'radian-model-1': { flash: .22, smoke: .6, case: { len: .0447, r: .0048, neck: .0032, throw: [1.6, .9, -.4] } },
  'ak-47': { flash: .25, smoke: .5, case: { len: .0387, r: .00567, neck: .0043, throw: [1.7, 1.2, .6] } },
  'remington-870': { flash: .26, smoke: 2, case: { len: .070, r: .0102, shell: true, throw: [1.5, .8, -.1] } },
  'glock-18': { flash: .15, smoke: .9, case: { len: .0192, r: .005, throw: [1.2, 1.8, -.2] } },
  'desert-eagle': { flash: .24, smoke: 1.5, case: { len: .0326, r: .00695, throw: [1.3, 2.0, -.2] } },
};
const LIFE = { flash: .05, smoke: 1.5, case: .9 };

const canvas = (size, draw) => { const c = Object.assign(document.createElement('canvas'), { width: size, height: size }); draw(c.getContext('2d'), size); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; };
const glow = (g, x, y, r, stops) => { const f = g.createRadialGradient(x, y, 0, x, y, r); stops.forEach(([at, c]) => f.addColorStop(at, c)); g.fillStyle = f; g.fillRect(x - r, y - r, 2 * r, 2 * r); };
const random = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

let kit = null;
function tools() {
  if (kit) return kit;
  const star = canvas(256, (g, s) => { // hot core, soft halo, uneven tongues of burning gas
    const R = random(77), m = s / 2; g.globalCompositeOperation = 'lighter'; glow(g, m, m, m, [[0, 'rgba(255,196,110,.65)'], [.35, 'rgba(255,130,40,.26)'], [1, 'rgba(255,90,20,0)']]);
    for (let i = 0; i < 26; i++) { const turn = i / 26 * 6.283 + R() * .3, far = (.35 + .62 * R() * R()) * m, wide = (.035 + .05 * R()) * s; g.save(); g.translate(m, m); g.rotate(turn); const f = g.createLinearGradient(0, 0, far, 0); f.addColorStop(0, 'rgba(255,236,190,.8)'); f.addColorStop(.45, 'rgba(255,170,70,.45)'); f.addColorStop(1, 'rgba(255,100,20,0)'); g.fillStyle = f; g.beginPath(); g.moveTo(0, -wide / 2); g.quadraticCurveTo(far * .5, -wide * .55, far, 0); g.quadraticCurveTo(far * .5, wide * .55, 0, wide / 2); g.fill(); g.restore(); }
    glow(g, m, m, m * .4, [[0, 'rgba(255,255,248,1)'], [.45, 'rgba(255,240,200,.8)'], [1, 'rgba(255,190,90,0)']]);
  });
  const puff = canvas(256, (g, s) => { // many small clouds, denser in the middle, fading before the edge
    const R = random(31); for (let i = 0; i < 90; i++) { const turn = R() * 6.283, d = Math.sqrt(R()) * .27 * s, r = (.05 + .13 * R()) * s; glow(g, s / 2 + Math.cos(turn) * d, s / 2 + Math.sin(turn) * d, r, [[0, `rgba(255,255,255,${.05 + .10 * R()})`], [1, 'rgba(255,255,255,0)']]); }
  });
  const brass = new THREE.MeshStandardMaterial({ color: '#d8a54a', metalness: 1, roughness: .24, side: THREE.DoubleSide }), hull = new THREE.MeshPhysicalMaterial({ color: '#a3201a', roughness: .42, clearcoat: .3, side: THREE.DoubleSide });
  const cases = {};
  for (const [id, { case: c }] of Object.entries(SHOTS)) {
    const p = (r, x) => new THREE.Vector2(r, x), at = c.len, r = c.r, n = c.neck || r * .97;
    // from the primer round the extractor groove, up the wall, over the mouth and down inside
    const head = [p(0, 0), p(r * .42, 0), p(r * .42, .0003), p(r * .92, 0), p(r, .0004), p(r, .0013), p(r * .82, .0017), p(r * .82, .0026), p(r * .98, .0034)];
    const wall = c.neck ? [p(r * .94, at * .70), p(n, at * .83), p(n, at), p(n * .86, at), p(n * .86, at * .5)] : [p(n, at), p(n * .9, at), p(n * .9, at * .3)];
    const g = new THREE.Group();
    if (c.shell) g.add(new THREE.Mesh(new THREE.LatheGeometry([...head, p(r * .98, .016), p(r * .9, .016)], 28), brass), new THREE.Mesh(new THREE.LatheGeometry([p(r * .95, .015), p(r * .94, at), p(r * .82, at), p(r * .82, .02)], 28), hull));
    else g.add(new THREE.Mesh(new THREE.LatheGeometry([...head, ...wall], 24), brass));
    for (const m of g.children) m.position.y = -at / 2; cases[id] = g;
  }
  return kit = { star, puff, cases };
}
const sprite = (map, color, order) => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, color, transparent: true, depthWrite: false, toneMapped: false })); s.renderOrder = order; return s; };

export class Effects {
  constructor() { this.root = new THREE.Group(); this.live = []; this.shots = 0; }
  get busy() { return this.live.length > 0; }
  clear() { this.live = []; this.root.clear(); }
  add(kind, born, more) { this.live.push({ kind, born, ...more }); if (more.node) this.root.add(more.node); }
  // Called when a clip passes a "shot" or "eject" event. hands: the FirstPerson that is on screen.
  event(name, now, hands) {
    const id = hands.weapon.def.id, S = SHOTS[id]; if (!S) return; const T = tools(), R = random(1 + ++this.shots * 7919); R(); R();
    const out = hands.way(0, 0, 1), up = hands.way(0, 1, 0), right = hands.way(-1, 0, 0);
    if (name === 'shot') {
      const at = hands.point('muzzle'); if (S.flash) this.add('flash', now, { node: sprite(T.star, '#fff', 5), size: S.flash * (.8 + .45 * R()), roll: R() * 6.3 });
      const n = Math.round(4 * S.smoke) + 2;
      for (let i = 0; i < n; i++) { const late = i > n - 3; this.add('smoke', now + (late ? .10 + .16 * R() : .012 * i), { node: sprite(T.puff, late ? '#d9d2c8' : '#cfc6ba', 4), at: at.clone(), push: out.clone().multiplyScalar(late ? .05 : .5 + 1.5 * R()).addScaledVector(right, (R() - .5) * .35).addScaledVector(up, (R() - .3) * .3), rise: .10 + .14 * R(), size: (late ? .04 : .06 + .06 * R()) * (S.smoke > 1 ? 1.3 : 1), grow: late ? .13 : .24 + .16 * R(), dark: late ? .28 : .42, roll: R() * 6.3, spin: (R() - .5) * 1.2 }); }
    } else if (name === 'eject') {
      const at = hands.point('eject'), [r, u, f] = S.case.throw, k = .88 + .24 * R(), node = T.cases[id].clone();
      this.add('case', now, { node, at, push: right.clone().multiplyScalar(r * k).addScaledVector(up, u * (.85 + .3 * R())).addScaledVector(out, f + .3 * (R() - .5)), lie: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), out), axis: new THREE.Vector3(.35 * (R() - .5), 1, .5 * (R() - .5)).normalize(), spin: (S.case.shell ? 13 : 24) + 10 * R() });
      this.add('smoke', now, { node: sprite(T.puff, '#d6cec2', 4), at: at.clone(), push: right.clone().multiplyScalar(.35), rise: .2, size: .02, grow: .09, dark: .22, roll: R() * 6.3, spin: 1 });
    }
  }
  // Returns the brightness of the flash, for the light it throws on hands and weapon.
  update(now, hands) {
    let bright = 0; const keep = [];
    for (const e of this.live) {
      const t = now - e.born, k = t / LIFE[e.kind], n = e.node; if (k >= 1) { this.root.remove(n); continue; } keep.push(e); n.visible = t >= 0; if (t < 0) continue;
      if (e.kind === 'flash') { const m = hands.point('muzzle'); if (m) n.position.copy(m).addScaledVector(hands.way(0, 0, 1), e.size * .18); const f = 1 - k * k; n.scale.setScalar(e.size * (.75 + .5 * k)); n.material.rotation = e.roll; n.material.opacity = f; bright = Math.max(bright, f * e.size * 6); }
      else if (e.kind === 'smoke') { const slow = (1 - Math.exp(-3.2 * t)) / 3.2; n.position.copy(e.at).addScaledVector(e.push, slow); n.position.y += e.rise * t; n.scale.setScalar(e.size + e.grow * Math.sqrt(k)); n.material.rotation = e.roll + e.spin * t; n.material.opacity = e.dark * Math.min(1, t * 30) * (1 - k) ** 1.7; }
      else { n.position.copy(e.at).addScaledVector(e.push, t); n.position.y -= 4.9 * t * t; n.quaternion.setFromAxisAngle(e.axis, e.spin * t).multiply(e.lie); }
    }
    this.live = keep; return bright;
  }
}
