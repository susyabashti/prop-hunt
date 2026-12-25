// The review page: map tabs, prop cards, the live 3D viewer, and saved approvals.
// The 3D code loads when the first prop is opened, so the page works without it.

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const [k, v] of Object.entries(props)) if (k.includes('-')) n.setAttribute(k, v);
  n.append(...kids.filter((k) => k != null));
  return n;
};
const metres = (s) => `${s.width.toFixed(1)} × ${s.depth.toFixed(1)} × ${s.height.toFixed(1)} m`;
const small = (s) => (Math.max(s.width, s.depth, s.height) < 0.95
  ? `${[s.width, s.depth, s.height].map((v) => Math.round(v * 100)).join(' × ')} cm` : metres(s));

const { maps, tiers } = await (await fetch('catalog.json')).json();
const all = new Map(maps.flatMap((m) => m.props.map((p) => [p.id, { ...p, map: m, home: maps.find((h) => h.id === p.map)?.short }])));

// ------------------------------------------------------------ approvals

// One saved document per item: { status: 'approved' | 'changes' | 'open', note, at }
const reviews = new Map();
const drafts = new Map();
const painters = new Set();
let db = null, dbState = 'waiting';
const queue = new Map();

const review = (id) => reviews.get(id) ?? { status: 'open', note: '' };
const repaint = () => painters.forEach((f) => f());

function say(text) {
  $('toast').textContent = text;
  $('toast').classList.add('on');
  clearTimeout(say.t);
  say.t = setTimeout(() => $('toast').classList.remove('on'), 3200);
}

function save(id, status, note = '') {
  const value = { status, note: note.slice(0, 2000), at: new Date().toISOString() };
  reviews.set(id, value);
  repaint();
  queue.set(id, value);
  if (dbState === 'off') say('This view cannot save. Open the page while signed in to Claude.');
  flush();
}

let writing = false;
async function flush() {
  if (!db || writing) return;
  writing = true;
  for (const [id, value] of [...queue]) {
    try {
      await db.doc(`reviews/${id}`).set(value);
      if (queue.get(id) === value) queue.delete(id);
    } catch {
      say('That did not save. Check your connection and press it again.');
      queue.delete(id);
    }
  }
  writing = false;
  if (queue.size) flush();
}

(async () => {
  db = await window.claude?.use?.('db').catch(() => null) ?? null;
  dbState = db ? 'on' : 'off';
  if (!db) return;
  db.collection('reviews').onSnapshot((snap) => {
    for (const d of snap.docs) if (!queue.has(d.id)) reviews.set(d.id, d.data());
    repaint();
    openWhatIsLeft();
  }, () => say('Saved approvals could not be loaded. Reload the page to try again.'));
  flush();
})();

function reviewBox(id, what) {
  const box = el('div', { className: 'review' });
  const go = el('button', { className: 'btn go', type: 'button' });
  const ask = el('button', { className: 'btn ask', type: 'button', textContent: 'Ask for changes' });
  let note = null;
  const said = el('p', { className: 'said', hidden: true });
  go.onclick = () => {
    drafts.delete(id);
    const on = review(id).status !== 'approved';
    save(id, on ? 'approved' : 'open');
    if (on) say(`${what} approved`);
  };
  ask.onclick = () => {
    if (drafts.has(id)) drafts.delete(id); else drafts.set(id, review(id).note ?? '');
    repaint();
    note?.querySelector('textarea').focus();
  };
  function paint() {
    const r = review(id);
    go.textContent = r.status === 'approved' ? 'Approved' : 'Approve';
    go.setAttribute('aria-pressed', r.status === 'approved');
    ask.setAttribute('aria-pressed', r.status === 'changes');
    ask.setAttribute('aria-expanded', drafts.has(id));
    said.hidden = r.status !== 'changes' || drafts.has(id);
    said.textContent = r.note ? `Change: ${r.note}` : 'Change asked';
    if (drafts.has(id) && !note) {
      const text = el('textarea', { value: drafts.get(id), 'aria-label': `What should change about ${what}?`, placeholder: 'What should change?' });
      text.oninput = () => drafts.set(id, text.value);
      const send = el('button', { className: 'btn go', type: 'button', textContent: 'Save the change request' });
      send.onclick = () => {
        const t = text.value.trim();
        drafts.delete(id);
        save(id, t ? 'changes' : 'open', t);
        if (t) say('Change request saved');
      };
      note = el('div', { className: 'note' }, text, send);
      box.append(note);
    } else if (!drafts.has(id) && note) {
      note.remove();
      note = null;
    }
  }
  box.append(go, ask, said);
  painters.add(paint);
  paint();
  return box;
}

// ------------------------------------------------------------ the page

const ids = (m) => [...(m.scenes ? [] : [`place-${m.id}`]), ...m.props.map((p) => p.id)];
const count = (list, status) => list.filter((id) => review(id).status === status).length;

function approveAll(list, what) {
  const b = el('button', { className: 'btn go', type: 'button' });
  const paint = () => {
    const done = count(list, 'approved') === list.length;
    b.textContent = done ? `${what} approved` : `Approve ${what.toLowerCase()}`;
    b.setAttribute('aria-pressed', done);
    b.disabled = done;
  };
  b.onclick = () => {
    for (const id of list) if (review(id).status !== 'approved') { drafts.delete(id); save(id, 'approved'); }
    say(`${what} approved`);
  };
  painters.add(paint);
  paint();
  return b;
}

// Small things have no HP. What matters about them is where they lie and whether they fly up.
const facts = (p) => el('p', { className: 'facts' }, p.hp ? el('span', { className: 'hp', textContent: `${p.hp} HP` }) : null,
  el('span', { textContent: small(p.sizeMetres) }), p.hp ? null : el('span', { textContent: p.flutters ? 'Flies up' : 'Rolls or slides' }));

function card(p) {
  const badge = el('b', { className: 'badge' });
  const pic = el('button', { className: 'pic', type: 'button', 'aria-label': `Turn ${p.name} around in 3D` },
    el('img', { src: `img/${p.id}.webp`, alt: p.name, loading: 'lazy', width: 800, height: 640 }), el('i', { textContent: 'Turn in 3D' }), badge);
  pic.onclick = () => openViewer(p.id);
  const paint = () => {
    const s = review(p.id).status;
    badge.className = `badge ${s}`;
    badge.textContent = { approved: 'Approved', changes: 'Change asked' }[s] ?? '';
  };
  painters.add(paint);
  paint();
  return el('article', { className: 'card', id: `p-${p.id}` }, pic, el('div', { className: 'body' },
    el('h3', { textContent: p.name }),
    facts(p),
    el('p', { textContent: p.look }),
    reviewBox(p.id, p.name)));
}

function showMap(m) {
  painters.clear();
  tabs();
  $('hero-img').src = m.hero;
  $('hero-img').alt = m.heroAlt;
  const list = ids(m);
  const title = el('p', { className: 'n' });
  const bar = [el('i'), el('i')];
  const paint = () => {
    const a = count(list, 'approved'), c = count(list, 'changes');
    title.textContent = a === list.length ? 'Everything here is approved' : `${a} of ${list.length} approved${c ? `, ${c} with changes` : ''}`;
    bar[0].style.width = `${100 * a / list.length}%`;
    bar[1].style.width = `${100 * c / list.length}%`;
  };
  painters.add(paint);
  paint();
  const line = m.line && el('section', { className: 'sand' }, el('div', { className: 'wrap' },
    el('h2', { textContent: 'True size, side by side' }),
    el('p', { className: 'lead', textContent: `All ${m.props.length} at the same scale, next to ${m.scenes ? 'the grog mug, which is a prop and 33 cm tall' : 'a stand-in Hunter who is 1.8 m tall'}. Press one to turn it around.` })),
  el('div', { className: 'wrap' }, el('div', { className: 'scroll', tabIndex: 0, 'aria-label': 'Line-up of all props, scrolls sideways' },
    el('div', { className: 'line' }, el('img', { src: m.line.src, alt: 'All props of this map in one row', width: m.line.width, height: m.line.height }),
      ...m.line.items.map((i) => {
        const b = el('button', { type: 'button', 'aria-label': all.get(i.id).name }, el('span', { textContent: all.get(i.id).name }));
        b.style.cssText = `left:${i.left}%;width:${i.width}%`;
        b.onclick = () => openViewer(i.id);
        return b;
      })))));
  $('main').replaceChildren(
    el('section', { className: 'teal' }, el('div', { className: 'wrap' },
      el('div', { className: 'whole' }, title, approveAll(list, m.scenes ? `All ${list.length}` : 'Whole map')),
      el('div', { className: 'bar', 'aria-hidden': 'true' }, ...bar))),
    ...(m.scenes ? smallThings(m, line) : wholeMap(m, line)));
}

// Pictures of the things where they lie, then the things sorted by the map they were made for
function smallThings(m, line) {
  return [
    el('section', {}, el('div', { className: 'wrap' }, el('h2', { textContent: m.name }), el('p', { className: 'lead', textContent: m.mood }),
      el('p', { className: 'lead small', textContent: m.setting }),
      el('div', { className: 'scenes' }, ...m.scenes.map((s) => el('figure', {}, el('img', { src: s.src, alt: s.text, loading: 'lazy', width: 1600, height: 900 }), el('figcaption', { textContent: s.text })))))),
    ...(line ? [line] : []),
    ...maps.filter((h) => !h.scenes).map((h, i) => el('section', { className: i === 1 ? 'sand' : '' }, el('div', { className: 'wrap' },
      el('div', { className: 'tier-head' }, el('h2', { textContent: `Made for the ${h.short.toLowerCase()}` })),
      el('div', { className: 'grid' }, ...m.props.filter((p) => p.map === h.id).map(card))))),
  ];
}

function wholeMap(m, line) {
  return [
    el('section', {}, el('div', { className: 'wrap' },
      el('div', { className: 'place' },
        el('figure', {}, el('img', { src: m.second, alt: m.secondAlt, loading: 'lazy' })),
        el('div', {}, el('h2', { textContent: m.name }), el('p', { className: 'lead', textContent: m.mood }),
          el('p', { className: 'lead small', textContent: m.setting }), reviewBox(`place-${m.id}`, 'The place'),
          el('div', { className: 'tiles' }, ...m.materials.map((t) => el('div', {}, el('img', { src: t.src, alt: '', loading: 'lazy' }), el('b', { textContent: t.name })))))))),
    ...(line ? [line] : []),
    ...tiers.map((t) => {
      const props = m.props.filter((p) => p.tier === t.tier);
      return el('section', { id: t.name.toLowerCase(), className: t.tier === 2 ? 'sand' : '' }, el('div', { className: 'wrap' },
        el('div', { className: 'tier-head' }, el('div', {}, el('h2', { textContent: `${t.name}, ${t.hp[0]} to ${t.hp[1]} HP` }), el('p', { textContent: t.about })),
          approveAll(props.map((p) => p.id), `All ${props.length} ${t.name.toLowerCase()}`)),
        el('div', { className: 'grid' }, ...props.map(card))));
    }),
  ];
}

function tabs() {
  $('maps').replaceChildren(el('div', { className: 'wrap' }, ...maps.map((m) => {
    const n = el('span');
    const a = el('a', { className: `tab${m.props.length ? '' : ' soon'}`, href: `#${m.id}` }, m.short, n);
    if (m === current) a.setAttribute('aria-current', 'page');
    const paint = () => { n.textContent = m.props.length ? `${count(ids(m), 'approved')} of ${ids(m).length}` : 'Coming next'; };
    painters.add(paint);
    paint();
    return a;
  })));
}

// Someone who opens the page without choosing a tab lands on the first one that still needs an answer
let landed = false;
function openWhatIsLeft() {
  const left = maps.find((m) => count(ids(m), 'approved') < ids(m).length);
  if (!landed && left && left !== current && !location.hash && scrollY < 40) {
    current = left;
    showMap(left);
  }
  landed = true;
}

let current = null;
function route() {
  const want = maps.find((m) => `#${m.id}` === location.hash && m.props.length) ?? current ?? maps[0];
  if (want === current) return;
  const first = !current;
  current = want;
  showMap(want);
  if (!first) scrollTo({ top: Math.min(scrollY, $('hero').offsetHeight) });
}
addEventListener('hashchange', route);

// ------------------------------------------------------------ the viewer

const VIEWS = [
  { id: 'finished', name: 'Finished', hint: 'All materials and light together.' },
  { id: 'shape', name: 'Shape', hint: 'Plain clay. The outline alone should tell you what it is.' },
  { id: 'colour', name: 'Colour', hint: 'Paint only, with no light on it.' },
  { id: 'rough', name: 'Shine', hint: 'Dark is glossy, bright is matt.' },
  { id: 'metal', name: 'Metal', hint: 'White parts are metal.' },
  { id: 'bumps', name: 'Fine relief', hint: 'Grain, dents and stitches that catch the light.' },
  { id: 'triangles', name: 'Triangles', hint: 'The mesh the graphics chip draws.' },
  { id: 'hit', name: 'Hit shape', hint: 'Bullets test against the teal shape, not the detailed model.' },
];

const v = { id: null, light: 'hunt', view: 'finished', yaw: 28, pitch: 16, zoom: 1, need: false, stage: null, object: null };

async function openViewer(id) {
  const p = all.get(id);
  v.id = id;
  Object.assign(v, { yaw: p.yaw, pitch: p.pitch, zoom: 1, object: null });
  $('v-name').textContent = p.name;
  $('v-facts').replaceChildren(...facts(p).children, el('span', { textContent: p.hp ? `${tiers[p.tier - 1].name} size class` : `Made for the ${p.home.toLowerCase()}` }));
  $('v-scale').textContent = p.hp ? 'Hunter for scale' : 'Grog mug for scale';
  $('v-play').hidden = $('v-tell').hidden = !p.tell;
  if (!p.hp && v.view === 'hit') v.view = 'finished';
  views();
  $('v-look').textContent = p.look;
  $('v-tell').textContent = p.tell;
  $('v-tech').replaceChildren(...[['Triangles', p.triangles.toLocaleString('en')], ['Textures', `${p.textureSize} px`], ...(p.collision ? [['Hit shape', p.collision]] : []), ['Sounds like', p.sound]]
    .flatMap(([a, b]) => [el('dt', { textContent: a }), el('dd', { textContent: b })]));
  $('v-review').replaceChildren(reviewBox(id, p.name));
  $('v-sheets').replaceChildren();
  if (!$('viewer').open) $('viewer').showModal();
  $('v-load').textContent = 'Loading the model…';
  try {
    v.lib ??= { ...await import('./stage.js'), ...await import('./views.js') };
    if (!v.stage) {
      v.stage = new v.lib.Stage(v.lib.makeRenderer($('v-canvas')));
      v.stage.renderer.setClearColor('#e2c49b', 1);
      frame();
    }
    const object = await v.lib.loadProp(`models/${id}.glb`);
    if (v.id !== id) return;
    v.object = object;
    $('v-sheets').replaceChildren(...v.lib.sheets(object).map((s) => el('div', {}, s.canvas, s.name)));
    place();
    $('v-load').textContent = '';
  } catch (e) {
    console.error(e);
    if (v.id === id) $('v-load').textContent = '3D could not start in this browser. The picture on the card shows the same model.';
  }
}

async function place() {
  if (!v.object) return;
  const object = v.object, scale = $('v-hunter').checked;
  const extra = !scale ? null : all.get(v.id).hp ? v.lib.hunterFigure(object) : await v.lib.beside(object, 'models/grog-mug.glb');
  if (v.object !== object || $('v-hunter').checked !== scale) return;
  v.lib.setView(v.object, v.view);
  v.stage.phase(v.light);
  v.stage.show(v.object, { extra });
  v.need = true;
}

function frame() {
  requestAnimationFrame(frame);
  if (!v.object || !$('viewer').open) return;
  if ($('v-spin').checked && !v.held) { v.yaw += 0.35; v.need = true; }
  const c = $('v-canvas'), w = c.clientWidth, h = c.clientHeight, ratio = Math.min(devicePixelRatio, 2);
  if (!w || !h) return;
  if (v.w !== w || v.h !== h || v.r !== ratio) {
    Object.assign(v, { w, h, r: ratio, need: true });
    v.stage.renderer.setPixelRatio(ratio);
    v.stage.renderer.setSize(w, h, false);
  }
  if (!v.need) return;
  v.need = false;
  v.stage.look(v.yaw, v.pitch, v.zoom, w / h);
  v.stage.draw();
}

function choice(box, options, get, set) {
  const paint = () => [...$(box).children].forEach((b, i) => b.setAttribute('aria-pressed', options[i].id === get()));
  $(box).replaceChildren(...options.map((o) => {
    const b = el('button', { type: 'button', textContent: o.name });
    b.onclick = () => { set(o); paint(); place(); };
    return b;
  }));
  paint();
}
choice('v-light', [{ id: 'hiding', name: 'Hiding' }, { id: 'hunt', name: 'Hunt' }, { id: 'frenzy', name: 'Frenzy' }], () => v.light, (o) => { v.light = o.id; });
function views() {   // Small things have no separate hit shape.
  const list = all.get(v.id)?.hp ? VIEWS : VIEWS.filter((o) => o.id !== 'hit');
  $('v-hint').textContent = VIEWS.find((o) => o.id === v.view).hint;
  choice('v-views', list, () => v.view, (o) => { v.view = o.id; $('v-hint').textContent = o.hint; });
}

$('v-hunter').onchange = place;
$('v-spin').onchange = () => { v.need = true; };
$('v-close').onclick = () => $('viewer').close();
$('viewer').onclose = () => { v.id = null; };
const step = (d) => {
  const list = current.props, i = list.findIndex((p) => p.id === v.id);
  openViewer(list[(i + d + list.length) % list.length].id);
};
$('v-prev').onclick = () => step(-1);
$('v-next').onclick = () => step(1);

{
  const c = $('v-canvas'), touch = new Map();
  let gap = 0;
  const spread = () => { const [a, b] = [...touch.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const zoom = (k) => { v.zoom = Math.min(4, Math.max(0.6, v.zoom * k)); v.need = true; };
  c.onpointerdown = (e) => { c.setPointerCapture(e.pointerId); touch.set(e.pointerId, { x: e.clientX, y: e.clientY }); v.held = true; if (touch.size === 2) gap = spread(); };
  c.onpointermove = (e) => {
    const t = touch.get(e.pointerId);
    if (!t) return;
    if (touch.size === 1) {
      v.yaw -= (e.clientX - t.x) * 0.45;
      v.pitch = Math.min(85, Math.max(-4, v.pitch + (e.clientY - t.y) * 0.35));
      v.need = true;
    }
    t.x = e.clientX; t.y = e.clientY;
    if (touch.size === 2) { const g = spread(); zoom(g / gap); gap = g; }
  };
  c.onpointerup = c.onpointercancel = (e) => { touch.delete(e.pointerId); v.held = touch.size > 0; };
  c.addEventListener('wheel', (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0014)); }, { passive: false });
  c.onkeydown = (e) => {
    const k = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key];
    if (k) { v.yaw += k[0]; v.pitch = Math.min(85, Math.max(-4, v.pitch + k[1])); v.need = true; e.preventDefault(); }
    if (e.key === '+' || e.key === '=') zoom(1.15);
    if (e.key === '-') zoom(1 / 1.15);
  };
}

// A new version of the page keeps a half-written change request
const hot = window.claude?.hot;
hot?.snapshot(() => ({ drafts: [...drafts] }));
const start = (d) => { for (const [k, t] of d?.drafts ?? []) drafts.set(k, t); route(); };
if (hot?.ready) hot.ready(start); else start(hot?.data);
