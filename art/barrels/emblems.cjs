// Draws the emblems as pictures for make.py: node emblems.cjs [id ...]
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const folder = path.join(__dirname, 'emblems');
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 512, height: 512 } });
  const ids = process.argv.slice(2).length ? process.argv.slice(2) : fs.readdirSync(folder).filter(f => f.endsWith('.svg')).map(f => f.slice(0, -4));
  for (const id of ids) {
    await page.setContent(`<body style="margin:0">${fs.readFileSync(path.join(folder, id + '.svg'), 'utf8')}`);
    await page.screenshot({ path: path.join(folder, id + '.png'), omitBackground: true });
  }
  await browser.close();
})();
