// Render the page's still pictures with the page's own code:
// node stills.mjs <page folder> <output folder> [only names that match this]
import { createRequire } from 'module';
import fs from 'fs';
import http from 'http';
import path from 'path';
import { dashed } from './names.mjs';

const { chromium } = createRequire(import.meta.url)('playwright');
const [root, out] = process.argv.slice(2, 4).map(p => path.resolve(p)), only = process.argv[4];
const TYPES = { '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.jpg': 'image/jpeg' };
const EMPTY = '<script type="importmap">{"imports":{"three":"/lib/three.module.js"}}</script><body>';
const SAND = '#dcc4a0', REST = { yaw: -14, pitch: 8 };
// Turned to look at its left side, which shows the backs of both hands. The piece of the view goes from the muzzle, or
// from the broadest sleeve, to the lower right corner.
const LOOKED_AT = { time: 1.7, part: { x: .2833, y: .3093, w: .7167, h: .6907 } };

const server = http.createServer((request, response) => {
  if (request.url === '/') { response.setHeader('content-type', 'text/html'); return response.end(EMPTY); }
  fs.readFile(path.join(root, path.normalize(decodeURIComponent(request.url))), (error, data) => {
    if (error) { response.statusCode = 404; return response.end(); }
    response.setHeader('content-type', TYPES[path.extname(request.url)] || 'application/octet-stream'); response.end(data);
  });
}).listen(0, '127.0.0.1');
await new Promise(done => server.once('listening', done));

const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage();
page.on('pageerror', error => { console.error(error); process.exitCode = 1; });
await page.goto(`http://127.0.0.1:${server.address().port}/`);
const { weapons, finishes, gloves, pairs, hunters, wear } = await page.evaluate(async () => {
  const [{ Studio }, data, first] = await Promise.all([import('/studio.js'), import('/data.js'), import('/firstperson.js')]);
  Object.assign(window, { data, first, studio: new Studio() }); await studio.init();
  return { weapons: data.WEAPONS.map(w => w.id), finishes: data.FINISHES.map(f => ({ id: f.id, on: f.on, name: f.name })), gloves: [...data.GLOVE_CUTS, ...data.GLOVES].map(g => g.id), pairs: data.GLOVES.map(g => g.id), hunters: data.HUNTERS.map(h => h.id), wear: data.WEAR };
});

// name, { weapon, finish, gloves, hunter, wear, arms }, width, height, background (none is see-through), pose.
// With both a weapon and a Hunter the weapon is held. A Hunter without gloves wears their own.
const jobs = [
  ...weapons.map(weapon => [`plain-${weapon}`, { weapon }, 1200, 600, null, REST]),
  ...weapons.map(weapon => [`side-${weapon}`, { weapon }, 2000, 1200, null, { yaw: 0, pitch: 0 }]),
  // For the game's menus, see game_pictures.py.
  ...weapons.map(weapon => [`game-weapon-${weapon}`, { weapon }, 4000, 2400, null, { yaw: 0, pitch: 0 }]),
  ...finishes.map(f => [`game-finish-${dashed(f.name)}`, { weapon: f.on, finish: f.id }, 4000, 2400, null, { yaw: 0, pitch: 0 }]),
  ...hunters.flatMap(h => [['own', {}], ...pairs.map(g => [g, { gloves: g }])].map(([name, worn]) => [`game-hands-${h}-${name}`, { weapon: 'mp5', hunter: h, ...worn }, 3696, 2004, null, LOOKED_AT])),
  ...hunters.map(h => [`game-pair-own-${h}`, { hunter: h, arms: false }, 3400, 2700, null, { foot: h === 'nonna' ? .3 : .13 }]),   // Hers reach far up the arm.
  ...pairs.map(g => [`game-pair-${g}`, { gloves: g }, 3400, 2700, null, {}]),
  ...finishes.map(f => [f.id, { weapon: f.on, finish: f.id }, 1200, 600, null, REST]),
  ...finishes.map(f => [`sw-${f.id}`, { weapon: f.on, finish: f.id }, 384, 384, SAND, { ...REST, at: 1, zoom: ['desert-eagle', 'karambit'].includes(f.on) ? 3 : 5 }]),
  ['sw-stock', { weapon: 'ak-47' }, 384, 384, SAND, { ...REST, at: 1, zoom: 5 }],
  ...gloves.map(g => [`gloves-${g}`, { gloves: g }, 1200, 600, null, {}]),
  ...gloves.map(g => [`sw-${g}`, { gloves: g }, 384, 384, SAND, { zoom: 2.4, x: .073 }]),
  ...wear.map(t => [`wear-${t.id}`, { weapon: 'ak-47', finish: 'kraken', wear: t.at }, 1200, 800, SAND, { ...REST, at: 1, zoom: 3.4, x: -.02, y: .02 }]),
  ...hunters.map(h => [`arms-${h}`, { hunter: h }, 1200, 600, null, { sleeves: true }]),
  ...hunters.map(h => [`sw-own-${h}`, { hunter: h }, 384, 384, SAND, { zoom: 2.4, x: .073 }]),
  ['hands-ak-47', { weapon: 'ak-47', finish: 'kraken', hunter: 'marshal' }, 2100, 700, null, {}],
  ['hands-m4a1-s', { weapon: 'm4a1-s', finish: 'shard', hunter: 'gatecrasher' }, 1600, 1000, null, {}],
].filter(([name]) => !only || name.match(only));
for (const [name, ...job] of jobs) {
  const url = await page.evaluate(async ([{ weapon, finish, gloves, hunter, wear = .02, arms = !!hunter }, w, h, background, pose]) => {
    const gun = weapon && await studio.look(data.WEAPONS.find(x => x.id === weapon), data.FINISHES.find(x => x.id === finish) || null, { wear }), who = data.HUNTERS.find(x => x.id === hunter) || data.HUNTERS[0];
    const pair = (gloves || hunter) && await studio.gloves([...data.GLOVES, ...data.GLOVE_CUTS].find(x => x.id === gloves) || who.own, who, { wear, arms });
    if (gun && pair) { const [clip, time] = first.IDLE; pose = Object.assign({ clip, time }, pose, { hands: new first.FirstPerson(), gloves: pair, set: await first.loadClips(weapon), view: {} }); }
    studio.draw(gun || pair, w, h, pose);
    const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h }), ctx = canvas.getContext('2d');
    if (background) { ctx.fillStyle = background; ctx.fillRect(0, 0, w, h); }
    ctx.drawImage(studio.r.domElement, 0, studio.h - h, w, h, 0, 0, w, h); gun?.free(); pair?.free();
    return canvas.toDataURL('image/png');
  }, job);
  fs.writeFileSync(path.join(out, `${name}.png`), Buffer.from(url.split(',')[1], 'base64'));
}
await browser.close(); server.close();
console.log(`${jobs.length} stills`);
