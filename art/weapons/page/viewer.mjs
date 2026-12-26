// An empty browser page that can import the finished page's own code. For stills.mjs and frames.mjs.
import { createRequire } from 'module';
import fs from 'fs';
import http from 'http';
import path from 'path';

const { chromium } = createRequire(import.meta.url)('playwright');
const TYPES = { '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.jpg': 'image/jpeg' };
const EMPTY = '<script type="importmap">{"imports":{"three":"/lib/three.module.js"}}</script><body>';

export async function viewer(root) {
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
  return Object.assign(page, { finish: async () => { await browser.close(); server.close(); } });
}
