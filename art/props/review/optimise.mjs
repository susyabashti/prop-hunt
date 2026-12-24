// Shrinks the baked models for the review page: WebP textures, packed vertices, no quality change
// that you can see at this size. usage: node optimise.mjs <in dir> <out dir> [slug ...]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';

const [src, out, ...only] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
fs.mkdirSync(out, { recursive: true });
for (const f of fs.readdirSync(src).filter((f) => f.endsWith('.glb'))) {
  const slug = f.slice(0, -4), to = path.join(out, f);
  if (only.length && !only.includes(slug)) continue;
  if (fs.existsSync(to) && fs.statSync(to).mtimeMs > fs.statSync(path.join(src, f)).mtimeMs) continue;
  const doc = await io.read(path.join(src, f));
  await doc.transform(dedup(), weld(), prune(),
    textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 84, slots: /^(?!normalTexture)/ }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 88, slots: /^normalTexture/ }),
    meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  await io.write(to, doc);
  console.log(slug, Math.round(fs.statSync(path.join(src, f)).size / 1024), '->', Math.round(fs.statSync(to).size / 1024), 'KB');
}
