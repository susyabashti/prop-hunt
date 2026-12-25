// The review page: the list of effects, the player's buttons, and saved approvals.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const [k, v] of Object.entries(props)) if (k.includes('-')) n.setAttribute(k, v);
  n.append(...kids.filter((k) => k != null));
  return n;
};
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

let lib;
try {
  lib = { ...await import('./stage.js'), ...await import('./shows.js') };
} catch (e) {
  console.error(e);
  $('wait').textContent = 'The 3D stage could not start in this browser. Try a current version of Safari or Chrome.';
  throw e;
}
const { Stage, Player, SHOWS, THREE } = lib;

// ------------------------------------------------------------ approvals

// One saved document per effect: { status: 'approved' | 'changes' | 'open', note, at }
const reviews = new Map(), drafts = new Map(), queue = new Map();
let db = null, writing = false, off = false;
const review = (id) => reviews.get(id) ?? { status: 'open', note: '' };

function say(text) {
  $('toast').textContent = text;
  $('toast').classList.add('on');
  clearTimeout(say.t);
  say.t = setTimeout(() => $('toast').classList.remove('on'), 3200);
}
function save(id, status, note = '') {
  const value = { status, note: note.slice(0, 2000), at: new Date().toISOString() };
  reviews.set(id, value);
  queue.set(id, value);
  paint();
  if (off) say('This view cannot save. Open the page while signed in to Claude.');
  flush();
}
async function flush() {
  if (!db || writing) return;
  writing = true;
  for (const [id, value] of [...queue]) {
    try {
      await db.doc(`reviews/${id}`).set(value);
    } catch {
      say('That did not save. Check your connection and press it again.');
    }
    if (queue.get(id) === value) queue.delete(id);
  }
  writing = false;
  if (queue.size) flush();
}
(async () => {
  db = await window.claude?.use?.('db').catch(() => null) ?? null;
  off = !db;
  if (!db) return;
  db.collection('reviews').onSnapshot((snap) => {
    for (const d of snap.docs) if (!queue.has(d.id)) reviews.set(d.id, d.data());
    paint();
  }, () => say('Saved approvals could not be loaded. Reload the page to try again.'));
  flush();
})();

// ------------------------------------------------------------ the page

const state = { show: SHOWS[0], picks: Object.fromEntries(SHOWS.filter((s) => s.pick).map((s) => [s.id, s.pick.first])), speed: 1, light: 1, playing: true, yaw: 0, pitch: 0, zoom: 1, ready: false };

$('list').append(...SHOWS.map((s) => el('a', { href: `#${s.id}`, id: `go-${s.id}`, textContent: s.name })));

const go = el('button', { className: 'go', type: 'button' }), ask = el('button', { className: 'ask', type: 'button', textContent: 'Ask for changes' });
const said = el('p', { className: 'said' });
const words = el('textarea', { id: 'note', 'aria-label': 'What should change?', placeholder: 'What should change?' }), send = el('button', { className: 'go', type: 'button', textContent: 'Save the change request' });
$('review').append(go, ask, said, words, send);
const all = el('button', { className: 'ask', type: 'button', textContent: 'Approve everything that is left' });
$('all').append(all);
go.onclick = () => {
  const { id, name } = state.show, on = review(id).status !== 'approved';
  drafts.delete(id);
  save(id, on ? 'approved' : 'open');
  if (on) say(`${name} approved`);
};
ask.onclick = () => {
  const { id } = state.show;
  if (drafts.has(id)) drafts.delete(id); else drafts.set(id, review(id).note ?? '');
  words.value = drafts.get(id) ?? '';
  paint();
  if (drafts.has(id)) words.focus();
};
words.oninput = () => drafts.set(state.show.id, words.value);
send.onclick = () => {
  const { id } = state.show, text = words.value.trim();
  drafts.delete(id);
  save(id, text ? 'changes' : 'open', text);
  if (text) say('Change request saved');
};
all.onclick = () => {
  for (const s of SHOWS) if (review(s.id).status === 'open') save(s.id, 'approved');
  say('Approved');
};

function paint() {
  const count = (status) => SHOWS.filter((s) => review(s.id).status === status).length, done = count('approved'), changes = count('changes');
  $('count').textContent = `${done} of ${SHOWS.length} approved${changes ? `, ${changes} with changes` : ''}`;
  for (const s of SHOWS) {
    const a = $(`go-${s.id}`), { status } = review(s.id);
    a.className = status;
    a.title = { approved: 'Approved', changes: 'Change asked' }[status] ?? '';
    if (s === state.show) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  }
  const { id } = state.show, r = review(id), writes = drafts.has(id);
  go.textContent = r.status === 'approved' ? 'Approved' : 'Approve';
  go.setAttribute('aria-pressed', r.status === 'approved');
  ask.setAttribute('aria-pressed', r.status === 'changes');
  ask.setAttribute('aria-expanded', writes);
  said.hidden = r.status !== 'changes' || writes;
  said.textContent = r.note ? `Change: ${r.note}` : 'Change asked';
  words.hidden = send.hidden = !writes;
  all.hidden = done + changes === SHOWS.length;
}

function choices(box, options, get, set) {
  const mark = () => [...box.children].forEach((b, i) => b.setAttribute('aria-pressed', options[i][0] === get()));
  box.replaceChildren(...options.map(([id, name]) => el('button', { type: 'button', textContent: name, onclick: () => { set(id); mark(); } })));
  mark();
}

let turn = 0;
async function open() {
  const s = state.show = SHOWS.find((x) => `#${x.id}` === location.hash) ?? SHOWS[0], mine = ++turn;
  $('name').textContent = s.name;
  $('about').textContent = s.about;
  $('facts').replaceChildren(...s.facts.map((f) => el('li', { textContent: f })));
  $('pick').replaceChildren();
  if (s.pick) {
    const chips = el('div', { className: 'chips', role: 'group', 'aria-label': s.pick.name });
    $('pick').append(el('h3', { textContent: s.pick.name }), chips);
    choices(chips, s.pick.choices, () => state.picks[s.id], (id) => { state.picks[s.id] = id; load(); });
  }
  const from = ([target, yaw, pitch, distance]) => Object.assign(state, { target, yaw, pitch, distance, zoom: 1 });
  if (s.eyes) {
    const chips = el('div', { className: 'chips', role: 'group', 'aria-label': 'Seen from' });
    let eyes = false;
    $('pick').append(el('h3', { textContent: 'Seen from' }), chips);
    choices(chips, [[false, s.sides?.[0] ?? 'The side'], [true, s.sides?.[1] ?? 'Behind the gun']], () => eyes, (on) => { eyes = on; from(on ? s.eyes : s.view); });
  }
  words.value = drafts.get(s.id) ?? '';
  paint();
  from(s.view);
  $(`go-${s.id}`).scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (mine === turn) await load();
}
let loading = 0;
async function load() {
  const mine = ++loading, s = state.show;
  $('wait').textContent = 'Loading the models…';
  try {
    await player.load(s, state.picks[s.id]);
    if (mine !== loading) return;
    $('wait').textContent = '';
    state.ready = true;
    stage.focus(state.target.x, state.target.z);
    play(!calm || !s.bright);
  } catch (e) {
    console.error(e);
    if (mine === loading) $('wait').textContent = 'That model did not load. Pick it again to retry.';
  }
}
function play(on) {
  state.playing = on;
  $('pause').textContent = on ? 'Pause' : 'Play';
  $('pause').setAttribute('aria-pressed', !on);
}
$('again').onclick = () => { if (state.ready) player.restart(), play(true); };
$('pause').onclick = () => play(!state.playing);
$('step').onclick = () => {
  play(false);
  if (!state.ready) return;
  if (player.over) player.restart();
  player.step(1 / 60);
};
choices($('speed'), [[1, '1×'], [0.5, '½'], [0.25, '¼'], [0.1, '⅒']], () => state.speed, (v) => { state.speed = v; });
choices($('light'), [[0, 'Hiding'], [1, 'Hunt'], [2, 'Frenzy']], () => state.light, (v) => { state.light = v; stage.phase(v); stage.focus(state.target.x, state.target.z); });

const canvas = $('view'), stage = new Stage(canvas), player = new Player(stage);
let size = '', last = 0;
function fit() {
  const w = canvas.clientWidth, h = canvas.clientHeight, ratio = Math.min(devicePixelRatio, w * h > 1.6e6 ? 1.5 : 2), now = `${w} ${h} ${ratio}`;
  if (now !== size && w && h) size = now, stage.resize(w, h, ratio);
}
function show() {
  fit();
  stage.look(state.target, state.yaw, state.pitch, state.distance / state.zoom);
  stage.draw();
  $('line').firstChild.style.width = `${Math.min(100, (100 * player.time) / player.show.seconds)}%`;
}
function frame(now) {
  requestAnimationFrame(frame);
  const seconds = Math.min((now - last) / 1000, 0.1);
  last = now;
  if (!state.ready || document.hidden) return;
  if (state.playing) {
    if (player.over) player.restart();
    player.step(seconds * state.speed);
  }
  show();
}

{
  const touch = new Map();
  let gap = 0;
  const spread = () => { const [a, b] = [...touch.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const zoom = (k) => { state.zoom = THREE.MathUtils.clamp(state.zoom * k, 0.5, 4); };
  const rotate = (x, y) => { state.yaw -= x; state.pitch = THREE.MathUtils.clamp(state.pitch + y, 1, 80); };
  canvas.onpointerdown = (e) => { canvas.setPointerCapture(e.pointerId); touch.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (touch.size === 2) gap = spread(); };
  canvas.onpointermove = (e) => {
    const t = touch.get(e.pointerId);
    if (!t) return;
    if (touch.size === 1) rotate((e.clientX - t.x) * 0.4, (e.clientY - t.y) * 0.3);
    t.x = e.clientX; t.y = e.clientY;
    if (touch.size === 2) { const g = spread(); zoom(g / gap); gap = g; }
  };
  canvas.onpointerup = canvas.onpointercancel = (e) => { touch.delete(e.pointerId); };
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0014)); }, { passive: false });
  canvas.onkeydown = (e) => {
    const k = { ArrowLeft: [8, 0], ArrowRight: [-8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key];
    if (k) rotate(...k), e.preventDefault();
    if (e.key === '+' || e.key === '=') zoom(1.15);
    if (e.key === '-') zoom(1 / 1.15);
    if (e.key === ' ') play(!state.playing), e.preventDefault();
  };
}
addEventListener('hashchange', open);

// A new version of the page keeps a half-written change request.
const hot = window.claude?.hot;
hot?.snapshot(() => ({ drafts: [...drafts], picks: state.picks }));
async function start(d) {
  for (const [k, t] of d?.drafts ?? []) drafts.set(k, t);
  Object.assign(state.picks, d?.picks);
  await open();
  if (!window.still) requestAnimationFrame(frame);
}
window.effects = { state, player, stage, show, open };  // For taking pictures of a moment: see ../pictures.mjs.
if (hot?.ready) hot.ready(start); else start(hot?.data);
