// One picture with many moments of a weapon's clips, as the player sees them:
// node page/frames.mjs <page folder> <out.jpg> <weapon> [--hunter marshal] [--wide 420] [--columns 6] <clip>@<seconds> <clip>@<from>-<to>/<step> ...
import fs from 'fs';
import path from 'path';
import { viewer } from './viewer.mjs';

const [root, out, weapon, ...rest] = process.argv.slice(2), ask = { hunter: 'marshal', wide: 420, columns: 6 }, moments = [];
while (rest.length) {
  const word = rest.shift();
  if (word.startsWith('--')) { ask[word.slice(2)] = rest.shift(); continue; }
  const [clip, when] = word.split('@'), [from, to = from, step = 1] = when.split(/[-/]/).map(Number);
  for (let i = 0; from + i * step <= to + 1e-6; i++) moments.push([clip, from + i * step]);
}
const page = await viewer(path.resolve(root));
const url = await page.evaluate(async ([weapon, moments, { hunter, wide, columns }]) => {
  const [{ Studio }, data, first] = await Promise.all([import('/studio.js'), import('/data.js'), import('/firstperson.js')]);
  const studio = new Studio(), who = data.HUNTERS.find(h => h.id === hunter), w = +wide, h = Math.round(w * 9 / 16);
  await studio.init();
  const gun = await studio.look(data.WEAPONS.find(x => x.id === weapon), null, { size: 1024 }), gloves = await studio.gloves(who.own, who, { size: 1024, arms: true });
  const set = await first.loadClips(weapon), hands = new first.FirstPerson();
  const canvas = Object.assign(document.createElement('canvas'), { width: w * columns, height: h * Math.ceil(moments.length / columns) }), ctx = canvas.getContext('2d');
  ctx.fillStyle = '#c9b79a'; ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.fillStyle = '#000'; ctx.font = '15px sans-serif';
  moments.forEach(([clip, time], i) => {
    if (!set.clips[clip]) throw new Error(`${weapon} has no clip ${clip}, only ${Object.keys(set.clips).join(', ')}`);
    studio.draw(gun, w, h, { hands, gloves, set, clip, time, view: {} });
    const x = w * (i % columns), y = h * Math.floor(i / columns);
    ctx.drawImage(studio.r.domElement, 0, studio.h - h, w, h, x, y, w, h); ctx.strokeRect(x, y, w, h); ctx.fillText(`${clip} ${time.toFixed(2)}`, x + 6, y + 17);
  });
  return canvas.toDataURL('image/jpeg', .86);
}, [weapon, moments, ask]);
fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64'));
await page.finish();
