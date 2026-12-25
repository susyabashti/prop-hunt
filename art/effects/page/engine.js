// The game's own effects, running in the page. engine.json is built from the game's code by ../build.sh.
const { wasm, sprites, grass } = await (await fetch('engine.json')).json();
const bytes = Uint8Array.from(atob(wasm), (c) => c.charCodeAt(0));
const quiet = new Proxy({}, { get: () => () => 0 });
const { instance } = await WebAssembly.instantiate(bytes, { wasi_snapshot_preview1: quiet });
export const game = instance.exports;
game._initialize?.();
game.begin();

const floats = (at, count) => new Float32Array(game.memory.buffer, at, count);
const text = (at) => {
  const all = new Uint8Array(game.memory.buffer, at);
  return new TextDecoder().decode(all.slice(0, all.indexOf(0)));
};
const table = (count, id) => new Map(Array.from({ length: count }, (_, i) => [text(id(i)), i]));

export const forms = table(game.forms(), game.form_id);
export const weapons = table(game.weapons(), game.weapon_id);
export const sizeOf = (form) => [...floats(game.form_size(form), 3)];
export const MATERIAL = { stone: 0, wood: 1, metal: 2, ceramic: 3, glass: 4, fabric: 5, rubber: 6, plaster: 7, water: 8 };

// The solid pieces: staves, shards, stars, confetti and cartridges.
export const pieceShapes = {
  points: floats(game.vertices(), game.vertex_count() * 6).slice(),
  indices: new Uint32Array(game.memory.buffer, game.indices(), game.index_count()).slice(),
  meshes: Array.from({ length: game.meshes() }, (_, i) => [...new Uint32Array(game.memory.buffer, game.mesh(i), 4)]),
  materials: Array.from({ length: game.material_count() }, (_, i) => [...floats(game.materials() + i * 40, 10)]),
};
export const billow = { size: game.billow_size(), data: new Uint8Array(game.memory.buffer, game.billow_picture(), game.billow_size() ** 2 * 4).slice() };

export function lightOf(phase, heading) {
  const v = [...floats(game.light_of(phase, heading), 17)], three = (i) => v.slice(i * 3, i * 3 + 3);
  return { toSun: three(0), sun: three(1), zenith: three(2), horizon: three(3), ground: three(4), exposure: v[15], bloom: v[16] };
}
export function spritesFor(viewProjection, projection) {
  const at = floats(game.camera_matrices(), 32);
  at.set(viewProjection, 0);
  at.set(projection, 16);
  const count = game.sprite_count();
  return { count, data: floats(game.sprites(), count * 20) };
}
export const pieces = () => ({ count: game.piece_count(), data: floats(game.pieces(), game.piece_count() * 18) });
export const flashes = () => ({ count: game.flash_count(), data: floats(game.flashes(), game.flash_count() * 8) });

// What makes the shared shader code readable in a browser.
export const SHARED = `
#define PH_FN
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define atan2 atan
#ifndef saturate
#define saturate(x) clamp((x), 0.0, 1.0)
#endif
`;
export const SPRITE_CODE = sprites, GRASS_CODE = grass;
