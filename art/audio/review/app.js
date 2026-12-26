// The listening page: tabs, the map pictures with their whistling props, the weapon sheets, and saved approvals.

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const [k, v] of Object.entries(props)) if (k.includes('-')) n.setAttribute(k, v);
  n.append(...kids.filter((k) => k != null));
  return n;
};
const { whistles, maps, guns, hits, melee, cases, moments, music } = await (await fetch('catalog.json')).json();

// ------------------------------------------------------------ playing

const files = new Map();
const live = new Set();
let audio = null;

// One file holds many sounds. It is loaded and unpacked when a button is approached, so a press answers at once.
function unpacked(src) {
  if (!files.has(src)) {
    files.set(src, fetch(src)
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
      .then((bytes) => new OfflineAudioContext(2, 1, 48000).decodeAudioData(bytes))
      .catch((e) => { files.delete(src); throw e; }));
  }
  return files.get(src);
}
const near = (take) => unpacked(take.src).catch(() => {});

function hush() {
  for (const v of [...live]) v.stop();
}

let turn = 0;
/** Plays one sound. `show` hears how far it is, from 0 to 1, then null at the end. */
async function play(take, { pan = 0, rate = 1, delay = 0, over = false, show = () => {} } = {}) {
  audio ??= new AudioContext({ latencyHint: 'interactive' });
  audio.resume();
  if (!over) { hush(); turn++; }
  const mine = turn;
  let sound;
  try {
    sound = await unpacked(take.src);
  } catch {
    return say('That sound did not load. Press it again.');
  }
  if (mine !== turn) return;
  const node = new AudioBufferSourceNode(audio, { buffer: sound, playbackRate: rate });
  node.connect(new StereoPannerNode(audio, { pan })).connect(audio.destination);
  const from = audio.currentTime + delay, length = take.s / rate;
  const v = {
    stop() {
      if (!live.delete(v)) return;
      node.onended = null;
      try { node.stop(); } catch { /* It had already ended. */ }
      show(null);
    },
    tick() {
      const t = (audio.currentTime - from) / length;
      if (t >= 0) show(Math.min(1, t));
    },
  };
  node.onended = () => v.stop();
  node.start(from, take.at, take.s);
  live.add(v);
  if (live.size === 1) requestAnimationFrame(tick);
}
function tick() {
  for (const v of live) v.tick();
  if (live.size) requestAnimationFrame(tick);
}

const ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="go-mark" d="M8 5.2v13.6a1 1 0 0 0 1.5.9l11-6.8a1 1 0 0 0 0-1.8l-11-6.8a1 1 0 0 0-1.5.9z"/><path class="stop-mark" d="M7 7h10v10H7z"/></svg>';

const wave = (levels) => {
  const bar = 100 / levels.length;
  const d = levels.map((v, i) => { const h = Math.max(3, v * 0.96); return `M${(i * bar + bar * 0.18).toFixed(2)} ${(50 - h / 2).toFixed(1)}h${(bar * 0.64).toFixed(2)}v${h.toFixed(1)}h-${(bar * 0.64).toFixed(2)}z`; }).join('');
  return `<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${d}"/></svg>`;
};

/** A wide button with the outline of the sound. Pressing again plays the next take. */
function player(label, takes, { pan = 0, name = label, onshow = () => {} } = {}) {
  let next = 0, on = false;
  const b = el('button', { className: 'player', type: 'button' });
  const mark = el('i', { className: 'mark', innerHTML: ICON });
  const back = el('span', { className: 'wave' }), front = el('span', { className: 'wave done' });
  const text = label ? el('b', { textContent: label }) : null;
  b.append(mark, el('span', { className: 'body' }, text, el('span', { className: 'waves' }, back, front)));
  const draw = (t) => { back.innerHTML = front.innerHTML = wave(t.w); };
  draw(takes[0]);
  const show = (at) => {
    on = at !== null;
    b.classList.toggle('on', on);
    b.setAttribute('aria-label', on ? `Stop ${name}` : `Play ${name}`);
    front.style.clipPath = `inset(0 ${100 - 100 * (at ?? 0)}% 0 0)`;
    onshow(at);
  };
  show(null);
  b.onpointerenter = () => near(takes[0]);
  b.onclick = () => {
    if (on) { turn++; return hush(); }
    const take = takes[next++ % takes.length];
    draw(take);
    b.classList.add('loading');
    play(take, { pan, show }).finally(() => b.classList.remove('loading'));
  };
  return b;
}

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
    go.setAttribute('aria-label', `${go.textContent}: ${what}`);
    ask.setAttribute('aria-label', `Ask for changes: ${what}`);
    go.setAttribute('aria-pressed', r.status === 'approved');
    ask.setAttribute('aria-pressed', r.status === 'changes');
    ask.setAttribute('aria-expanded', drafts.has(id));
    said.hidden = r.status !== 'changes' || drafts.has(id);
    said.textContent = r.note ? `Change: ${r.note}` : 'Change asked';
    if (drafts.has(id) && !note) {
      const text = el('textarea', { value: drafts.get(id), 'aria-label': `What should change about ${what}?`, placeholder: 'Too sharp, too long, not funny enough…' });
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

const count = (list, status) => list.filter((id) => review(id).status === status).length;

function approveAll(list, what) {
  const b = el('button', { className: 'btn go', type: 'button' });
  const paint = () => {
    const done = count(list, 'approved') === list.length;
    b.textContent = done ? `All ${list.length} approved` : `Approve all ${list.length}`;
    b.setAttribute('aria-label', `${b.textContent} ${what}`);
    b.setAttribute('aria-pressed', done);
    b.disabled = done;
  };
  b.onclick = () => {
    for (const id of list) if (review(id).status !== 'approved') { drafts.delete(id); save(id, 'approved'); }
    say(`All ${what} approved`);
  };
  painters.add(paint);
  paint();
  return b;
}

/** One sound with its name, a sentence and its own approval. */
function sound(w) {
  const row = el('article', { className: 'sound' });
  row.append(player('', w.takes, { name: w.name, onshow: (at) => row.classList.toggle('on', at !== null) }),
    el('div', { className: 'words' }, el('h3', { textContent: w.name }), el('p', { textContent: w.say }), w.loop ? el('p', { className: 'small', textContent: 'Plays around and around in the game.' }) : null),
    reviewBox(w.id, w.name));
  return row;
}

const head = (title, text, ...actions) => el('div', { className: 'wrap head' }, el('div', {}, el('h2', { textContent: title }), text ? el('p', { textContent: text }) : null), actions.length ? el('div', { className: 'pair' }, ...actions) : null);

/** Buttons that choose which part of a tab is open, each with its count of approvals. */
function picker(label, choices, chosen, pick) {
  return el('div', { className: 'wrap' }, el('div', { className: 'pick', role: 'group', 'aria-label': label }, ...choices.map((c) => {
    const n = c.ids ? el('span') : null;
    const b = el('button', { type: 'button', 'aria-pressed': c.id === chosen }, c.name, n);
    if (n) {
      const paint = () => { n.textContent = `${count(c.ids, 'approved')} of ${c.ids.length} approved`; };
      painters.add(paint);
      paint();
    }
    b.onclick = () => { hush(); turn++; pick(c.id); };
    return b;
  })));
}

const open = { map: maps[0].id, moments: moments[0].id };

// ------------------------------------------------------------ whistles

// A prop on the left of the picture is heard on the left.
const side = (x) => Math.max(-0.85, Math.min(0.85, (x - 50) / 52));
// The match does the same: any whistle but the last one, 3 to 6 percent higher or lower.
let lastWhistle = null;
function anyWhistle() {
  const w = whistles.filter((x) => x !== lastWhistle)[Math.floor(Math.random() * (whistles.length - (lastWhistle ? 1 : 0)))];
  lastWhistle = w;
  return { take: w.takes[0], rate: 1 + (Math.random() < 0.5 ? -1 : 1) * (0.03 + Math.random() * 0.03) };
}

function whistleStage(m) {
  near(whistles[0].takes[0]);
  const picture = el('div', { className: 'picture' }, el('img', { src: m.picture, alt: m.alt, width: 1800, height: 860 }));
  const pins = m.pins.map(([x, y, where]) => {
    const tag = el('span', { className: `tag${x > 88 ? ' left' : x < 12 ? ' right' : ''}` }, el('b', { textContent: where }));
    const pin = el('button', { className: 'pin', type: 'button', 'aria-label': `${where} whistles` }, el('i', { innerHTML: ICON }), tag);
    pin.style.left = `${x}%`;
    pin.style.top = `${y}%`;
    const whistle = (delay, over) => {
      const { take, rate } = anyWhistle();
      play(take, { pan: side(x), rate, delay, over, show: (at) => pin.classList.toggle('on', at !== null) });
    };
    pin.onclick = () => (pin.classList.contains('on') ? hush() : whistle(0, false));
    picture.append(pin);
    return whistle;
  });
  // What a Hunter hears: hidden Props go off close together, each tuned a little differently.
  const all = el('button', { className: 'btn chorus', type: 'button', textContent: 'Hear five at once, like in a match' });
  all.onclick = () => {
    hush();
    turn++;
    [...pins].sort(() => Math.random() - 0.5).slice(0, 5).forEach((whistle, i) => whistle(0.05 + i * 0.42 + Math.random() * 0.2, true));
  };
  return [el('div', { className: 'stage', tabIndex: 0, 'aria-label': `${m.name}, scrolls sideways on small screens` }, picture), el('div', { className: 'wrap under' }, all)];
}

function showWhistles() {
  return [
    head('One small set, the same on every map', 'All six are a person whistling, made from real recordings.', approveAll(whistles.map((w) => w.id), 'whistles')),
    el('div', { className: 'wrap sounds' }, ...whistles.map(sound)),
    head('In a match', 'Press a prop. It gives you any of the six, tuned a little higher or lower each time, from where it stands.'),
    picker('Map', maps, open.map, (id) => { open.map = id; route(true); }),
    ...whistleStage(maps.find((m) => m.id === open.map)),
  ];
}

// ------------------------------------------------------------ weapons

function weapon(g) {
  const chips = g.parts?.length ? el('div', { className: 'chips', role: 'group', 'aria-label': `${g.name}, part by part` }, ...g.parts.map((p) => {
    let next = 0, on = false;
    const b = el('button', { type: 'button', textContent: p.name });
    b.onpointerenter = () => near(p.takes[0]);
    b.onclick = () => {
      if (on) { turn++; return hush(); }
      play(p.takes[next++ % p.takes.length], { show: (at) => { on = at !== null; b.classList.toggle('on', on); } });
    };
    return b;
  })) : null;
  // The same thing in the game, after a change and before it.
  const pairs = g.pairs?.length ? el('div', { className: 'pairs' }, ...g.pairs.map((p) => el('div', { className: 'pair-row', role: 'group', 'aria-label': p.name },
    el('h3', { textContent: p.name }),
    player('New', p.new, { name: `${g.name}, ${p.name.toLowerCase()}, new` }),
    player('Old', p.old, { name: `${g.name}, ${p.name.toLowerCase()}, old` })))) : null;
  return el('article', { className: `gun${g.picture ? '' : ' plain'}`, id: g.id },
    g.picture ? el('figure', {}, el('img', { src: g.picture, alt: g.name, loading: 'lazy' })) : null,
    el('div', { className: 'gun-body' },
      el('h2', { textContent: g.name }), el('p', { textContent: g.say }),
      pairs,
      g.plays.length ? el('div', { className: 'plays' }, ...g.plays.map((p) => player(p.name, p.takes, { name: `${g.name}, ${p.name.toLowerCase()}` }))) : null,
      chips && el('h3', { textContent: g.picture ? 'Part by part' : 'Small ones' }), chips,
      g.origin && el('p', { className: 'small', textContent: g.origin }),
      reviewBox(g.id, g.name)));
}

const allWeapons = [...guns, hits, cases, ...melee];
function showWeapons() {
  return [head('Made again from real guns', 'New and old side by side, just as the game plays them. Quiet ones are turned up here, both by the same amount.', approveAll(allWeapons.map((g) => g.id), 'weapon sounds')),
    el('div', { className: 'wrap cards' }, ...allWeapons.map(weapon))];
}

// ------------------------------------------------------------ moments and music

const idsOf = (part) => (part.cards ?? part.rows).map((x) => x.id);

function showMoments() {
  const part = moments.find((p) => p.id === open.moments) ?? moments[0];
  return [picker('Kind of moment', moments.map((p) => ({ ...p, ids: idsOf(p) })), part.id, (id) => { open.moments = id; route(true); }),
    head(part.name, part.say, approveAll(idsOf(part), `sounds in ${part.name}`)),
    part.cards ? el('div', { className: 'wrap cards' }, ...part.cards.map(weapon)) : el('div', { className: 'wrap sounds' }, ...part.rows.map(sound))];
}

function showMusic() {
  const { rounds, demo, items } = music;
  const stage = (about, ...players) => el('div', { className: 'wrap demo' }, el('div', {}, el('h2', { textContent: about.name }), el('p', { textContent: about.say })), el('div', { className: 'plays' }, ...players));
  return [stage(rounds, ...rounds.plays.map((p) => player(p.name, p.takes))), stage(demo, player('', demo.takes, { name: demo.name })),
    head('Piece by piece', 'A sneaky little western, played by an orchestra that is trying to keep quiet.', approveAll(items.map((m) => m.id), 'pieces of music')),
    el('div', { className: 'wrap sounds' }, ...items.map(sound))];
}

// ------------------------------------------------------------ tabs

const TABS = [
  { id: 'whistles', name: 'Whistles', ids: whistles.map((w) => w.id), show: showWhistles },
  { id: 'weapons', name: 'Weapons', ids: allWeapons.map((g) => g.id), show: showWeapons },
  { id: 'moments', name: 'Moments', ids: moments.flatMap(idsOf), show: showMoments },
  { id: 'music', name: 'Music', ids: music.items.map((m) => m.id), show: showMusic },
];

let current = null;
/** The address may name a tab, or a tab and one of its parts, such as #moments/match. */
function route(again) {
  const [tab, part] = location.hash.slice(1).split('/');
  const want = TABS.find((t) => t.id === tab) ?? current ?? TABS[0];
  if (part && again !== true && open[tab] !== part) { open[tab] = part; again = true; }
  if (want === current && again !== true) return;
  const first = !current;
  current = want;
  hush();
  painters.clear();
  $('tabs').replaceChildren(el('div', { className: 'wrap' }, ...TABS.map((t) => {
    const n = el('span');
    const a = el('a', { className: 'tab', href: `#${t.id}` }, t.name, n);
    if (t === current) a.setAttribute('aria-current', 'page');
    const paint = () => { n.textContent = `${count(t.ids, 'approved')} of ${t.ids.length}`; };
    painters.add(paint);
    paint();
    return a;
  })));
  $('main').replaceChildren(...want.show());
  if (!first && again !== true) scrollTo({ top: Math.min(scrollY, $('tabs').offsetTop) });
}
addEventListener('hashchange', () => route());

// A new version of the page keeps the place and a half-written change request.
const hot = window.claude?.hot;
hot?.snapshot(() => ({ drafts: [...drafts], open }));
const start = (d) => {
  for (const [k, t] of d?.drafts ?? []) drafts.set(k, t);
  Object.assign(open, d?.open);
  route();
};
if (hot?.ready) hot.ready(start); else start(hot?.data);
