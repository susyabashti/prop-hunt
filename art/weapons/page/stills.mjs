// Render the page's still pictures with the page's own code:
// node stills.mjs <page folder> <output folder> [only names that match this]
import { createRequire } from 'module';
import fs from 'fs';
import http from 'http';
import path from 'path';

const { chromium } = createRequire(import.meta.url)('playwright');
const [root, out] = process.argv.slice(2, 4).map(p => path.resolve(p)), only = process.argv[4];
const TYPES = { '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.jpg': 'image/jpeg' };
const EMPTY = '<script type="importmap">{"imports":{"three":"/lib/three.module.js"}}</script><body>';
const SAND = '#dcc4a0', REST = { yaw: -14, pitch: 8 };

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
const { weapons, finishes, gloves, wear } = await page.evaluate(async () => {
  const [{ Studio }, data, first] = await Promise.all([import('/studio.js'), import('/data.js'), import('/firstperson.js')]);
  Object.assign(window, { data, first, studio: new Studio() }); await studio.init();
  return { weapons: data.WEAPONS.map(w => w.id), finishes: data.FINISHES.map(f => ({ id: f.id, on: f.on })), gloves: [...data.GLOVE_CUTS, ...data.GLOVES].map(g => g.id), wear: data.WEAR };
});

// name, { weapon, finish, gloves, wear }, width, height, background (none is see-through), pose.
// With both a weapon and gloves the weapon is held.
const jobs = [
  ...weapons.map(weapon => [`plain-${weapon}`, { weapon }, 1200, 600, null, REST]),
  ...weapons.map(weapon => [`side-${weapon}`, { weapon }, 2000, 1200, null, { yaw: 0, pitch: 0 }]),
  ...finishes.map(f => [f.id, { weapon: f.on, finish: f.id }, 1200, 600, null, REST]),
  ...finishes.map(f => [`sw-${f.id}`, { weapon: f.on, finish: f.id }, 384, 384, SAND, { ...REST, at: 1, zoom: ['desert-eagle', 'karambit'].includes(f.on) ? 3 : 5 }]),
  ['sw-stock', { weapon: 'ak-47' }, 384, 384, SAND, { ...REST, at: 1, zoom: 5 }],
  ...gloves.map(g => [`gloves-${g}`, { gloves: g }, 1200, 600, null, {}]),
  ...gloves.map(g => [`sw-${g}`, { gloves: g }, 384, 384, SAND, { zoom: 2.4, x: .073 }]),
  ...wear.map(t => [`wear-${t.id}`, { weapon: 'ak-47', finish: 'kraken', wear: t.at }, 1200, 800, SAND, { ...REST, at: 1, zoom: 3.4, x: -.02, y: .02 }]),
  ['hands-ak-47', { weapon: 'ak-47', finish: 'kraken', gloves: 'field' }, 2100, 700, null, {}],
].filter(([name]) => !only || name.match(only));
for (const [name, ...job] of jobs) {
  const url = await page.evaluate(async ([{ weapon, finish, gloves, wear = .02 }, w, h, background, pose]) => {
    const gun = weapon && await studio.look(data.WEAPONS.find(x => x.id === weapon), data.FINISHES.find(x => x.id === finish) || null, { wear }), pair = gloves && await studio.gloves(data.GLOVES.find(x => x.id === gloves) || data.GLOVE_CUTS.find(x => x.id === gloves), { wear });
    if (gun && pair) { const [clip, time] = first.IDLE; Object.assign(pose, { hands: new first.FirstPerson(), gloves: pair, set: await first.loadClips(weapon), clip, time, view: {} }); }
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
