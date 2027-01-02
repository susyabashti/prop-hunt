// The page "Items". items.json comes out of the game's own tables, see tools/item_list.cpp.
import { Stage } from './stage.js';
import { WEAPONS, FINISHES, GLOVES, HUNTERS } from './data.js';

const $ = id => document.getElementById(id);
// New skins that still need a yes, by id.
const ASKED = [];
// Names and chances are the game's own, from content/rewards/barrels.json.
const rewards = await (await fetch('barrels.json')).json(), mixed = rewards.barrels.find(b => b.mixed);
const RARITIES = [...Object.entries(rewards.rarities).map(([name, chance]) => [name, name.toLowerCase(), `${chance} of 100 skins`]), ['', 'none', '']];
const BARRELS = Object.fromEntries(rewards.barrels.filter(b => !b.mixed).map(b => [b.id, b.name]));
// Gloves and Hunters are in no mixed barrel, and weapon levels only bring skins.
const source = item => !item.barrel ? item.rarity ? 'Can no longer be won' : 'Everybody has it' : item.type === 'skin' ? `${BARRELS[item.barrel]} and ${mixed.name} barrels, and weapon levels` : `${BARRELS[item.barrel]} barrels`;
const TYPES = ['Weapons', 'SMGs', 'Rifles', 'Shotguns', 'Pistols', 'Melee', 'Gloves', 'Hunters', 'Prop rewards', 'Badges'];
const WEAR = [['Factory New', .02], ['Minimal Wear', .15], ['Field-Tested', .4], ['Battle-Scarred', .9]];
const dashed = name => name.toLowerCase().replace(/['’]/g, '').replace(/ /g, '-');
const esc = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const color = item => (RARITIES.find(r => r[0] === (item.rarity || '')) || RARITIES[5])[1];
const rank = item => RARITIES.slice(0, 5).findIndex(r => r[0] === item.rarity);

const items = (await (await fetch('items.json')).json()).map((item, place) => ({ ...item, place }));
const weapons = items.filter(i => i.type === 'weapon'), armed = weapons.map(w => w.group), named = Object.fromEntries(weapons.map(w => [w.id, w.name]));
for (const i of items) { i.key = [i.type, i.weapon, i.id].filter(Boolean).join('--'); i.asked = i.type === 'skin' && ASKED.includes(i.id); i.full = i.weapon ? `${named[i.weapon]} | ${i.name}` : i.type === 'gloves' ? `Gloves | ${i.name}` : i.type === 'hunter' ? `Hunter | ${i.name}` : i.name;
  i.how = i.how || source(i);
  i.words = [i.full, i.group, BARRELS[i.barrel], i.sort, i.about, i.rarity, i.how, i.type === 'weapon' ? 'plain' : ''].join(' ').toLowerCase(); }

const CHOICE = { find: '', type: '', rarity: '', weapon: '', barrel: '', sort: 'weapon', table: false, waiting: false }, choice = { ...CHOICE };
try { Object.assign(choice, JSON.parse(localStorage.items || '{}')); } catch { /* a page without a memory */ }
if (!BARRELS[choice.barrel]) choice.barrel = '';
if (choice.rarity !== 'none' && !RARITIES.some(r => r[0] === choice.rarity)) choice.rarity = '';
if (!ASKED.length) choice.waiting = false;
const reviews = new Map(); let db = null;

const ofType = (i, type) => !type || (type === 'Weapons' ? armed.includes(i.group) : i.group === type);
const fits = (i, c) => ofType(i, c.type) && (!c.rarity || (i.rarity || 'none') === c.rarity) && (!c.weapon || i.weapon === c.weapon || i.type === 'weapon' && i.id === c.weapon) && (!c.barrel || i.barrel === c.barrel) && (!c.waiting || i.asked) && c.find.toLowerCase().split(/\s+/).every(word => i.words.includes(word));
const ORDER = { rare: (a, b) => rank(b) - rank(a) || a.place - b.place, common: (a, b) => (rank(a) < 0) - (rank(b) < 0) || rank(a) - rank(b) || a.place - b.place, name: (a, b) => a.full.localeCompare(b.full) || a.place - b.place, weapon: (a, b) => a.place - b.place };

const cut = (file, across, down, n, square) => `<div class="cut ${square ? 'square' : ''}" style="background-image:url(pictures/${file});background-size:${across * 100}% ${down * 100}%;background-position:${across > 1 ? n % across / (across - 1) * 100 : 0}% ${down > 1 ? Math.floor(n / across) / (down - 1) * 100 : 0}%"></div>`;
const LAUGH = '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"><path d="M6 20v8h7l9 8V12l-9 8z" fill="currentColor"/><path d="M29 18c3 3 3 9 0 12M35 13c6 6 6 16 0 22"/></svg>';
const MOVE = '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><path d="M40 24a16 16 0 1 1-5-11.500M36 5v9h-9"/></svg>';
function picture(i, lazy = true) {
  const img = (src, full) => `<img src="${src}" alt="" ${full ? 'class="full"' : ''} ${lazy ? 'loading="lazy"' : ''}>`;
  if (i.type === 'weapon') return img(`pictures/${i.id}--plain.webp`);
  if (i.type === 'skin') return img(`pictures/${i.weapon}--${i.id}.webp`);
  if (i.type === 'gloves') return img(`pictures/pair-${i.id}.webp`);
  if (i.type === 'hunter') return img(`pictures/${i.id}.webp`, true);
  if (i.type === 'badge') return cut('earned-badges.webp', 4, 3, i.at, true);
  if (i.type === 'smoke') return `<div class="puff" style="--p:${esc(i.color)}"></div>`;
  if (i.type === 'burst') return i.at ? cut('prop-gifts.webp', 8, 4, i.at - 1, true) : '<div class="puff" style="--p:#f2746b;filter:none;background:radial-gradient(circle 5px at 20% 40%,#e8503a 98%,#0000),radial-gradient(circle 5px at 40% 20%,#ffc23c 98%,#0000),radial-gradient(circle 5px at 60% 55%,#2f8f86 98%,#0000),radial-gradient(circle 5px at 75% 25%,#3f78cf 98%,#0000),radial-gradient(circle 5px at 50% 80%,#d6368b 98%,#0000),radial-gradient(circle 5px at 85% 65%,#e8503a 98%,#0000)"></div>';
  return i.at < 6 ? LAUGH : MOVE;
}
const sign = i => { if (!i.asked) return ''; const s = reviews.get(i.id)?.status; return `<em class="${s || ''}">${s === 'approved' ? 'Approved' : s === 'change' ? 'Change asked' : 'New'}</em>`; };
const card = i => `<button type="button" class="card" data-key="${i.key}" style="--c:var(--${color(i)})"><div class="pic">${picture(i)}</div>${sign(i)}<b>${esc(i.full)}</b></button>`;
const grid = list => `<div class="grid">${list.map(card).join('')}</div>`;

function sections(list) {
  if (choice.sort !== 'weapon') return grid(list);
  const blocks = new Map(); for (const i of list) { const k = i.weapon || (i.type === 'weapon' ? i.id : i.group); if (!blocks.has(k)) blocks.set(k, []); blocks.get(k).push(i); }
  return [...blocks].map(([k, of]) => { const w = weapons.find(x => x.id === k), own = w && items.filter(i => i.weapon === k).length;
    return `<section><h2>${esc(w ? w.name : k)}</h2><p>${w ? `${own} skins of its own. ${esc(w.about)}` : k === 'Prop rewards' ? 'Smoke for a new disguise, what flies out of decoys, and the last laugh.' : k === 'Gloves' ? 'They go with every weapon and every Hunter.' : k === 'Badges' ? 'For great rounds, shown beside the name.' : 'Four for everybody, and four who turn up in barrels.'}</p>${grid(of)}</section>`; }).join('');
}
const name_of = i => `<button type="button" data-key="${i.key}">${esc(i.name)}${i.asked && !reviews.get(i.id)?.status ? '<u>New</u>' : ''}</button>`;
// One line for each weapon, one column for each rarity: where skins are missing is easy to see.
function table(list) {
  const shown = new Set(list.map(i => i.key)), columns = RARITIES.slice(0, 5).filter(r => list.some(i => i.rarity === r[0]));
  const lines = [...weapons.map(w => [w.name, w.group, items.filter(i => i.weapon === w.id)]), ...TYPES.slice(6).map(t => [t, '', items.filter(i => i.group === t)])].map(([name, group, of]) => [name, group, of.filter(i => shown.has(i.key))]).filter(l => l[2].length);
  return `<div class="scroll"><table><thead><tr><th></th>${columns.map(r => `<th style="--c:var(--${r[1]})">${r[0]}<small>${r[2]}</small></th>`).join('')}</tr></thead><tbody>${lines.map(([name, group, of]) => `<tr><th>${esc(name)}<small>${group || ''}</small></th>${of.every(i => !i.rarity) && !group ? `<td colspan="${columns.length || 1}" class="many" style="--c:var(--none)">${of.map(name_of).join('')}</td>` : columns.map(r => `<td style="--c:var(--${r[1]})">${of.filter(i => i.rarity === r[0]).map(name_of).join('') || '<i>None</i>'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}

let list = [];
function draw() {
  try { localStorage.items = JSON.stringify(choice); } catch { /* as above */ }
  list = items.filter(i => fits(i, choice)).sort(ORDER[choice.sort]);
  const skins = list.filter(i => i.type === 'skin').length, mixed = Object.keys(CHOICE).some(k => k !== 'sort' && k !== 'table' && choice[k] !== CHOICE[k]);
  $('count').innerHTML = list.length ? `${list.length} ${list.length === 1 ? 'item' : 'items'}${skins && skins < list.length ? `, ${skins} of them weapon skins` : ''}. ${mixed ? '<button type="button" id="all">Show everything</button>' : ''}` : 'Nothing here has all of that. <button type="button" id="all">Show everything</button>';
  if ($('all')) $('all').onclick = () => { Object.assign(choice, { ...CHOICE, sort: choice.sort, table: choice.table }); $('find').value = ''; draw(); };
  $('list').innerHTML = choice.table ? table(list) : sections(list);
  const chip = (now, value, label, n, c) => `<button type="button" aria-pressed="${now === value}" data-v="${value}">${c ? `<i class="dot" style="--c:var(--${c})"></i>` : ''}${label}<small>${n}</small></button>`;
  $('types').innerHTML = chip(choice.type, '', 'All types', items.filter(i => fits(i, { ...choice, type: '' })).length) + TYPES.map(t => chip(choice.type, t, t, items.filter(i => fits(i, { ...choice, type: t })).length)).join('');
  $('rarities').innerHTML = chip(choice.rarity, '', 'All rarities', items.filter(i => fits(i, { ...choice, rarity: '' })).length) + RARITIES.map(r => chip(choice.rarity, r[0] || 'none', r[0] || 'Without', items.filter(i => fits(i, { ...choice, rarity: r[0] || 'none' })).length, r[1])).join('');
  $('weapon').value = choice.weapon; $('barrel').value = choice.barrel; $('sort').value = choice.sort; $('as-table').setAttribute('aria-pressed', choice.table); $('as-pictures').setAttribute('aria-pressed', !choice.table); $('waiting').setAttribute('aria-pressed', choice.waiting); tally();
}
function tally() { $('waiting').hidden = !ASKED.length; const done = ASKED.filter(id => reviews.get(id)?.status === 'approved').length; $('waiting').textContent = done === ASKED.length ? `All ${done} new skins approved` : `Show the ${ASKED.length} new skins, ${done} approved`; }

$('weapon').innerHTML = '<option value="">All weapons</option>' + weapons.map(w => `<option value="${w.id}">${esc(w.name)}</option>`).join('');
$('barrel').innerHTML = '<option value="">All barrels</option>' + Object.entries(BARRELS).map(([id, name]) => `<option value="${id}">${name}</option>`).join('');
$('find').value = choice.find;
$('find').oninput = e => { choice.find = e.target.value.trim(); draw(); };
$('weapon').onchange = e => { choice.weapon = e.target.value; if (choice.weapon) choice.type = ''; draw(); };
$('barrel').onchange = e => { choice.barrel = e.target.value; draw(); };
$('sort').onchange = e => { choice.sort = e.target.value; draw(); };
$('as-table').onclick = () => { choice.table = true; draw(); }; $('as-pictures').onclick = () => { choice.table = false; draw(); };
$('waiting').onclick = () => { const on = !choice.waiting; Object.assign(choice, { ...CHOICE, sort: choice.sort, table: choice.table, waiting: on }); $('find').value = ''; draw(); };
const pick = (box, key) => { $(box).onclick = e => { const b = e.target.closest('button'); if (!b) return; choice[key] = b.dataset.v; draw(); $(box).querySelector('[aria-pressed=true]')?.focus(); }; }; pick('types', 'type'); pick('rarities', 'rarity');
$('filters').onsubmit = e => e.preventDefault();
$('list').onclick = e => { const b = e.target.closest('[data-key]'); if (b) open(items.find(i => i.key === b.dataset.key)); };

// --- One item, large ---

const one = $('one'); let now = null, stage = null;
function open(i) {
  stage?.near(false); stage = null; now = i; one.style.setProperty('--c', `var(--${color(i)})`);
  const live = ['weapon', 'skin', 'gloves'].includes(i.type), chance = RARITIES.find(r => r[0] === i.rarity)?.[2], at = list.indexOf(i);
  const facts = [['For', i.weapon ? 'This weapon alone' : i.type === 'gloves' ? 'Every Hunter, with every weapon' : ''], ['Type', i.group], ['Rarity', i.rarity], ['How to get it', i.how.replace(/climb (\d)/, (_, n) => `the ${['second', 'third', 'fourth'][n - 2]} time up to level 40`)], ['How often', i.barrel && i.type !== 'hunter' ? chance : ''], ['Style', i.type === 'skin' || i.type === 'gloves' ? i.sort[0].toUpperCase() + i.sort.slice(1) : '']].filter(f => f[1]);
  one.innerHTML = `<button type="button" class="close">Close</button><div class="stage">${live ? '' : picture(i, false)}</div>
    <div class="about"><div><h2 id="one-name">${esc(i.full)}</h2>${i.about ? `<p>${esc(i.about)}</p>` : ''}<dl>${facts.map(f => `<dt>${f[0]}</dt><dd>${esc(f[1])}</dd>`).join('')}</dl></div>
    <div>${live ? `<div class="wear"><p class="label">Condition</p><div class="chips">${WEAR.map((w, n) => `<button type="button" data-wear="${w[1]}" aria-pressed="${n === 0}">${w[0]}</button>`).join('')}</div></div>` : ''}<div class="review"></div></div></div>
    <div class="step"><button type="button" id="before" ${at > 0 ? '' : 'disabled hidden'}>Previous</button><span></span><button type="button" id="after" ${at >= 0 && at < list.length - 1 ? '' : 'disabled hidden'}>Next</button></div>`;
  one.querySelector('.close').onclick = () => one.close(); one.querySelector('#before').onclick = () => open(list[at - 1]); one.querySelector('#after').onclick = () => open(list[at + 1]);
  if (!one.open) one.showModal(); one.scrollTop = 0; answer(i);
  if (live) {
    const def = WEAPONS.find(w => w.id === (i.weapon || i.id)), finish = i.type === 'skin' ? FINISHES.find(f => dashed(f.name) === i.id) : null, el = one.querySelector('.stage');
    stage = new Stage(el, i.type === 'gloves' ? { gloves: GLOVES.find(g => g.id === i.id), hunter: HUNTERS[0] } : { weapon: def, finish }, { still: picture(i).match(/src="([^"]+)"/)[1], sharp: true, foot: 0 });
    one.querySelector('.wear').onclick = e => { const b = e.target.closest('button'); if (!b) return; stage.set({ wear: +b.dataset.wear }); for (const o of one.querySelectorAll('.wear button')) o.setAttribute('aria-pressed', o === b); };
  }
}
one.addEventListener('close', () => { stage?.near(false); stage = null; const key = now?.key; now = null; draw(); document.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true }); });
one.addEventListener('click', e => { if (e.target === one) one.close(); });
one.addEventListener('keydown', e => { if (e.target.closest('textarea,canvas')) return; const b = { ArrowLeft: '#before', ArrowRight: '#after' }[e.key]; if (b) one.querySelector(b + ':not([disabled])')?.click(); });

// Approve, or ask for a change. Kept with the page, so Claude can read it. Anything can be changed, only what is new needs a yes.
function answer(i, problem) {
  const id = i.asked ? i.id : i.key, box = one.querySelector('.review'), data = reviews.get(id), status = data?.status;
  box.innerHTML = `<p class="label">${i.asked ? 'This skin is new. Is it good?' : 'Should something change?'}</p><p class="state" aria-live="polite"></p><div class="chips">${i.asked ? `<button type="button" class="ok" aria-pressed="${status === 'approved'}">Approve</button>` : ''}<button type="button" class="ask" aria-pressed="${status === 'change'}">Ask for a change</button></div><form hidden><label for="note">What should change?</label><textarea id="note"></textarea><button type="submit">Send</button></form>`;
  const state = box.querySelector('.state'), form = box.querySelector('form'), note = box.querySelector('textarea');
  state.textContent = problem || (status === 'approved' ? 'Approved' : status === 'change' ? `Change asked: ${data.note}` : i.asked ? 'Waiting for you' : ''); state.className = `state ${problem ? 'change' : status || ''}`; state.hidden = !state.textContent;
  const save = async (status, text = '') => {
    const before = reviews.get(id), put = { status, note: text, name: i.full, at: new Date().toISOString() }; reviews.set(id, put); answer(i);
    try { if (!db) throw 0; await db.doc('reviews/' + id).set(put); } catch { if (before) reviews.set(id, before); else reviews.delete(id); if (now === i) answer(i, 'That did not save. Please try again, or tell me in the project thread.'); } tally();
  };
  if (i.asked) box.querySelector('.ok').onclick = () => save(status === 'approved' ? 'open' : 'approved');
  box.querySelector('.ask').onclick = () => { form.hidden = !form.hidden; if (!form.hidden) { if (status === 'change') note.value = data.note; note.focus(); } };
  form.onsubmit = e => { e.preventDefault(); const text = note.value.trim(); if (text) save('change', text); else note.focus(); };
}
draw();
db = await globalThis.claude?.use?.('db') ?? null;
db?.collection('reviews').onSnapshot(s => { for (const d of s.docs) reviews.set(d.id, d.data()); if (!one.open) draw(); else { tally(); if (now && one.querySelector('.review form')?.hidden) answer(now); } });
