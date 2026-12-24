import { WEAPONS, FAMILIES, FINISHES, WEAR } from './data.js';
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

// ---- bench
const bench = new Stage($('bench-stage'), { weapon: weapon('ak-47'), finish: finish('kraken') }, { still: shot('kraken'), sweep: false });
const plate = make('p', 'plate'); plate.setAttribute('aria-live', 'polite');
const weaponRow = new Map(), finishRow = new Map(); let patternButton;
function show(change) {
  bench.set(change); const { weapon: w, finish: f, wear, seed } = bench.state;
  plate.innerHTML = `<b>${w.name}${f ? ', ' + f.name : ''}</b><span>${f ? family(f).name : 'Plain, as issued'}. ${tier(wear).name}, ${wear.toFixed(2)}${f?.seeded ? `. Pattern ${Math.round(seed * 100)}` : ''}</span>`;
  weaponRow.forEach((b, id) => b.setAttribute('aria-pressed', id === w.id)); finishRow.forEach((b, id) => b.setAttribute('aria-pressed', id === (f?.id || 'stock'))); if (patternButton) patternButton.hidden = !f?.seeded;
}
{
  const inspectButton = button('Inspect<kbd>F</kbd>', () => bench.inspect()), close = closer(bench);
  const view = button('First person', b => { bench.held = !bench.held; close.hidden = bench.held; b.setAttribute('aria-pressed', bench.held); bench.yaw = bench.pitch = 0; bench.touch(); }, false);
  const over = make('div', 'over'); over.append(inspectButton, view, close); $('bench-stage').append(plate, over);
  addEventListener('keydown', e => { if (e.key.toLowerCase() === 'f' && !e.metaKey && !e.ctrlKey && !e.altKey && !e.repeat && !/TEXTAREA|SELECT/.test(e.target.tagName) && bench.visible) bench.inspect(); });

  const one = make('div', '', '<h2>Weapon</h2>'), row = make('div', 'chips'); WEAPONS.forEach(w => { const b = button(w.name, () => show({ weapon: w }), false); weaponRow.set(w.id, b); row.append(b); }); one.append(row);
  const two = make('div', '', '<h2>Finish</h2>'), sw = make('div', 'swatches');
  [{ id: 'stock', name: 'Plain, as issued' }, ...FINISHES].forEach(f => { const b = button('', () => show({ finish: finish(f.id) }), false); b.style.backgroundImage = `url(assets/shots/sw-${f.id}.webp)`; b.title = f.name; b.setAttribute('aria-label', f.name); finishRow.set(f.id, b); sw.append(b); });
  patternButton = button('Try another pattern', () => show({ seed: Math.round(Math.random() * 999) / 100 })); const more = make('div', 'chips'); more.style.marginTop = '12px'; more.append(patternButton); two.append(sw, more);
  const three = make('div', '', '<h2>Wear and light</h2>');
  const wear = slider('Wear', 1, .01, .02, v => { show({ wear: v }); return tier(v).name; }); wear.input.style.setProperty('--track', WEAR_TRACK);
  const light = slider('Shade to sun', 1, .01, 1, v => { bench.light = v; $('bench-stage').style.setProperty('--shade', (.66 * (1 - v)).toFixed(3)); bench.touch(); return v < .25 ? 'Alley shade' : v < .75 ? 'Half light' : 'Golden sun'; }); light.input.style.setProperty('--track', 'linear-gradient(90deg,#4a6fa5,#bf9a72,#ffc23c)');
  const sun = slider('Move the sun', 160, 1, 40, v => { bench.sunAz = v - 80; bench.touch(); return v < 60 ? 'From the left' : v < 100 ? 'From the front' : 'From the right'; });
  three.append(wear, light, sun); $('panel').append(one, two, three); show({});
}
const toBench = (w, f) => { show({ weapon: w, finish: f }); $('bench').scrollIntoView(); };

// ---- weapons
WEAPONS.forEach(w => {
  const a = make('a', '', `<img src="${shot('side-' + w.id)}" alt="">${w.name}`); a.href = '#' + w.id; a.style.setProperty('--mm', w.length); $('rack').append(a);
  const el = make('article', 'item'), box = make('div', 'stage'), info = make('div', 'info', `<div><h3>${w.name}</h3></div><p>${w.slot}. ${w.role}</p><dl><div><dt>How it handles</dt><dd>${w.feel}</dd></div><div><dt>Kept from the real one</dt><dd>${w.keep}</dd></div><div><dt>Changed for our game</dt><dd>${w.change}</dd></div></dl>`);
  if (w.id === 'mallet') { const dt = info.querySelectorAll('dt'); dt[1].textContent = 'Where it comes from'; dt[2].textContent = 'What makes it ours'; }
  el.id = w.id; const s = new Stage(box, { weapon: w, finish: null }, { still: shot('plain-' + w.id) }); const over = make('div', 'over'); over.append(button('Inspect', () => s.inspect()), closer(s)); box.append(over);
  info.append(review('weapon-' + w.id, w.name)); el.append(box, info); $('weapon-items').append(el);
});

// ---- finishes
FAMILIES.forEach(fam => {
  const mine = FINISHES.filter(f => f.family === fam.id), el = make('article', 'item'), left = make('div'), box = make('div', 'stage'), set = make('div', 'set');
  const s = new Stage(box, { weapon: weapon(mine[0].on), finish: mine[0] }, { still: shot(mine[0].id) }); let now = mine[0];
  const cards = mine.map((f, i) => button(`<img src="${shot(f.id)}" alt="" loading="lazy">${f.name}<span>${f.note}</span>`, () => { now = f; s.set({ weapon: weapon(f.on), finish: f }); press(cards, i); }, !i)); set.append(...cards);
  const over = make('div', 'over'); over.append(closer(s), button('Try on the bench', () => toBench(weapon(now.on), now))); box.append(over); left.append(box, set);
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
