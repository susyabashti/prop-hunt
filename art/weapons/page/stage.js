// A live view on the page. Views share one renderer, load when they come near the screen and let go
// of their textures when they leave it. Nothing draws unless something moved.
import { Studio, SUN } from './studio.js';
import { FirstPerson, IDLE, loadClips } from './firstperson.js';
import { Effects } from './effects.js';

const calm = matchMedia('(prefers-reduced-motion: reduce)'), fine = matchMedia('(pointer: fine)');
const stages = new Set(); let studio = null, booting = null, raf = 0, last = 0, lag = 0;
const boot = () => booting ??= (async () => { const s = new Studio(); await s.init(); studio = s; })();
const wake = () => { raf ||= requestAnimationFrame(frame); };
// Which clips make up a move. A clip can be a name, or [name, from, to, ease] in seconds, where ease is how long it takes to
// get there from what is on show. An empty reload starts with the shot that emptied the gun, and the shotgun loads shell by
// shell, the first of an empty one through the port at its side. A slide begins and ends in the middle of a stride. high: with the muzzle up, in the times of game/play/carry.cpp.
function parts(move, clips, high) {
  const shells = n => ['reload-start', ...Array(n).fill('reload')], single = 'reload-start' in clips;
  if (move === 'reload' && single) return [...shells(2), 'reload-end'];
  if (move === 'empty') return [clips['fire-last'] ? 'fire-last' : 'fire', ...(single ? [['reload-empty', 0, 1.1], ['reload-start', 0, clips['reload-start'].length, .12], ...shells(5).slice(1), 'reload-end'] : ['reload-empty'])];
  const stride = clips.sprint.length, up = 'sprint-raised', rise = [up, 0, stride, .32];
  if (move === 'sprint') return high ? [rise, up, up, up] : Array(4).fill('sprint');
  if (move === 'slide' && high) return [rise, up, [up, 0, .15 * stride], ['slide-down', 0, clips['slide-down'].length, .26], ['slide', 0, .33], [up, .25 * stride, stride, .3], up];
  if (move === 'slide') return ['sprint', 'sprint', ['sprint', 0, .15 * stride], 'slide-down', ['slide', 0, .33], 'slide-up', ['sprint', .66 * stride, stride], 'sprint'];
  return [move];
}
const smooth = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); }, limit = (v, by) => Math.max(-by, Math.min(by, v));

function frame(now) {
  raf = 0; const dt = Math.min(.05, (now - last) / 1000); lag = now - last > 1000 ? lag : lag * .9 + (now - last) * .1; last = now;
  let more = false; for (const s of stages) if (s.visible && s.look) more = s.step(dt) || more;
  if (more) wake();
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });
const near = new IntersectionObserver(es => es.forEach(e => e.target.stage.near(e.isIntersecting)), { rootMargin: '250px' });
const seen = new IntersectionObserver(es => es.forEach(e => { e.target.stage.visible = e.isIntersecting; e.target.stage.touch(); }));

export class Stage {
  // state: { weapon, finish, gloves, hunter, wear, seed }. Without a weapon it shows the gloves by themselves,
  // or with the Hunter's sleeves if state.sleeves is set.
  // still: picture shown until the live view is ready. held: start in the player's hands.
  // sharp: worth the largest textures.
  // foot: how many points at the bottom stay free for buttons.
  constructor(el, state, { still, sweep = true, held = false, sharp = false, foot = 64 } = {}) {
    Object.assign(this, { el, foot, state: { wear: .02, seed: 1, ...state }, sweep, held, sharp, yaw: 0, pitch: 0, close: 0, closeTo: 0, light: 1, sunAz: SUN.azimuth, dirty: true, clock: Math.random() * 6, time: 0, rate: 1, clip: null });
    el.stage = this; const c = this.canvas = document.createElement('canvas'); c.tabIndex = 0; c.setAttribute('role', 'img'); this.ctx = c.getContext('2d');
    if (still) { const i = this.still = new Image(); i.className = 'still'; i.alt = ''; i.loading = 'lazy'; i.src = still; el.prepend(i); }
    el.prepend(c); this.label(); this.drag(); stages.add(this);
    new ResizeObserver(() => this.touch()).observe(el); near.observe(el); seen.observe(el);
  }
  label() {
    const { weapon: w, finish: f, gloves: g, hunter, sleeves } = this.state, what = w ? `${w.name}${f ? ' in ' + f.name : ', plain'}` : sleeves ? `${hunter.name}'s arms and gloves` : g.name;
    this.canvas.setAttribute('aria-label', this.held ? `${what}, in the hands of ${hunter.name}. Press Enter to use it.` : `${what}. Drag or use the arrow keys to turn it.`);
  }
  touch() { this.dirty = true; wake(); }
  async near(yes) {
    this.wanted = yes; if (!yes) { this.drop(); return; }
    try { await boot(); await this.refresh(); } catch (e) { this.el.classList.remove('live'); console.warn('Live view unavailable', e.message); }
  }
  drop() { this.look?.free(); this.pair?.free(); this.look = this.pair = null; this.clip = null; this.effects?.clear(); }
  set(change) { Object.assign(this.state, change); this.label(); if (this.wanted) return this.refresh(); }
  // Look at one hand from outside: { at: [sockets], yaw, pitch }, or nothing for the player's own view. Dragging walks round it.
  walk(around) { this.around = around; this.yaw = this.pitch = 0; this.touch(); }
  async hold(yes) { if (this.held === yes) return; this.held = yes; this.around = null; this.yaw = this.pitch = 0; this.clip = this.way = null; for (const k of ['--drop', '--tilt', '--near']) this.el.style.removeProperty(k); this.effects?.clear(); this.label(); this.el.classList.toggle('held', yes); if (this.wanted) await this.refresh(); }
  async refresh() {
    const turn = this.turn = (this.turn || 0) + 1, { weapon, finish, gloves, hunter, sleeves, wear, seed } = this.state; if (!studio) return;
    const wide = this.el.clientWidth * Math.min(devicePixelRatio || 1, 2), size = this.sharp && wide > 1700 && fine.matches ? 4096 : wide > 900 || this.held ? 2048 : 1024;
    const same = this.look && this.look.finish === (weapon ? finish : gloves.cut ? gloves : null) && (weapon ? this.look.weapon.def === weapon : this.look.skin === gloves && this.look.hunter === hunter), pair = !weapon || !this.held || this.pair?.skin === gloves && this.pair.hunter === hunter;
    const [look, hands, clips] = await Promise.all([same ? this.look : weapon ? studio.look(weapon, finish, { size }) : studio.gloves(gloves, hunter, { size: Math.min(size, 2048), arms: !!sleeves }), pair ? this.pair : studio.gloves(gloves, hunter), this.held && weapon ? loadClips(weapon.id) : null]);
    if (turn !== this.turn || !this.wanted) { if (look !== this.look) look.free(); if (hands !== this.pair) hands.free(); return; }
    if (look !== this.look) { this.look?.free(); this.look = look; this.clip = null; this.effects?.clear(); } if (hands !== this.pair) { this.pair?.free(); this.pair = hands; }
    if (clips) { this.clips = clips; this.hands ??= new FirstPerson(); this.effects ??= new Effects(); }
    for (const l of [look, hands]) if (l && (l.wear !== wear || l.seed !== seed)) studio.set(l, { wear, seed });
    this.touch();
  }
  // Start a move: draw, fire, reload, empty (the last shot, then a reload), inspect, sprint or slide. Long guns have two ways
  // to run: this.high picks one, and without it they take turns.
  async play(move) {
    if (!this.state.weapon) return; if (!this.held) { this.onhold?.(true); await this.hold(true); } if (!this.look || !this.clips) return;
    if (move === 'fire' && this.clip?.name === 'fire' && this.time - this.clip.from < this.state.weapon.beat) return;
    const runs = move === 'sprint' || move === 'slide'; if (runs) this.up = 'sprint-raised' in this.clips.clips && (this.high ?? !this.up);
    this.apart = this.clip?.name === 'sprint-raised' || runs && this.up;
    if (this.clip || this.posed) this.hands.hold(); this.begin(parts(move, this.clips.clips, this.up), this.time, move === 'draw' ? 0 : move === 'fire' || move === 'empty' ? .03 : .16); this.mixFrom = this.time; wake();
  }
  // from: when the first of these clips would have been at its start.
  begin([first, ...next], now, ease) {
    const [name, start = 0, end = this.clips.clips[name].length, slow] = [first].flat(); if (slow) { this.hands.hold(); this.mixFrom = now; }
    if (name.startsWith('fire')) this.hands.recoil?.shot();
    this.clip = { name, next, from: now - start, until: now + end - start, seen: -1, ease: slow || ease };
  }
  // Holding the trigger keeps an automatic going, at the rate the match rules give it.
  trigger(on) { this.firing = on && !this.state.weapon.single; if (on) this.play('fire'); }
  drag() {
    const c = this.canvas; let from = null;
    c.onpointerdown = e => { from = [e.clientX, e.clientY, this.yaw, this.pitch, performance.now()]; c.setPointerCapture(e.pointerId); };
    c.onpointermove = e => { if (!from) return; this.yaw = from[2] + (e.clientX - from[0]) * .45; this.pitch = limit(from[3] + (e.clientY - from[1]) * .3, 70); this.touch(); };
    c.onpointerup = e => { if (from && this.held && Math.hypot(e.clientX - from[0], e.clientY - from[1]) < 6) this.play('fire'); from = null; this.turning = false; }; c.onpointercancel = () => { from = null; };
    c.onkeydown = e => {
      if (this.held && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); this.play('fire'); return; }
      const k = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -8], ArrowDown: [0, 8] }[e.key]; if (!k) return; e.preventDefault(); this.yaw += k[0]; this.pitch = limit(this.pitch + k[1], 70); this.touch();
    };
    this.isDown = () => !!from;
  }
  step(dt) {
    const held = this.held && this.clips && this.pair && this.state.weapon, idle = !calm.matches && lag < 60; this.time += dt * this.rate;
    if (held && this.firing && !(this.clip?.name === 'fire' && this.time - this.clip.from < this.state.weapon.beat)) this.play('fire');
    const back = held && !this.around && !this.isDown() && Math.abs(this.yaw) + Math.abs(this.pitch) > .05, moving = this.clip || held && this.hands.recoil?.busy || this.effects?.busy || back || Math.abs(this.close - this.closeTo) > .002 || this.time - this.mixFrom < .3 || held && this.way?.far > .001;
    if (!idle && !moving && !this.dirty) return false; this.dirty = false;
    this.close += (this.closeTo - this.close) * (calm.matches ? 1 : 1 - Math.exp(-dt * 8)); if (back) { const k = Math.exp(-dt * 7); this.yaw *= k; this.pitch *= k; }
    if (idle) this.clock += dt * this.rate; const sway = idle ? Math.sin(this.clock * .6) : 0, drift = idle && this.sweep && !held ? 34 * Math.sin(this.clock * .5) : 0;
    const r = Math.min(devicePixelRatio || 1, 2), w = Math.round(this.el.clientWidth * r), h = Math.round(this.el.clientHeight * r); if (!w || !h) return false;
    const pose = { sun: this.light, sky: .4 + .6 * this.light, sunAz: this.sunAz + drift };
    if (held) { this.hand(pose, idle, dt * this.rate); this.world(dt * this.rate); } else Object.assign(pose, { yaw: (this.state.weapon ? -14 : 0) + this.yaw + sway * 6, pitch: (this.state.weapon ? 8 : 0) + this.pitch, zoom: 1 + this.close * 1.35, at: this.close, foot: (1 - this.close) * this.foot / this.el.clientHeight, sleeves: this.state.sleeves });
    if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
    studio.draw(this.look, w, h, pose); if (held) this.answer(); studio.blit(this.ctx, w, h); if (!this.posed) this.posed = true; this.el.classList.add('live');
    return idle || moving;
  }
  // Which clip, at what time, and how the view leans.
  hand(pose, idle, dt) {
    this.hands.recoil?.update(dt);
    let c = this.clip; const done = () => c && this.time >= c.until;
    while (done() && c.next.length) { this.begin(c.next, c.until, 0); c = this.clip; }
    if (done()) { this.hands.hold(); this.settle = c.name.startsWith('sprint') ? .26 : .14; this.clip = c = null; this.mixFrom = this.time; this.rested = true; }
    const [name, time] = c ? [c.name, this.time - c.from] : IDLE, over = c ? c.ease : this.settle || .14, since = this.time - (this.mixFrom ?? -9), t = this.clock, look = v => this.around ? 0 : 13 * Math.tanh(v / 40);
    const view = { apart: this.apart, mix: over ? smooth(Math.min(1, since / over)) : 1, yaw: -look(this.yaw) + (idle ? .22 * Math.sin(t * .7) : 0), pitch: -look(this.pitch) * .7 + (idle ? .16 * Math.sin(t * 1.4) : 0), y: idle ? .0012 * Math.sin(t * 1.4 + 1) : 0, x: idle ? .0008 * Math.sin(t * .7 + 2) : 0 };
    Object.assign(pose, { hands: this.hands, gloves: this.pair, set: this.clips, clip: name, time, view, effects: this.effects, now: this.time, calm: calm.matches, around: this.around && { at: this.around.at, yaw: this.around.yaw - this.yaw, pitch: limit(this.around.pitch + this.pitch, 80) } });
  }
  // What is behind the weapon moves with the player: up and down with each step, nearer on the way, and down to the ground in a slide.
  world(dt) {
    if (calm.matches || !this.el.classList.contains('plaza')) return;
    const { name, from } = this.clip || {}, t = this.time - from, runs = name?.startsWith('sprint'), slides = name?.startsWith('slide'), way = this.way ??= { run: 0, low: 0, far: 0 };
    if (!runs && !slides && way.far < .001) return;
    way.run += ((runs ? 1 : 0) - way.run) * (1 - Math.exp(-dt * 12)); way.far = Math.max(0, way.far + dt * (runs || slides ? 1 : -1.6 * Math.max(.1, way.far)));
    way.low = name === 'slide-down' ? smooth(t / .32) : name === 'slide' ? 1 : name === 'slide-up' ? 1 - smooth(t / .25) : way.low * Math.exp(-dt * 12);
    const step = runs ? Math.cos(4 * Math.PI * (t / this.clips.clips.sprint.length + .14)) : 0, land = name === 'slide-down' ? Math.exp(-(((t - .33) / .05) ** 2)) : 0;
    const set = (k, v) => this.el.style.setProperty(k, v); set('--drop', `${(1.1 * way.run * step - 9 * way.low - 1.4 * land).toFixed(2)}%`); set('--tilt', `${(3.2 * way.low).toFixed(2)}deg`); set('--near', (1 + .14 * (1 - Math.exp(-way.far * .5))).toFixed(4));
  }
  // Let the moments of a clip set off flash, smoke and brass. Shown from the next picture on.
  answer() {
    const c = this.clip; if (!c) return; const t = this.time - c.from;
    for (const e of this.clips.clips[c.name].events) if (e.time > c.seen && e.time <= t) this.effects.event(e.name, this.time, this.hands); c.seen = t;
  }
}
