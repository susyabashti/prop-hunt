// What happens in each effect's little scene. Only the staging is here: the effects are the game's own.
import { game, forms, weapons, sizeOf, MATERIAL } from './engine.js';
import { THREE, WALL, PUDDLE, LAWN, DECK, loadProp, loadWeapon } from './stage.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp;

export const PROPS = [
  ['wine-barrel', 'Wine barrel'], ['amphora', 'Amphora'], ['rubber-duck', 'Rubber duck'], ['velvet-armchair', 'Velvet armchair'], ['treasure-chest', 'Treasure chest'],
  ['fountain-planter', 'Fountain planter'], ['hay-bale', 'Hay bale'], ['paint-bucket', 'Paint bucket'], ['glass-float', 'Glass float'], ['frying-pan', 'Frying pan'],
];
export const WEAPONS = [['ak-47', 'AK-47'], ['mp5', 'MP5'], ['m4a1-s', 'M4A1-S'], ['remington-870', 'Remington 870'], ['desert-eagle', 'Desert Eagle']];
const ground = { village: MATERIAL.stone };

// One object that looks like a prop, moving the way the match moves them.
class Thing {
  constructor(show, slot, id, at) { Object.assign(this, { show, slot, at: at.clone(), last: at.clone(), speed: V(0, 0, 0), falling: 0, ring: 0, shaken: 0, struck: 0, clock: 0 }); this.become(id); }
  become(id) {
    this.object?.removeFromParent();
    this.id = id;
    this.form = forms.get(id);
    this.size = V(...sizeOf(this.form));
    this.object = this.show.props.get(id);
    this.show.group.add(this.object);
  }
  get middle() { return this.at.clone().add(V(0, this.size.y / 2, 0)); }
  get wide() { return Math.max(this.size.x, this.size.z) / 2; }
  floor() {
    const { x, z } = this.at;
    return this.show.deck && Math.abs(x - DECK.x) < DECK.w / 2 && Math.abs(z - DECK.z) < DECK.d / 2 ? DECK.h : 0;
  }
  material() {
    if (this.floor()) return MATERIAL.wood;
    return this.room() > 0 ? MATERIAL.water : ground.village;
  }
  // How far the puddle reaches from here.
  room() { return (PUDDLE.r * 0.95 - Math.hypot((this.at.x - PUDDLE.x) / 1.25, (this.at.z - PUDDLE.z) / 0.8)) * 0.8; }
  change(id) {
    const old = this.size;
    this.become(id);
    const s = this.size.clone().max(old);
    game.change_form(this.slot, this.at.x, this.at.y, this.at.z, s.x, s.y, s.z);
  }
  // A shot from `from` lands on it.
  hitFrom(from, jitter = V(0, 0, 0)) {
    const aim = this.middle.add(jitter.multiply(this.size)), way = aim.clone().sub(from).normalize();
    this.object.updateMatrixWorld(true);
    const found = new THREE.Raycaster(from, way).intersectObject(this.object, true).find((h) => h.object.visible);
    const at = found?.point ?? aim, n = found?.face?.normal.clone().transformDirection(found.object.matrixWorld) ?? way.clone().negate();
    if (n.dot(way) > 0) n.negate();
    game.tracer(from.x, from.y, from.z, at.x, at.y, at.z);
    game.hit(at.x, at.y, at.z, n.x, n.y, n.z, SOUND[this.id] ?? MATERIAL.wood, this.form);
    this.shaken = 0.28;
    this.struck = 1;
  }
  hide() { this.object.visible = false; this.gone = true; }
  update(dt) {
    if (this.gone) return;
    if (this.airborne) {
      this.speed.y -= 14 * dt;
      this.at.addScaledVector(this.speed, dt);
      if (this.at.y <= this.floor() && this.speed.y < 0) this.at.y = this.floor(), this.airborne = false, this.speed.set(0, 0, 0);
    }
    if (dt > 0) {
      const down = (this.last.y - this.at.y) / dt, along = Math.hypot(this.at.x - this.last.x, this.at.z - this.last.z) / dt;
      const weight = clamp(0.45 + this.size.x * this.size.y * this.size.z * 2, 0.45, 1);
      this.falling = Math.max(this.falling, down);
      this.ring -= dt;
      const m = this.material();
      if (this.falling > 1.8 && down < 0.3 * this.falling) {
        game.land(this.at.x, this.at.y, this.at.z, this.wide, clamp((this.falling - 1) / 7, 0, 1) * weight, m, this.room());
        this.falling = 0;
        this.ring = 0.2;
      } else if (along > 0.8 && this.ring <= 0 && this.at.y < 0.12) {
        this.ring = 0.19;
        if (m === MATERIAL.water) game.splash(this.at.x, 0.006, this.at.z, this.wide * 0.6, 0.1 + 0.35 * clamp(along / 7, 0, 1) * weight, this.room());
      }
      this.stretch = game.bounce(this.slot, -down, dt);
      this.last.copy(this.at);
    }
    const s = this.stretch ?? 1, o = this.object;
    o.position.copy(this.at);
    o.scale.set(1 / Math.sqrt(s), s, 1 / Math.sqrt(s));
    this.clock += dt;
    o.quaternion.identity();
    if (this.shaken > 0) {
      this.shaken -= dt;
      const much = 0.09 * clamp(this.shaken * 4, 0, 1), t = this.clock * 60;
      o.quaternion.set(much * Math.sin(t), 0, much * Math.cos(t * 1.3), 1).normalize();
    }
    o.userData.struck.value = this.struck * this.struck;
    this.struck = Math.max(this.struck - dt / 0.22, 0);
  }
  jump(up, x = 0) { this.airborne = true; this.speed.set(x, up, 0); }
}
const SOUND = { 'frying-pan': 2, 'paint-bucket': 2, amphora: 3, 'fountain-planter': 0, 'hay-bale': 5, 'velvet-armchair': 5, 'glass-float': 4, 'rubber-duck': 6 };

const PROP = { id: 'prop', name: 'Prop', choices: PROPS };
const eyes = V(-1.6, 1.6, 4.6);
const thing = (s, slot, id, x = 0, z = 0, y = 0) => { const t = new Thing(s, slot, id, V(x, y, z)); s.things.push(t); return t; };
const steps = (s, list) => list.forEach(([t, f]) => s.at(t, f));

// `view` is where the camera looks, from what side and height in degrees, and how far away it is.
export const SHOWS = [
  {
    id: 'form-change', name: 'Changing form', pick: { ...PROP, name: 'Turns into', first: 'treasure-chest' }, seconds: 4.4, view: [V(0, 0.55, 0), -14, 13, 4.2],
    about: 'A thick puff hides the moment one shape becomes the next. Sparkles shoot out, and the new shape squashes, stretches past its height and settles.',
    facts: ['0.6 seconds of smoke', 'Squash to 0.85, stretch to 1.12, back to 1'], needs: (p) => [p === 'wine-barrel' ? 'amphora' : 'wine-barrel', p],
    run(s, p) { const a = p === 'wine-barrel' ? 'amphora' : 'wine-barrel', t = thing(s, 0, a); steps(s, [[0.7, () => t.change(p)], [2.6, () => t.change(a)]]); },
  },
  {
    id: 'hit', name: 'Getting hit', pick: { ...PROP, first: 'wine-barrel' }, seconds: 3.6, view: [V(0, 0.5, 0), -20, 12, 3.6],
    about: 'The object rattles, glows warmly at its edges for a blink, and loses chips of its own material. A living Prop and a decoy react in exactly the same way, so a hit never gives the player away.',
    facts: ['Glow gone in 0.2 seconds', 'Chips in the prop’s own colours'],
    run(s, p) { const t = thing(s, 0, p); steps(s, [[0.6, () => t.hitFrom(eyes)], [1.3, () => t.hitFrom(eyes, V(0.12, 0.12, 0))], [1.45, () => t.hitFrom(eyes, V(-0.12, -0.1, 0))], [1.6, () => t.hitFrom(eyes, V(0.05, 0.02, 0))]]); },
  },
  {
    id: 'prop-pop', name: 'A Prop pops', pick: { ...PROP, first: 'wine-barrel' }, seconds: 4.6, view: [V(0.2, 0.45, -0.1), -14, 14, 4.9],
    about: 'The Prop bursts into pieces of what it was: staves and hoops from a barrel, shards from an amphora, stuffing from an armchair. They fly the way the last shot was going, and whatever was inside spills.',
    facts: ['Its own pieces for each of the 57 props', '16 to 40 pieces that bounce and settle'],
    run(s, p) { const t = thing(s, 0, p); steps(s, [[0.5, () => t.hitFrom(eyes)], [0.95, () => { t.hitFrom(eyes); const m = t.middle, d = m.clone().sub(eyes).setY(0).normalize(); t.hide(); game.pop(m.x, m.y, m.z, t.form, d.x, 0, d.z); }]]); },
  },
  {
    id: 'decoy-pop', name: 'A decoy pops', pick: { ...PROP, first: 'fountain-planter' }, seconds: 4.6, view: [V(0, 0.8, 0), -14, 9, 5.2],
    about: 'A party popper in the Hunter’s face: paper confetti, plump comic stars and glitter that hangs in the air. No pieces of the object, so everyone sees at once that it was a trick.',
    facts: ['64 bits of confetti', '7 stars'],
    run(s, p) { const t = thing(s, 0, p); steps(s, [[0.6, () => t.hitFrom(eyes)], [0.95, () => { const m = t.middle; t.hide(); game.pop_decoy(m.x, m.y, m.z, t.form); }]]); },
  },
  {
    id: 'flash', name: 'Flash escape', pick: { ...PROP, first: 'rubber-duck' }, seconds: 4, view: [V(0.3, 0.7, 0), -6, 12, 6.2], bright: true,
    about: 'A white burst lights everything around for a blink. A ring races along the ground, and smoke rolls out low so the Prop can slip away behind it.',
    facts: ['Lights up 12 metres around', 'Smoke clears in 1.7 seconds'],
    run(s, p) {
      const t = thing(s, 0, p);
      s.at(0.7, () => game.bang(t.at.x, 0.4, t.at.z));
      s.during(0.75, 1.55, (k) => { t.at.x = 3.6 * k * k; t.at.z = -0.7 * Math.sin(k * Math.PI); });
    },
  },
  {
    id: 'gunfire', name: 'Gunfire', pick: { id: 'weapon', name: 'Weapon', choices: WEAPONS, first: 'ak-47' }, weapon: true, seconds: 5.2, view: [V(0.06, 1.25, 0), -24, 8, 1.35], eyes: [V(0.45, 1.33, -0.07), -93, 5, 1.2],
    about: 'Burning gas shoots out of the barrel and catches fire just ahead of it, as in photos of real guns. No two shots look the same. It lights the walls and hands around it, and smoke curls from the hot barrel after a burst. Empty cases spin out, bounce and settle.',
    facts: ['The fire is gone after 0.06 seconds. Slow it down to see it well', 'A small orange ball from the MP5, a white hot one from the AK-47, a long torn flame from the shotgun', 'The silencer of the M4A1-S hides the fire, but it smokes more'],
    run(s, p) {
      const gun = s.props.get(p), id = weapons.get(p), u = gun.userData;
      s.group.add(gun);
      gun.rotation.set(0, Math.PI / 2, 0);
      const middle = u.muzzle.clone().add(u.grip).multiplyScalar(0.5), home = V(-middle.z - 0.05, 1.3 - u.muzzle.y, 0);
      const place = (v) => v.clone().applyMatrix4(gun.matrixWorld);
      let kick = 0, since = 9, shots = 0;
      const shoot = () => {
        gun.updateMatrixWorld(true);
        const m = place(u.muzzle), e = place(u.eject), side = place(u.eject.clone().add(V(-1, 0, 0))).sub(e);
        game.fire(1, m.x, m.y, m.z, 1, 0, 0, id);
        if (p !== 'remington-870') game.eject(e.x, e.y, e.z, side.x * 1.9 - 0.4, 1.7, side.z * 1.9, id);
        kick = 1; since = 0; shots++;
      };
      s.each((dt) => {
        kick *= Math.exp(-dt * 16);
        since += dt;
        gun.position.copy(home).add(V(-0.035 * kick, 0.006 * kick, 0));
        gun.rotation.set(0, Math.PI / 2, 0.02 * kick);
        if (u.bolt) u.bolt.position.z = -0.045 * Math.exp(-(((since - 0.025) / 0.022) ** 2));
        if (u.pump) {
          const k = Math.sin(Math.PI * clamp((since - 0.25) / 0.42, 0, 1));
          u.pump.position.z = -0.08 * k;
          if (since >= 0.45 && since - dt < 0.45 && shots) { const e = place(u.eject), side = place(u.eject.clone().add(V(-1, 0, 0))).sub(e); game.eject(e.x, e.y, e.z, side.x * 1.9, 1.5, side.z * 1.9, id); }
        }
        gun.updateMatrixWorld(true);
        const m = place(u.muzzle);
        game.hold(1, m.x, m.y, m.z, 1, 0, 0, dt);
      });
      const rate = game.weapon_rate(id), count = { 'remington-870': 2, 'desert-eagle': 5 }[p] ?? 11, gap = p === 'desert-eagle' ? Math.max(rate, 0.26) : rate;
      for (let i = 0; i < count; i++) s.at(0.5 + i * gap, shoot);
    },
  },
  {
    id: 'bullet-hits', name: 'Bullet hits', pick: { id: 'weapon', name: 'Weapon', choices: WEAPONS, first: 'ak-47' }, seconds: 6, view: [V(0, 1.2, WALL), -20, 4, 3.1], eyes: [V(0.43, 1.2, WALL), -8, 2, 1.5], sides: ['3 metres away', '1.5 metres away'], samples: true,
    about: 'Dust, chips and a mark that fit what was hit. Metal throws sparks, glass and glazed clay crack, wood splinters. Each hole is as wide as the bullet that made it.',
    facts: ['A 9 mm hole from the MP5, 5.7 mm from the M4A1-S, 7.9 mm from the AK-47, 12.7 mm from the Desert Eagle', 'Craters in stone after measured ones: 34 to 74 mm for rifles', 'Marks fade after 25 seconds', 'From the top left: stone, wood, metal, clay, glass, plaster'],
    run(s, p) {
      const kinds = [0, 1, 2, 3, 4, 7], from = V(-1.4, 1.5, 3), id = weapons.get(p);
      for (let n = 0; n < 18; n++) s.at(0.5 + n * 0.2, () => {
        const i = Math.floor(n / 3), k = n % 3, at = V((i % 3 - 1) * 0.86 + [-0.17, 0.15, 0.02][k], (i < 3 ? 1.62 : 0.78) + [0.12, 0.06, -0.17][k], WALL + 0.075);
        game.tracer(from.x, from.y, from.z, at.x, at.y, at.z);
        game.impact(at.x, at.y, at.z, 0, 0, 1, kinds[i], id);
      });
    },
  },
  {
    id: 'landing', name: 'Landing dust', pick: { ...PROP, first: 'wine-barrel' }, seconds: 5.4, view: [V(0.1, 0.5, 0), -10, 11, 5], deck: true,
    about: 'A soft ring of dust in the colour of the ground. Bigger and faster landings raise more of it.',
    facts: ['First a small hop, then a high jump on stone', 'Last a landing on wood'],
    run(s, p) { const t = thing(s, 0, p, -0.75); steps(s, [[0.4, () => t.jump(3.2)], [1.5, () => t.jump(6.4)], [3.3, () => t.jump(5.6, 1.7 / 0.79)]]); },
  },
  {
    id: 'splash', name: 'Splashes', pick: { ...PROP, first: 'paint-bucket' }, seconds: 5.2, view: [V(PUDDLE.x, 0.25, PUDDLE.z), -12, 24, 4.2],
    about: 'Rings spread over the puddle and a crown of drops jumps up. Speed and weight decide how large. Moving through water leaves rings behind.',
    facts: ['First a jump into the puddle', 'Then a dash out of it'],
    run(s, p) { const t = thing(s, 0, p, PUDDLE.x - 1.9, PUDDLE.z); steps(s, [[0.4, () => t.jump(5.2, 1.9 / 0.743)], [1.7, () => t.jump(6.2)]]); s.during(3.4, 4.4, (k) => { t.at.x = PUDDLE.x + 2.1 * k * k * (3 - 2 * k); }); },
  },
  {
    id: 'grass', name: 'Grass', pick: { ...PROP, first: 'amphora' }, seconds: 6, view: [V(LAWN.x, 0.2, LAWN.z), -10, 26, 3.7],
    about: 'Blades sway in a light breeze and part around anything that stands or moves in them. An ordinary object bends them just as a player does, so grass never gives a Prop away.',
    facts: ['No smoke or sound of its own'],
    run(s, p) { const t = thing(s, 0, p, LAWN.x - 2.1, LAWN.z - 0.1); s.during(0.5, 2.6, (k) => { t.at.x = LAWN.x - 2.1 + 2.2 * k * k * (3 - 2 * k); }); s.during(3.4, 5.4, (k) => { t.at.x = LAWN.x + 0.1 + 2.1 * k * k * (3 - 2 * k); t.at.z = LAWN.z - 0.1 + 0.3 * Math.sin(k * 6.28); }); },
  },
];

// Plays one show, step by step.
export class Player {
  constructor(stage) {
    this.stage = stage;
    this.group = new THREE.Group();
    stage.scene.add(this.group);
    this.props = new Map();
    game.set_wall(WALL);
  }
  async load(show, pick) {
    const ids = show.pick ? show.needs?.(pick) ?? [pick] : [];
    await Promise.all(ids.map(async (id) => this.props.set(id, await (show.weapon ? loadWeapon : loadProp)(id))));
    Object.assign(this, { show, pick });
    this.restart();
  }
  restart() {
    const { show, stage } = this;
    game.clear();
    this.group.clear();
    Object.assign(this, { time: 0, events: [], spans: [], every: [], things: [], deck: Boolean(show.deck) });
    stage.deck.visible = this.deck;
    stage.samples.visible = Boolean(show.samples);
    if (this.deck) game.set_ledge(DECK.x - DECK.w / 2, DECK.x + DECK.w / 2, DECK.z - DECK.d / 2, DECK.z + DECK.d / 2, DECK.h);
    else game.set_ledge(0, 0, 0, 0, 0);
    for (const o of this.props.values()) o.visible = true;
    show.run(this, this.pick);
    this.events.sort((a, b) => a[0] - b[0]);
    this.step(0);
  }
  at(t, f) { this.events.push([t, f]); }
  during(from, to, f) { this.spans.push([from, to, f]); }
  each(f) { this.every.push(f); }
  get over() { return this.time >= this.show.seconds; }
  // Never more than a hundredth of a second at a time, so that slow motion and a slow computer look the same.
  step(seconds) {
    const n = Math.max(1, Math.ceil(seconds / 0.01)), dt = seconds / n;
    for (let i = 0; i < n; i++) {
      this.time += dt;
      while (this.events.length && this.events[0][0] <= this.time) this.events.shift()[1]();
      for (const [a, b, f] of this.spans) if (this.time >= a && this.time - dt < b) f(clamp((this.time - a) / (b - a), 0, 1));
      for (const f of this.every) f(dt);
      for (const t of this.things) t.update(dt);
      game.advance(dt);
    }
    this.stage.seconds.value += seconds;
    this.stage.pushes.forEach((p, i) => { const t = this.things[i]; t && !t.gone ? p.set(t.at.x, t.at.y, t.at.z, t.wide) : p.set(0, 0, 0, 0); });
  }
}
