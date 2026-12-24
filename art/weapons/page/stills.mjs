// Render the page's still pictures with the page's own code: node stills.mjs <page folder> <output folder>
import { createRequire } from 'module';
import fs from 'fs';
import http from 'http';
import path from 'path';

const { chromium } = createRequire(import.meta.url)('playwright');
const [root, out] = process.argv.slice(2).map(p => path.resolve(p));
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
const { weapons, finishes, wear } = await page.evaluate(async () => {
  const [{ Studio }, data] = await Promise.all([import('/studio.js'), import('/data.js')]);
  window.data = data; window.studio = new Studio(); await studio.init();
  return { weapons: data.WEAPONS.map(w => w.id), finishes: data.FINISHES.map(f => ({ id: f.id, on: f.on })), wear: data.WEAR };
});

// name, weapon, finish, size, background (none is see-through), pose, wear
const jobs = [
  ...weapons.map(w => [`plain-${w}`, w, null, 1200, 600, null, REST]),
  ...weapons.map(w => [`side-${w}`, w, null, 2000, 1200, null, { yaw: 0, pitch: 0 }]),
  ...finishes.map(f => [f.id, f.on, f.id, 1200, 600, null, REST]),
  ...finishes.map(f => [`sw-${f.id}`, f.on, f.id, 384, 384, SAND, { ...REST, at: 1, zoom: ['desert-eagle', 'karambit'].includes(f.on) ? 3.2 : 5 }]),
  ['sw-stock', 'ak-47', null, 384, 384, SAND, { ...REST, at: 1, zoom: 5 }],
  ...wear.map(t => [`wear-${t.id}`, 'ak-47', 'kraken', 1200, 800, SAND, { ...REST, at: 1, zoom: 3.7, x: -.02, y: .12 }, t.at]),
];
for (const [name, ...job] of jobs) {
  const url = await page.evaluate(async ([weapon, finish, w, h, background, pose, wear = .02]) => {
    const look = await studio.look(data.WEAPONS.find(x => x.id === weapon), data.FINISHES.find(x => x.id === finish) || null, { wear });
    studio.draw(look, w, h, pose);
    const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h }), ctx = canvas.getContext('2d');
    if (background) { ctx.fillStyle = background; ctx.fillRect(0, 0, w, h); }
    ctx.drawImage(studio.r.domElement, 0, studio.h - h, w, h, 0, 0, w, h); look.free();
    return canvas.toDataURL('image/png');
  }, job);
  fs.writeFileSync(path.join(out, `${name}.png`), Buffer.from(url.split(',')[1], 'base64'));
}
await browser.close(); server.close();
console.log(`${jobs.length} stills`);
