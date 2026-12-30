// Draws a map's layout as a simple block model, with the light of the approved art book.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const COLOURS = {
  paving: '#b9ac98', 'paving:dark': '#8d8172', 'paving:warm': '#c9a581', stone: '#b3a48c', trim: '#cbb894', earth: '#6b5846',
  plaster: '#e6d5b8', 'plaster:cream': '#ead7b4', 'plaster:rose': '#e2b79a', 'plaster:ochre': '#dfae74', 'plaster:apricot': '#e3bd92', 'plaster:sage': '#b9bd97', 'plaster:blue': '#a9bcc4',
  brick: '#b9785a', tile: '#c27651', wood: '#a9774a', dark: '#6d4a2e', water: '#5fa6ad', iron: '#4b4a50', leaf: '#7f9f42', canvas: '#c5352b', clay: '#c98660',
  'canvas:red': '#c9483c', 'canvas:green': '#6f8f5c', 'canvas:yellow': '#e0a93a', 'canvas:blue': '#3f73b8', copper: '#d0703f', brass: '#d9a441', velvet: '#8f2f3c', paint: '#2b8f88',
  'paint:red': '#c9483c', 'paint:yellow': '#e0a93a', 'paint:blue': '#3f73b8', 'paint:green': '#5d8a5a', glass: '#cfe3ea',
  sand: '#dcc190', planks: '#a8957c', timber: '#7d634a', hull: '#8d5a3b', shingle: '#8b7763', rope: '#cba56c', ice: '#bfe0ea', 'canvas:cream': '#ead9b5',
  'tile:black': '#2b2523', 'tile:mint': '#cdd6b8', 'plaster:mint': '#c3ccb0', 'plaster:white': '#dcdacd', oak: '#b08d47', cherry: '#9a4d20', 'wood:pink': '#b58670', 'wood:bread': '#c98a44', steel: '#b9c0c2', 'steel:dark': '#4a4846', 'steel:wire': '#a9d5dc',
  'timber:white': '#e2dccb', 'timber:plum': '#8a6474', 'timber:pale': '#d9c39a', 'timber:log': '#99663c', 'timber:grey': '#a7a196', 'timber:red': '#b04430', 'planks:walk': '#bfae97', 'planks:fence': '#b98d5e', hay: '#d9b04c', bark: '#7a573c',
  'wood:floor': '#b98a5a', 'wood:roof': '#9c9186', 'wood:trim': '#cbb99c', 'wood:bare': '#c49a66', 'wood:bark': '#7a573c', 'earth:floor': '#c1874f', 'earth:street': '#d39b5e', 'stone:red': '#bd6240', 'stone:ore': '#c98a3c', 'iron:bars': '#55545c', 'steel:tank': '#b3a89c',
  'paint:sign': '#e9d9ad', 'paint:pole': '#c9483c', 'paint:bone': '#efe6d2',
  'tile:blue': '#6b9abb', 'tile:red': '#c47d6c', 'tile:pool': '#cfe6e6', 'tile:cellar': '#c7c1ae', 'tile:floor': '#8f8c84', 'wood:blue': '#2f659a', 'wood:red': '#a83a2e', 'hull:blue': '#2f659a', 'hull:cream': '#e6d6b0',
  'plaster:red': '#c98a78', 'paving:roof': '#a59b8c', enamel: '#e9e6db',
  snow: '#eef4fa', 'snow:path': '#dfe7ef', 'snow:block': '#e2edf6', 'snow:tunnel': '#d3e4f2', frozen: '#a9d6e8', 'frozen:blue': '#79bfe0', 'stone:rock': '#7f8791', 'stone:coal': '#33343a',
  skin: '#c9d0d4', 'skin:wing': '#d6dbdd', 'skin:cowling': '#8f999f', 'skin:fin': '#c8392e', alloy: '#9aa7ae', 'alloy:floor': '#7f8a90', 'alloy:cream': '#e6dcc2', 'alloy:dark': '#3b4046', seat: '#2f7f86', 'seat:leather': '#7a4a2c', 'velvet:aisle': '#9c3b38',
  'paving:mint': '#a9d3bd', 'paving:coral': '#e2a18a', 'plaster:coral': '#e27661', 'tile:coral': '#e58a74', 'timber:mint': '#7cc4a9', 'wood:mint': '#8fd0b7', 'wood:coral': '#dd6b56', 'canvas:mint': '#7fccb1', 'canvas:coral': '#e8654d', 'sand:wet': '#c4a56b',
  'timber:tar': '#5b3f2e', 'canvas:orange': '#ef7f2d', 'canvas:net': '#a08a5a', 'wood:bar': '#7d4526', 'wood:crate': '#c49358', 'leaf:fir': '#2f6a4d', 'iron:stove': '#2e2d30', 'iron:box': '#c79a2f',
  card: '#b58a5a', 'card:grove': '#3f7a45', 'card:nib': '#2f9a4a', 'card:wash': '#c3271f', 'card:frost': '#8fd0dc', 'card:match': '#e0a93a', 'enamel:white': '#e9e6db', 'enamel:red': '#b32a20', 'glass:jam': '#8d1526', cork: '#c0935a', paper: '#e6e0d0',
};
const FLOORS = ['lower', 'ground', 'upper', 'roof'];     // From the bottom up. What stands around the map is 'around'.

const lin = (hex) => new THREE.Color(hex);
const screen = (hex) => new THREE.Vector3(...[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255));  // As it stands on the screen.

// Soft corners and a little life in every block: darker towards the foot, and no two quite the same.
function shade(geometry, piece, colour, under = '#d8bf9c') {
  const p = geometry.attributes.position, n = geometry.attributes.normal, c = new Float32Array(p.count * 3), ceiling = lin(under);
  const seed = Math.abs(Math.sin(piece.at[0] * 12.9 + piece.at[2] * 78.2 + piece.at[1] * 37.7) * 43758.5) % 1;
  const tone = piece.part === 'step' ? 1 : 0.94 + seed * 0.12;
  const wide = piece.size[0] * piece.size[2] > 4 && !piece.seeThrough;
  for (let i = 0; i < p.count; i++) {
    const up = p.getY(i) / Math.max(piece.size[1], 0.01);
    const k = tone * (piece.size[1] > 1.2 ? 0.86 + 0.14 * Math.min(1, up * 1.6) : 1);
    const from = wide && n.getY(i) < -0.9 ? ceiling : colour;       // Pale from below, since no light bounces here.
    c.set([from.r * k, from.g * k, from.b * k], i * 3);
  }
  geometry.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return geometry;
}

function gable(w, h, d, ridge) {
  const [a, b] = ridge === 'x' ? [w, d] : [d, w];
  const v = [[-a / 2, 0, -b / 2], [a / 2, 0, -b / 2], [a / 2, 0, b / 2], [-a / 2, 0, b / 2], [-a / 2, h, 0], [a / 2, h, 0]];
  const faces = [[3, 2, 5], [3, 5, 4], [1, 0, 4], [1, 4, 5], [0, 3, 4], [2, 1, 5], [0, 1, 2], [0, 2, 3]];
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(faces.flat().flatMap((i) => v[i]), 3));
  if (ridge !== 'x') g.rotateY(Math.PI / 2);
  g.computeVertexNormals();
  return g;
}

function shapeOf(p) {
  const [w, h, d] = p.size;
  if (p.shape === 'gable') return gable(w, h, d, p.ridge);
  if (p.shape === 'pyramid') return new THREE.ConeGeometry(Math.SQRT1_2, 1, 4, 1).rotateY(Math.PI / 4).scale(w, h, d).translate(0, h / 2, 0).toNonIndexed();
  if (p.look === 'leaf' && p.shape === 'cylinder') return new THREE.IcosahedronGeometry(0.5, 3).scale(w, h, d).translate(0, h / 2, 0);
  if (p.shape === 'cylinder') return new THREE.CylinderGeometry(0.5, 0.5, 1, 28).scale(w, h, d).translate(0, h / 2, 0).toNonIndexed();
  return new THREE.BoxGeometry(w, h, d).translate(0, h / 2, 0).toNonIndexed();
}

// One mesh for each floor and kind of surface, so a whole map is a few dozen draws.
function merge(list) {
  const total = list.reduce((n, g) => n + g.attributes.position.count, 0);
  const out = new THREE.BufferGeometry();
  for (const name of ['position', 'normal', 'color']) {
    const a = new Float32Array(total * 3);
    let at = 0;
    for (const g of list) { a.set(g.attributes[name].array, at); at += g.attributes[name].array.length; }
    out.setAttribute(name, new THREE.BufferAttribute(a, 3));
  }
  return out;
}

// `sea` is the height of the water around the map, or null where there is only a street far below. `colours` can give
// a map its own sky, from the horizon up, and `land` the height and the colour of what lies around it.
function sky(scene, sea, { colours = ['#e3cca8', '#80a8d6', '#4d7abd'], land: [level, soil] = [-9, '#b9a88e'] } = {}) {
  const dome = new THREE.Mesh(new THREE.SphereGeometry(400, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, uniforms: { low: { value: screen(colours[0]) }, middle: { value: screen(colours[1]) }, high: { value: screen(colours[2]) } },
    vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec3 d; uniform vec3 low, middle, high; void main(){ float h = normalize(d).y;
      vec3 c = mix(low, middle, smoothstep(0.0, 0.35, h)); c = mix(c, high, smoothstep(0.3, 1.0, h));
      gl_FragColor = vec4(h < 0.0 ? low : c, 1.0); }`,
  }));
  scene.add(dome);
  const land = new THREE.Mesh(new THREE.PlaneGeometry(800, 800).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial(sea !== null ? { color: '#7fa3a8', roughness: 0.35 } : { color: soil, roughness: 1 }));
  land.position.set(0, sea ?? level, 0);
  scene.add(land);
}

// Uneven ground: a grid of heights. Triangles are cut the same way as in the game.
export function corners(g, i, j) {
  const [a, b, d, e] = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([u, v]) => [g.at[0] + (i + u) * g.cell, g.at[1] + g.heights[j + v][i + u], g.at[2] + (j + v) * g.cell]);
  return Math.abs(a[1] - e[1]) <= Math.abs(b[1] - d[1]) ? [[a, d, e], [a, e, b]] : [[a, d, b], [b, d, e]];
}

function terrain(g, [low, high], add) {
  const looks = Object.fromEntries(g.materials.map((m) => [m.letter, lin(COLOURS[m.look] || COLOURS[m.look.split(':')[0]] || '#cccccc')]));
  const parts = {};
  g.cover.forEach((row, j) => [...row].forEach((letter, i) => {
    if (letter === ' ') return;
    const square = corners(g, i, j), y = Math.min(...square.flat().map((p) => p[1]));      // A wall goes with the level at its foot.
    for (const t of square) {
      const floor = g.floor || (y < low ? 'lower' : y < high ? 'ground' : 'upper'), c = looks[letter];
      const part = (parts[floor] ||= { position: [], color: [] });
      for (const k of g.ceiling ? [0, 2, 1] : [0, 1, 2]) { part.position.push(...t[k]); part.color.push(c.r, c.g, c.b); }
    }
  }));
  for (const [floor, part] of Object.entries(parts)) {
    const geometry = new THREE.BufferGeometry();
    for (const k in part) geometry.setAttribute(k, new THREE.Float32BufferAttribute(part[k], 3));
    geometry.computeVertexNormals();
    const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, side: THREE.FrontSide, shadowSide: THREE.DoubleSide }));
    mesh.castShadow = mesh.receiveShadow = true;
    add(floor, mesh);
  }
}

export async function build(map, propsUrl, { sea = null } = {}) {
  const scene = new THREE.Scene();
  const air = scene.fog = new THREE.Fog(map.open.colours?.[0] || '#e3cdac', 120, 420), wet = new THREE.Fog('#3f9fb0', 0, 16);
  const under = (is) => { scene.fog = is ? wet : air; };
  sky(scene, sea, map.open);
  const floors = {};
  for (const f of [...FLOORS, 'around']) scene.add((floors[f] = new THREE.Group()));

  const sun = new THREE.DirectionalLight(map.open.sun || '#ffe0c5', 3.6);
  const heading = THREE.MathUtils.degToRad(map.sunHeading), high = THREE.MathUtils.degToRad(36);
  const from = new THREE.Vector3(Math.sin(heading) * Math.cos(high), Math.sin(high), -Math.cos(heading) * Math.cos(high));
  sun.position.copy(from).multiplyScalar(70);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.03;
  const reach = 33;
  Object.assign(sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 5, far: 150 });
  scene.add(sun, new THREE.HemisphereLight('#a9bbe0', map.open.bounce || '#c9a27c', map.open.fill || 1.55));

  const piles = new Map();
  for (const p of [...map.solids, ...map.drawn]) {
    const thin = p.seeThrough && (p.part === 'rail' || p.part === 'pane');
    const key = `${p.floor}|${thin ? 'rail' : p.look === 'leaf' ? 'leaf' : p.look === 'water' ? 'water' : 'block'}`;
    const g = shapeOf(p);
    const plain = p.shape === 'gable' || p.shape === 'pyramid' ? (g.computeVertexNormals(), g) : g;
    shade(plain, p, lin(COLOURS[p.look] || COLOURS[p.look.split(':')[0]] || '#cccccc'), map.open.under);
    const q = p.turn ? new THREE.Quaternion(...p.turn) : new THREE.Quaternion();
    plain.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(...p.at), q, new THREE.Vector3(1, 1, 1)));
    if (!piles.has(key)) piles.set(key, []);
    piles.get(key).push(plain);
  }
  for (const [key, list] of piles) {
    const [floor, kind] = key.split('|');
    const material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: kind === 'water' ? 0.12 : 0.86, side: kind === 'leaf' ? THREE.DoubleSide : THREE.FrontSide,
      transparent: kind === 'rail' || kind === 'leaf', opacity: kind === 'rail' ? 0.45 : kind === 'leaf' ? 0.92 : 1 });
    const mesh = new THREE.Mesh(merge(list), material);
    mesh.castShadow = kind !== 'rail';
    mesh.receiveShadow = true;
    floors[floor].add(mesh);
  }

  // Water deep enough to swim in, given as boxes that may overlap. Only its surface shows, each piece of it once.
  const waters = map.waters || [], edges = (i) => [...new Set(waters.flatMap(({ lo, hi }) => [lo[i], hi[i]]))].sort((a, b) => a - b), xs = edges(0), zs = edges(2);
  const wetLook = new THREE.MeshStandardMaterial({ color: '#2f9fb4', roughness: 0.08, transparent: true, opacity: 0.5, side: THREE.DoubleSide, depthWrite: false });
  for (let i = 1; i < xs.length; i++)
    for (let j = 1; j < zs.length; j++) {
      const x = (xs[i - 1] + xs[i]) / 2, z = (zs[j - 1] + zs[j]) / 2, w = waters.find(({ lo, hi }) => x > lo[0] && x < hi[0] && z > lo[2] && z < hi[2]);
      if (!w) continue;
      const top = new THREE.Mesh(new THREE.PlaneGeometry(xs[i] - xs[i - 1], zs[j] - zs[j - 1]).rotateX(-Math.PI / 2), wetLook);
      top.position.set(x, w.hi[1], z);
      floors.ground.add(top);
    }
  for (const g of map.grounds || []) terrain(g, map.open.heights || [-1.6, 3], (floor, mesh) => floors[floor].add(mesh));

  // The loose objects of one real round, set down by the game's own rules.
  const gltf = await new GLTFLoader().parseAsync(Uint8Array.from(atob((await (await fetch(propsUrl)).json()).glb), (c) => c.charCodeAt(0)).buffer, '');
  const models = {};
  gltf.scene.traverse((o) => { if (o.isMesh) models[o.name] = o; });
  const kinds = new Map();
  const [ground, upper] = map.open.heights || [-1.6, 3];           // Where one level ends and the next begins.
  const floorAt = (y) => (y < ground ? 'lower' : y < upper ? 'ground' : 'upper');
  for (const [id, x, y, z, a, b, c, d] of map.objects) {
    const key = `${floorAt(y)}|${id}`;
    if (!kinds.has(key)) kinds.set(key, []);
    kinds.get(key).push(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion(a, b, c, d), new THREE.Vector3(1, 1, 1)));
  }
  for (const [key, places] of kinds) {
    const [floor, id] = key.split('|');
    if (!models[id]) continue;
    const many = new THREE.InstancedMesh(models[id].geometry, models[id].material, places.length);
    places.forEach((m, i) => many.setMatrixAt(i, m));
    many.castShadow = many.receiveShadow = true;
    many.userData.loose = true;
    floors[floor].add(many);
  }

  const route = new THREE.Group();
  scene.add(route);
  return { scene, floors, sun, route, under };
}

export function drawRoute(world, path) {
  world.route.clear();
  if (!path) return null;
  const pts = path.map((p) => new THREE.Vector3(p[0], p[1] + 0.35, p[2]));
  const thin = pts.filter((p, i) => i === 0 || i === pts.length - 1 || i % 3 === 0 || Math.abs(p.y - pts[i - 1].y) > 0.5);
  const curve = new THREE.CatmullRomCurve3(thin, false, 'centripetal', 0.5);
  const tube = (r, colour, on) => {
    const m = new THREE.Mesh(new THREE.TubeGeometry(curve, Math.min(900, thin.length * 8), r, 8), new THREE.MeshBasicMaterial({ color: colour, depthTest: on, transparent: !on, opacity: on ? 1 : 0.35, fog: false }));
    m.renderOrder = on ? 3 : 4;
    world.route.add(m);
  };
  tube(0.13, '#ffc23c', true);
  tube(0.13, '#ffc23c', false);
  const runner = new THREE.Mesh(new THREE.SphereGeometry(0.42, 24, 16), new THREE.MeshBasicMaterial({ color: '#22a699', depthTest: false, transparent: true, fog: false }));
  runner.renderOrder = 6;
  world.route.add(runner);
  return { curve, runner };
}

export { THREE, FLOORS };
