import { WEAPONS, FAMILIES, FINISHES, WEAR, GLOVES, GLOVE_CUTS, HUNTERS } from './data.js';
import { Stage } from './stage.js';
import { review, connect } from './review.js';

const $ = id => document.getElementById(id), shot = n => `assets/shots/${n}.webp`;
const make = (tag, cls = '', html = '') => { const e = document.createElement(tag); if (cls) e.className = cls; e.innerHTML = html; return e; };
const button = (html, run, pressed) => { const b = make('button', '', html); b.type = 'button'; if (pressed !== undefined) b.setAttribute('aria-pressed', pressed); b.onclick = () => run(b); return b; };
const press = (buttons, on) => buttons.forEach((b, k) => b.setAttribute('aria-pressed', k === on));
const weapon = id => WEAPONS.find(w => w.id === id), finish = id => FINISHES.find(f => f.id === id) || null, family = f => FAMILIES.find(x => x.id === f.family);
const tier = w => WEAR[w < .07 ? 0 : w < .15 ? 1 : w < .45 ? 2 : 3];
const closer = stage => button('Look closer', b => { stage.closeTo = stage.closeTo ? 0 : 1; b.setAttribute('aria-pressed', !!stage.closeTo); stage.touch(); }, false);
const slider = (name, max, step, value, run) => {
  const el = make('div', 'slide', `<label><span>${name}</span><output></output></label>`), i = make('input'); Object.assign(i, { type: 'range', min: 0, max, step }); i.value = value; i.id = 'r' + Math.random().toString(36).slice(2); el.firstChild.htmlFor = i.id;
  const set = () => { el.querySelector('output').textContent = run(+i.value); }; i.oninput = set; el.append(i); el.input = i; el.set = v => { i.value = v; set(); }; set(); return el;
};
const WEAR_TRACK = 'linear-gradient(90deg,#ffe9b8 0 7%,#eec98a 7% 15%,#c08e5c 15% 45%,#7c5540 45%)';

const MOVES = [['fire', 'Fire'], ['reload', 'Reload'], ['empty', 'Empty reload'], ['inspect', 'Inspect'], ['draw', 'Draw'], ['sprint', 'Sprint'], ['slide', 'Slide']], KEYS = { r: 'reload', e: 'empty', f: 'inspect', q: 'draw', s: 'sprint', c: 'slide' };
const hunter = id => HUNTERS.find(h => h.id === id), glove = id => GLOVES.find(g => g.id === id) || GLOVE_CUTS.find(c => c.id === id), melee = w => w.slot === 'Melee';
const LOADS = ['reload', 'empty'];
// Buttons for the moves. Holding Fire keeps an automatic weapon firing.
function moves(stage, keys) {
  const list = MOVES.map(([id, name]) => {
    const key = keys && Object.keys(KEYS).find(k => KEYS[k] === id), b = button(name + (key ? `<kbd>${key.toUpperCase()}</kbd>` : ''), () => { if (id !== 'fire') stage.play(id); });
    if (id === 'fire') { b.onpointerdown = e => { b.setPointerCapture(e.pointerId); stage.trigger(true); }; b.onpointerup = b.onpointercancel = b.onlostpointercapture = () => stage.trigger(false); b.onclick = e => { if (!e.detail) stage.play('fire'); }; }
    b.move = id; return b;
  });
  list.fit = w => list.forEach(b => { if (LOADS.includes(b.move)) b.hidden = melee(w); if (b.move === 'fire') b.firstChild.textContent = melee(w) ? 'Swing' : 'Fire'; }); list.fit(stage.state.weapon); return list;
}
// See how a hand holds the weapon, from close by. Pressing again goes back to the player's own view.
const HANDS = [['Right hand', { at: ['trigger', 'grip'], yaw: -72, pitch: 6 }], ['Left hand', { at: ['support'], yaw: 62, pitch: -8 }]];
function grips(stage) {
  const list = HANDS.map(([name, around], k) => button(name, () => { const on = stage.around !== around; stage.walk(on ? around : null); press(list, on ? k : -1); }, false));
  list.fit = w => { list[1].hidden = !stage.held || melee(w); list[0].hidden = !stage.held; if (list[1].hidden && stage.around === HANDS[1][1]) stage.walk(null); press(list, HANDS.findIndex(h => h[1] === stage.around)); }; return list;
}
// "In your hands" or "By itself"
function views(stage, close, hands) {
  const box = make('div', 'views'), names = [['In your hands', true], ['By itself', false]], show = held => { press(list, held ? 0 : 1); close.hidden = held; hands?.fit(stage.state.weapon); };
  const list = names.map(([name, held]) => button(name, () => { stage.hold(held); show(held); }, stage.held === held)); stage.onhold = show; close.hidden = stage.held; box.append(...list); return box;
}

// ---- bench
const bench = new Stage($('bench-stage'), { weapon: weapon('ak-47'), finish: finish('kraken'), hunter: HUNTERS[0], gloves: HUNTERS[0].own }, { still: shot('hands-ak-47'), sweep: false, held: true, sharp: true }); $('bench-stage').classList.add('held');
const plate = make('p', 'plate'); plate.setAttribute('aria-live', 'polite');
const weaponRow = new Map(), finishRow = new Map(), gloveRow = new Map(), hunterRow = new Map(); let patternButton, benchMoves, hands;
function show(change) {
  // whoever holds the weapon wears their own gloves until you pick a pair
  const { hunter: was, gloves: worn } = bench.state, now = change.hunter || was; if (change.gloves === 'own' || !change.gloves && worn === was.own) change = { ...change, gloves: now.own };
  bench.set(change); const { weapon: w, finish: f, gloves: g, hunter: h, wear, seed } = bench.state, own = g === h.own;
  plate.innerHTML = `<b>${w.name}${f ? ', ' + f.name : ''}</b><span>${f ? family(f).name : 'Plain, as issued'}. ${tier(wear).name}, ${wear.toFixed(2)}${f?.seeded ? `. Pattern ${Math.round(seed * 100)}` : ''}</span><span>${h.name}, ${own ? g.name : g.cut ? g.name + ' gloves' : `${g.name}, ${g.plain}`}</span>`;
  for (const [row, id] of [[weaponRow, w.id], [finishRow, f?.id || 'stock'], [gloveRow, own ? 'own' : g.id], [hunterRow, h.id]]) row.forEach((b, k) => b.setAttribute('aria-pressed', k === id));
  const mine = gloveRow.get('own'); if (mine) { mine.style.backgroundImage = `url(assets/shots/sw-${h.own.id}.webp)`; mine.title = `${h.own.name}, ${h.name}'s own`; mine.setAttribute('aria-label', mine.title); }
  if (patternButton) patternButton.hidden = !f?.seeded && g.family !== 'patina'; benchMoves?.fit(w); hands?.fit(w);
}
{
  const close = closer(bench); hands = grips(bench); const slow = button('Slow motion', b => { bench.rate = bench.rate < 1 ? 1 : .3; b.setAttribute('aria-pressed', bench.rate < 1); }, false); benchMoves = moves(bench, true);
  const over = make('div', 'over'); over.append(...benchMoves, slow, ...hands, close); $('bench-stage').append(plate, views(bench, close, hands), over);
  addEventListener('keydown', e => { const id = KEYS[e.key.toLowerCase()]; if (id && !e.metaKey && !e.ctrlKey && !e.altKey && !e.repeat && !/TEXTAREA|SELECT/.test(e.target.tagName) && bench.visible && !(LOADS.includes(id) && melee(bench.state.weapon))) bench.play(id); });

  const swatches = (list, row, pick) => { const el = make('div', 'swatches'); list.forEach(([id, name]) => { const b = button('', () => pick(id), false); b.style.backgroundImage = `url(assets/shots/sw-${id}.webp)`; b.title = name; b.setAttribute('aria-label', name); row.set(id, b); el.append(b); }); return el; };
  const one = make('div', '', '<h2>Weapon</h2>'), row = make('div', 'chips'); WEAPONS.forEach(w => { const b = button(w.name, () => show({ weapon: w }), false); weaponRow.set(w.id, b); row.append(b); });
  const pairs = GLOVE_CUTS.flatMap(c => [[c.id, `${c.name}, ${c.plain}`], ...GLOVES.filter(g => g.cut === c.id).map(g => [g.id, `${g.name}, ${c.name.toLowerCase()}`])]); const who = make('div', 'chips'); HUNTERS.forEach(h => { const b = button(h.name, () => show({ hunter: h }), false); hunterRow.set(h.id, b); who.append(b); });
  one.append(row, make('h2', 'next', 'Whose hands'), who, make('h2', 'next', 'Gloves'), swatches([['own', ''], ...pairs], gloveRow, id => show({ gloves: id === 'own' ? 'own' : glove(id) })));
  const two = make('div', '', '<h2>Finish</h2>'); two.append(swatches([['stock', 'Plain, as issued'], ...FINISHES.map(f => [f.id, f.name])], finishRow, id => show({ finish: finish(id) })));
  patternButton = button('Try another pattern', () => show({ seed: Math.round(Math.random() * 999) / 100 })); const more = make('div', 'chips'); more.style.marginTop = '12px'; more.append(patternButton); two.append(more);
  const three = make('div', '', '<h2>Wear and light</h2>');
  const wear = slider('Wear', 1, .01, .02, v => { show({ wear: v }); return tier(v).name; }); wear.input.style.setProperty('--track', WEAR_TRACK);
  const light = slider('Shade to sun', 1, .01, 1, v => { bench.light = v; $('bench-stage').style.setProperty('--shade', (.66 * (1 - v)).toFixed(3)); bench.touch(); return v < .25 ? 'Alley shade' : v < .75 ? 'Half light' : 'Golden sun'; }); light.input.style.setProperty('--track', 'linear-gradient(90deg,#4a6fa5,#bf9a72,#ffc23c)');
  const sun = slider('Move the sun', 160, 1, 40, v => { bench.sunAz = v - 80; bench.touch(); return v < 60 ? 'From the left' : v < 100 ? 'From the front' : 'From the right'; });
  three.append(wear, light, sun); $('panel').append(one, two, three); show({});
}
const toBench = change => { show(change); bench.hold(true); bench.onhold(true); $('bench').scrollIntoView(); };

// ---- running and sliding
{
  const w = weapon('m4a1-s'), h = hunter('gatecrasher'), el = make('article', 'item'), box = make('div', 'stage plaza held'), info = make('div', 'info', `<div><h3>What you see yourself</h3></div><p>Press Sprint or Slide, and pick any weapon. Slow motion shows each part of it.</p><dl><div><dt>Muzzle up</dt><dd>New: the second way to run with a long gun. It stands upright in the right hand beside the head, with the first finger off the trigger, and the left arm swings.</dd></div><div><dt>Muzzle down</dt><dd>The first way, across the chest in both hands. In a match each sprint picks one of the two, never the same one three times in a row.</dd></div><div><dt>Small weapons</dt><dd>With the pistol, the knife and the mallet both arms swing.</dd></div><div><dt>Slide</dt><dd>The weapon floats up while you fall and sinks as the hip lands. The left hand goes to the ground. Out of the run with the muzzle up, the weapon comes straight down into the slide and straight up again.</dd></div><div><dt>In the game</dt><dd>Aiming, shooting or reloading in a slide brings the left hand back to the weapon within a fifth of a second.</dd></div></dl>`);
  const s = new Stage(box, { weapon: w, finish: finish('shard'), hunter: h, gloves: h.own }, { still: shot('hands-m4a1-s'), held: true }), over = make('div', 'over'), row = make('div', 'chips');
  const slow = button('Slow motion', b => { s.rate = s.rate < 1 ? 1 : .3; b.setAttribute('aria-pressed', s.rate < 1); }, false); s.high = true;
  const up = button('Muzzle up', b => { s.high = !s.high; b.setAttribute('aria-pressed', s.high); s.play('sprint'); }, true); over.append(...moves(s).filter(b => ['sprint', 'slide'].includes(b.move)), up, slow); box.append(over);
  const picks = WEAPONS.map((x, k) => button(x.name, async () => { press(picks, k); up.hidden = melee(x) || x.slot === 'Sidearm'; await s.set({ weapon: x, finish: FINISHES.find(f => f.on === x.id) || null }); s.play('slide'); }, x === w)); row.append(...picks);
  info.append(review('running', 'Running and sliding', 'What should change? Name the weapon if it is just one.')); const left = make('div', 'picks'); left.append(box, row); el.append(left, info); $('running-items').append(el);
}

// ---- weapons
const HELD_BY = { mp5: 'nonna', 'm4a1-s': 'tinker', 'radian-model-1': 'marshal', 'ak-47': 'harbormaster', 'remington-870': 'marshal', 'desert-eagle': 'detective', 'glock-18': 'gatecrasher', karambit: 'lookout', mallet: 'strongman' };
WEAPONS.forEach(w => {
  const a = make('a', '', `<img src="${shot('side-' + w.id)}" alt="">${w.name}`); a.href = '#' + w.id; a.style.setProperty('--mm', w.length); $('rack').append(a);
  const el = make('article', 'item'), box = make('div', 'stage'), info = make('div', 'info', `<div><h3>${w.name}</h3></div><p>${w.slot}. ${w.role}</p><dl><div><dt>How it handles</dt><dd>${w.feel}</dd></div><div><dt>Look for</dt><dd>${w.look}</dd></div><div><dt>In your hands</dt><dd>${w.works} Held here by ${hunter(HELD_BY[w.id]).name}.</dd></div></dl>`);
  el.id = w.id; const h = hunter(HELD_BY[w.id]), s = new Stage(box, { weapon: w, finish: null, hunter: h, gloves: h.own }, { still: shot('plain-' + w.id) }), close = closer(s), over = make('div', 'over'); over.append(...moves(s), close); box.append(views(s, close), over);
  info.append(review('weapon-' + w.id, w.name)); el.append(box, info); $('weapon-items').append(el);
});

// ---- hunters
{
  const el = make('article', 'item'), left = make('div'), box = make('div', 'stage'), set = make('div', 'set four'); let now = HUNTERS[0];
  const s = new Stage(box, { hunter: now, gloves: now.own, sleeves: true }, { still: shot('arms-' + now.id) });
  const cards = HUNTERS.map((h, i) => button(`<img src="${shot('arms-' + h.id)}" alt="" loading="lazy">${h.name}<span>${h.own.note}</span>`, () => { now = h; s.set({ hunter: h, gloves: h.own }); press(cards, i); }, !i)); set.append(...cards);
  const over = make('div', 'over'); over.append(closer(s), button('Try on the bench', () => toBench({ hunter: now, gloves: 'own' }))); box.append(over); left.append(box, set);
  const info = make('div', 'info', `<div><h3>Arms and own gloves</h3></div><p>These follow the Hunters in the art book, so you see the same person when you look down as other players see from outside. The Strongman has an iron weight tattooed on the right arm, and the Lookout a pocket compass on the left one. Try the arms on the bench with any weapon.</p><dl><div><dt>Own gloves</dt><dd>What a Hunter wears until you equip another pair. Any pair fits any Hunter, whatever the size of their hands.</dd></div><div><dt>Sleeves</dt><dd>They end where they end on the Hunter, and stay when you change gloves. A watch or a tattoo stays too.</dd></div><div><dt>Bare skin</dt><dd>Open knuckles and fingertips take the Hunter's own skin.</dd></div></dl>`);
  const wear = slider('Glove wear', 1, .01, .02, v => { s.set({ wear: v }); return `${tier(v).name}, ${v.toFixed(2)}`; }); wear.input.style.setProperty('--track', WEAR_TRACK);
  info.append(wear, review('arms-strongman-lookout', 'Arms of the Strongman and the Lookout', 'What should change? Name the Hunter if it is just one.')); el.append(left, info); $('hunter-items').append(el);
}

// ---- gloves
GLOVE_CUTS.forEach(c => {
  const all = [c, ...GLOVES.filter(g => g.cut === c.id)], el = make('article', 'item'), left = make('div'), box = make('div', 'stage'), set = make('div', 'set');
  const s = new Stage(box, { hunter: HUNTERS[0], gloves: all[1] }, { still: shot('gloves-' + all[1].id) }); let now = all[1];
  const cards = all.map((g, i) => button(`<img src="${shot('gloves-' + g.id)}" alt="" loading="lazy">${g.cut ? g.name : c.plain}<span>${g.cut ? g.note : 'The plain pair.'}</span>`, () => { now = g; s.set({ gloves: g }); press(cards, i); }, i === 1)); set.append(...cards);
  const over = make('div', 'over'); over.append(closer(s), button('Wear them on the bench', () => toBench({ gloves: now, ...(now.set && { finish: finish(now.set), weapon: weapon(finish(now.set).on) }) }))); box.append(over); left.append(box, set);
  const info = make('div', 'info', `<div><h3>${c.name}</h3></div><p>${c.line}</p><dl>${all.slice(1).map(g => `<div><dt>${g.name}</dt><dd>${family(g).name}. Matches ${finish(g.set).name} on the ${weapon(finish(g.set).on).name}.</dd></div>`).join('')}</dl>`);
  const wear = slider('Wear', 1, .01, .02, v => { s.set({ wear: v }); return `${tier(v).name}, ${v.toFixed(2)}`; }); wear.input.style.setProperty('--track', WEAR_TRACK);
  info.append(wear, review('gloves-' + c.id, c.name, 'What should change? Name the skin if it is just one.')); el.append(left, info); $('glove-items').append(el);
});

// ---- finishes
FAMILIES.forEach(fam => {
  const mine = FINISHES.filter(f => f.family === fam.id), el = make('article', 'item'), left = make('div'), box = make('div', 'stage'), set = make('div', 'set');
  const s = new Stage(box, { weapon: weapon(mine[0].on), finish: mine[0] }, { still: shot(mine[0].id) }); let now = mine[0];
  const cards = mine.map((f, i) => button(`<img src="${shot(f.id)}" alt="" loading="lazy">${f.name}<span>${f.note}</span>`, () => { now = f; s.set({ weapon: weapon(f.on), finish: f }); press(cards, i); }, !i)); set.append(...cards);
  const over = make('div', 'over'); over.append(closer(s), button('Try on the bench', () => toBench({ weapon: weapon(now.on), finish: now }))); box.append(over); left.append(box, set);
  const info = make('div', 'info', `<div><h3>${fam.name}</h3></div><p>${fam.line}</p><dl><div><dt>In the light</dt><dd>${fam.light}</dd></div><div><dt>What it covers</dt><dd>${fam.covers}</dd></div></dl>`);
  info.append(review('family-' + fam.id, fam.name, 'What should change? Name the finish if it is just one.')); el.append(left, info); $('family-items').append(el);
});

// ---- wear
{
  const tiers = make('div', 'tiers'); WEAR.forEach(t => tiers.append(make('figure', '', `<img src="${shot('wear-' + t.id)}" alt="Close-up of the AK-47 in Kraken's Toll, ${t.name}" loading="lazy"><figcaption><b>${t.name}</b><i>${t.range}</i>${t.text}</figcaption>`)));
  const el = make('article', 'item'), box = make('div', 'stage'), info = make('div', 'info', '<div><h3>Wear it down yourself</h3></div><p>Each family ages its own way. Painted skins chip to bare metal, candy coat hazes over, engraving keeps its gold, wood gets a hand polish.</p>');
  const s = new Stage(box, { weapon: weapon('desert-eagle'), finish: finish('sapphire'), wear: .5 }, { sweep: false }), pick = make('div', 'chips');
  const tries = [['Candy coat', 'desert-eagle', 'sapphire'], ['Custom paint', 'remington-870', 'dragon'], ['Case-hardened', 'karambit', 'quench'], ['Engraved', 'ak-47', 'nightwatch'], ['Plain', 'ak-47', null]];
  const chips = tries.map(([n, w, f], i) => button(n, () => { s.set({ weapon: weapon(w), finish: finish(f) }); press(chips, i); }, !i)); pick.append(...chips);
  const wear = slider('Wear', 1, .01, .5, v => { s.set({ wear: v }); return `${tier(v).name}, ${v.toFixed(2)}`; }); wear.input.style.setProperty('--track', WEAR_TRACK);
  const over = make('div', 'over'); over.append(closer(s)); box.append(over); info.append(pick, wear, review('wear', 'Four wear tiers')); el.append(box, info); $('wear-items').append(tiers, el);
}
connect();
