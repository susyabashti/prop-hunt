// Draws every weapon in each of its skins with the weapons page's own code:
// node stills.mjs <page folder of art/weapons> <output folder> [weapons]
import fs from 'fs';
import { dashed, skins } from '../weapons/page/names.mjs';
import { viewer } from '../weapons/page/viewer.mjs';

const [root, out, ...only] = process.argv.slice(2), page = await viewer(root), W = 960, H = 540;
const { weapons, finishes } = await page.evaluate(async () => {
  const [{ Studio }, data] = await Promise.all([import('/studio.js'), import('/data.js')]); Object.assign(window, { data, studio: new Studio() }); await studio.init();
  return { weapons: data.WEAPONS.map(w => w.id), finishes: data.FINISHES.map(f => [f.id, f.name]) };
});
const jobs = [...weapons.map(weapon => ({ weapon, look: 'plain' })), ...skins].filter(s => !only.length || only.includes(s.weapon));
for (const { weapon, look } of jobs) {
  const url = await page.evaluate(async ([weapon, finish, W, H]) => {
    const look = await studio.look(data.WEAPONS.find(w => w.id === weapon), data.FINISHES.find(f => f.id === finish) || null), canvas = Object.assign(document.createElement('canvas'), { width: W, height: H });
    studio.draw(look, W, H, { yaw: -16, pitch: 9, zoom: 1.02 }); studio.blit(canvas.getContext('2d'), W, H); look.free(); return canvas.toDataURL('image/webp', .86);
  }, [weapon, finishes.find(f => dashed(f[1]) === look)?.[0], W, H]);
  fs.writeFileSync(`${out}/${weapon}--${look}.webp`, Buffer.from(url.split(',')[1], 'base64'));
}
await page.finish();
