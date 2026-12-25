// Takes pictures of moments in the page's effects. usage: node pictures.mjs <page dir> <out dir> [--size WxH] [--light 0|1|2] [--behind] <effect[:pick]@second,second,...> ...
import { chromium } from 'playwright';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const args = process.argv.slice(2), at = args.indexOf('--size');
const [width, height] = at < 0 ? [1280, 760] : args.splice(at, 2)[1].split('x').map(Number);
const behind = args.includes('--behind') && !!args.splice(args.indexOf('--behind'), 1);
const dim = args.indexOf('--light'), light = dim < 0 ? 1 : Number(args.splice(dim, 2)[1]);
const [root, out, ...wanted] = args;
const kinds = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp' };
const server = http.createServer((q, r) => {
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]) === '/' ? 'index.html' : q.url.split('?')[0]);
  if (!fs.existsSync(f)) return r.writeHead(404).end();
  r.writeHead(200, { 'content-type': kinds[path.extname(f)] ?? 'text/plain' }).end(fs.readFileSync(f));
}).listen(0);
await new Promise((ok) => server.once('listening', ok));
const three = path.resolve('node_modules/three');
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.log(m.text().slice(0, 1500)); });
page.on('pageerror', (e) => console.log('ERROR', e.message));
await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: path.join(three, new URL(r.request().url()).pathname.replace(/^\/npm\/three@[^/]+\//, '')), contentType: 'text/javascript' }));
await page.route('https://fonts.*/**', (r) => r.abort());
await page.addInitScript(() => { window.still = true; });
await page.goto(`http://localhost:${server.address().port}/`);
await page.waitForFunction(() => window.effects?.state.ready, null, { timeout: 60000 });
await page.evaluate((n) => document.querySelectorAll('#light button')[n].click(), light);
for (const w of wanted) {
  const [what, when] = w.split('@'), [id, pick] = what.split(':');
  await page.evaluate(async ([id, pick, behind]) => {
    const r = window.effects;
    r.state.ready = false;
    if (pick) r.state.picks[id] = pick;
    history.replaceState(null, '', `#${id}`);
    await r.open();
    r.player.restart();
    if (behind) document.querySelectorAll('#pick .chips')[1]?.lastChild.click();
  }, [id, pick, behind]);
  for (const t of when.split(',')) {
    await page.evaluate((t) => { const { player, show } = window.effects; while (player.time < t - 1e-6) player.step(Math.min(1 / 60, t - player.time)); show(); }, Number(t));
    await page.screenshot({ path: path.join(out, `${id}${pick ? `-${pick}` : ''}-${t}.jpg`), type: 'jpeg', quality: 88 });
  }
}
await browser.close();
server.close();
