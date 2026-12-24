// A live view on the page. Views share one renderer, load when they come near the screen and let go
// of their textures when they leave it. Nothing draws unless something moved.
import { Studio, SUN } from './studio.js';
import { inspect } from './moves.js';

const calm = matchMedia('(prefers-reduced-motion: reduce)');
const stages = new Set(); let studio = null, booting = null, raf = 0, last = 0, lag = 0;
const boot = () => booting ??= (async () => { const s = new Studio(); await s.init(); studio = s; })();
const wake = () => { raf ||= requestAnimationFrame(frame); };

function frame(now) {
  raf = 0; const dt = Math.min(.1, (now - last) / 1000); lag = now - last > 1000 ? lag : lag * .9 + (now - last) * .1; last = now;
  let more = false; for (const s of stages) if (s.visible && s.look) more = s.step(now / 1000, dt) || more;
  if (more) wake();
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });
const near = new IntersectionObserver(es => es.forEach(e => e.target.stage.near(e.isIntersecting)), { rootMargin: '250px' });
const seen = new IntersectionObserver(es => es.forEach(e => { e.target.stage.visible = e.isIntersecting; e.target.stage.touch(); }));

export class Stage {
  // state: { weapon, finish, wear, seed }. still: picture shown until the live view is ready.
  constructor(el, state, { still, sweep = true } = {}) {
    Object.assign(this, { el, state: { wear: .02, seed: 1, ...state }, sweep, yaw: 0, pitch: 0, close: 0, closeTo: 0, held: false, light: 1, sunAz: SUN.azimuth, t0: null, dirty: true, clock: Math.random() * 6 });
    el.stage = this; const c = this.canvas = document.createElement('canvas'); c.tabIndex = 0; c.setAttribute('role', 'img'); this.ctx = c.getContext('2d');
    if (still) { const i = this.still = new Image(); i.className = 'still'; i.alt = ''; i.loading = 'lazy'; i.src = still; el.prepend(i); }
    el.prepend(c); this.label(); this.drag(); stages.add(this);
    new ResizeObserver(() => this.touch()).observe(el); near.observe(el); seen.observe(el);
  }
  label() { const { weapon, finish } = this.state; this.canvas.setAttribute('aria-label', `${weapon.name}${finish ? ' in ' + finish.name : ', plain'}. Drag or use the arrow keys to turn it.`); }
  touch() { this.dirty = true; wake(); }
  async near(yes) {
    this.wanted = yes; if (!yes) { this.look?.free(); this.look = null; return; }
    try { await boot(); await this.refresh(); } catch (e) { this.el.classList.remove('live'); console.warn('Live view unavailable', e.message); }
  }
  set(change) { Object.assign(this.state, change); this.label(); if (this.wanted) this.refresh(); }
  async refresh() {
    const turn = this.turn = (this.turn || 0) + 1, { weapon, finish, wear, seed } = this.state; if (!studio) return;
    if (this.look && this.look.weapon.def === weapon && this.look.finish === finish) studio.set(this.look, { wear, seed });
    else { const next = await studio.look(weapon, finish, { wear, seed, size: this.el.clientWidth * Math.min(devicePixelRatio || 1, 2) > 1000 ? 2048 : 1024 }); if (turn !== this.turn || !this.wanted) return next.free(); this.look?.free(); this.look = next; }
    this.touch();
  }
  inspect() { this.t0 = null; this.starting = true; wake(); }
  drag() {
    const c = this.canvas; let from = null;
    c.onpointerdown = e => { from = [e.clientX, e.clientY, this.yaw, this.pitch]; c.setPointerCapture(e.pointerId); };
    c.onpointermove = e => { if (!from) return; this.yaw = from[2] + (e.clientX - from[0]) * .45; this.pitch = Math.max(-70, Math.min(70, from[3] + (e.clientY - from[1]) * .3)); this.touch(); };
    c.onpointerup = c.onpointercancel = () => { from = null; };
    c.onkeydown = e => { const k = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -8], ArrowDown: [0, 8] }[e.key]; if (!k) return; e.preventDefault(); this.yaw += k[0]; this.pitch = Math.max(-70, Math.min(70, this.pitch + k[1])); this.touch(); };
  }
  step(now, dt) {
    const idle = !calm.matches && lag < 60, moving = this.starting || this.t0 !== null || Math.abs(this.close - this.closeTo) > .002;
    if (!idle && !moving && !this.dirty) return false; this.dirty = false;
    if (this.starting) { this.starting = false; this.t0 = now; }
    let add = null; if (this.t0 !== null) { add = inspect(this.state.weapon.id, now - this.t0, this.held); if (!add) this.t0 = null; const k = Math.exp(-dt * 7); this.yaw = ((this.yaw + 180) % 360 + 360) % 360 - 180; this.yaw *= k; this.pitch *= k; }
    this.close += (this.closeTo - this.close) * (calm.matches ? 1 : 1 - Math.exp(-dt * 8));
    if (idle) this.clock += dt; const sway = idle ? Math.sin(this.clock * .6) : 0, drift = idle && this.sweep ? 34 * Math.sin(this.clock * .5) : 0;
    const zoom = (1 + this.close * 1.35) * (add?.zoom || 1), pose = { sun: this.light, sky: .4 + .6 * this.light, sunAz: this.sunAz + drift, move: { ...add?.move } };
    if (this.held) { pose.held = true; pose.sway = [this.yaw * .5 + sway * .7, this.pitch * .5 + (idle ? Math.sin(this.clock * 1.2) * .35 : 0)]; pose.hold = add || {}; if (this.state.weapon.id === 'mp5') pose.move.stock = [0, 0, .132]; }
    else Object.assign(pose, { yaw: -14 + this.yaw + sway * 6 + (add?.yaw || 0), pitch: 8 + this.pitch + (add?.pitch || 0), roll: add?.roll, spin: add?.spin, x: add?.x, y: add?.y, zoom, at: this.close, foot: (1 - this.close) * 64 / this.el.clientHeight });
    const r = Math.min(devicePixelRatio || 1, 2), w = Math.round(this.el.clientWidth * r), h = Math.round(this.el.clientHeight * r); if (!w || !h) return false;
    if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
    studio.draw(this.look, w, h, pose); studio.blit(this.ctx, w, h); this.el.classList.add('live');
    return idle || moving;
  }
}
