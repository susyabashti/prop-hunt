// Make the card pictures and the line-up of one map, from the page folder that `pack.py` filled.
// usage: node pictures.mjs <page folder> <map>     (needs the playwright and sharp packages)
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { chromium } from 'playwright';
import sharp from 'sharp';

const [page, map] = process.argv.slice(2);
const here = path.dirname(new URL(import.meta.url).pathname);
const TYPES = { html: 'text/html', js: 'text/javascript', json: 'application/json' };
const server = http.createServer((q, r) => {
  const name = path.normalize(decodeURIComponent(q.url.split('?')[0]));
  const file = name === '/pictures.html' ? path.join(here, name) : path.join(page, name);
  if (!fs.existsSync(file)) { r.writeHead(404); r.end(); return; }
  r.writeHead(200, { 'content-type': TYPES[file.split('.').pop()] ?? 'application/octet-stream' });
  fs.createReadStream(file).pipe(r);
}).listen(0, '127.0.0.1');
const props = JSON.parse(fs.readFileSync(path.join(page, 'catalog.json'))).maps.find((m) => m.id === map).props;
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const tab = await browser.newPage();
tab.on('pageerror', (e) => { console.error(e.message); process.exitCode = 1; });
await tab.goto(`http://127.0.0.1:${server.address().port}/pictures.html`);
await tab.waitForFunction('window.ready');
const bytes = (url) => Buffer.from(url.split(',')[1], 'base64');
const img = path.join(page, 'img');
fs.mkdirSync(img, { recursive: true });
for (const p of props) {
  await sharp(bytes(await tab.evaluate((q) => window.card(q), p))).webp({ quality: 84 }).toFile(path.join(img, `${p.id}.webp`));
}
const line = await tab.evaluate((q) => window.line(q), props);
const info = await sharp(bytes(line.png)).webp({ quality: 86 }).toFile(path.join(img, `${map}-line.webp`));
fs.writeFileSync(path.join(img, `${map}-line.json`), JSON.stringify({ src: `img/${map}-line.webp`, width: info.width, height: info.height, items: line.items }));
console.log(props.length, 'cards and the line-up for', map);
await browser.close();
server.close();
