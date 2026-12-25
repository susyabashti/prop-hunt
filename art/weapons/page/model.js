// Loads a weapon: its parts, its masks, and the artwork finishes need.
import * as THREE from 'three';
import { GLTFLoader } from './lib/GLTFLoader.js';

const gltf = new GLTFLoader(), tex = new THREE.TextureLoader();
const arts = new Map(), models = new Map();
const BASE = new URL('./assets/', import.meta.url).href;

function art(id) {
  if (!arts.has(id)) arts.set(id, tex.loadAsync(`${BASE}art-${id}.webp`).then(t => { t.colorSpace = id === 'scroll' ? THREE.NoColorSpace : THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t; }));
  return arts.get(id);
}
// Models travel as text, because a shared page may only fetch text, pictures and fonts.
async function model(id) {
  const { glb } = await (await fetch(`${BASE}${id}.json`)).json(); return gltf.parseAsync(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, '');
}
const ready = new Map();
export async function needArt(finish) { if (finish?.art && !ready.has(finish.art)) ready.set(finish.art, await art(finish.art)); }

export const artOf = id => ready.get(id);

export function loadWeapon(def) {
  if (models.has(def.id)) return models.get(def.id);
  const job = (async () => {
    const [g, mask, detail] = await Promise.all([model(def.id), tex.loadAsync(`${BASE}${def.id}-masks.jpg`), tex.loadAsync(`${BASE}${def.id}-detail.webp`).catch(() => null)]);
    if (detail) { detail.flipY = true; detail.colorSpace = THREE.NoColorSpace; detail.anisotropy = 4; }
    mask.flipY = true; mask.colorSpace = THREE.NoColorSpace; mask.anisotropy = 4;
    const root = g.scene, meshes = [], parts = {}, sockets = {};
    root.traverse(o => { if (o.isMesh) { meshes.push(o); parts[o.name] = o; o.castShadow = o.receiveShadow = true; const z = o.geometry.getAttribute('_zone'); const f = new Float32Array(z.count); for (let i = 0; i < z.count; i++) f[i] = z.getX(i); o.geometry.setAttribute('zone', new THREE.BufferAttribute(f, 1));
      const u = o.geometry.getAttribute('uv'), v = new Float32Array(u.count * 2); for (let i = 0; i < u.count; i++) { v[2 * i] = u.getX(i); v[2 * i + 1] = 1 - u.getY(i); } o.geometry.setAttribute('uv', new THREE.BufferAttribute(v, 2)); }
      else if (o.name.startsWith('socket-')) sockets[o.name.slice(7)] = o.position.clone(); });
    const box = new THREE.Box3().setFromObject(root), size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
    return { def, root, meshes, parts, sockets, size, mid, mask, detail, art: artOf, origin: new THREE.Vector3(mid.z * 1000, mid.y * 1000, 0),
      min: new THREE.Vector3(-size.z * 500, -size.y * 500, 0), max: new THREE.Vector3(size.z * 500, size.y * 500, 0), half: size.x * 500 * .72,
      uvMeshes: mat => meshes.map(m => { const c = new THREE.Mesh(m.geometry, mat); c.frustumCulled = false; return c; }) };
  })();
  models.set(def.id, job); return job;
}
