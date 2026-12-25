// Shrinks the models that the approval page shows, and writes each as text, because a published page may not be
// allowed to fetch .glb files. usage: node models.mjs <out dir> <file.glb> ...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, simplify, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';

const [out, ...files] = process.argv.slice(2);
await MeshoptEncoder.ready;
await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
fs.mkdirSync(out, { recursive: true });
await Promise.all(files.map(async (f) => {
  const doc = await io.read(f);
  await doc.transform(dedup(), weld(), prune({ keepLeaves: true }), simplify({ simplifier: MeshoptSimplifier, ratio: 0.5, error: 0.0008 }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 82, resize: [1024, 1024] }),
    meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  const glb = await io.writeBinary(doc), to = path.join(out, path.basename(f, '.glb') + '.json');
  fs.writeFileSync(to, JSON.stringify([Buffer.from(glb).toString('base64')]));
  console.log(path.basename(to), Math.round(fs.statSync(to).size / 1024), 'KB');
}));
