// The yard where the effects play: the approved materials, props and light, and the same way of drawing smoke,
// bloom and the final picture as the game has.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { SHARED, SPRITE_CODE, GRASS_CODE, billow, flashes, lightOf, pieceShapes, pieces, spritesFor } from './engine.js';

export { THREE };
const FROM_GAME = 0.3;       // The game's light values are this much larger than those three.js expects.
const HEADING = 140;         // Where the sun is, in degrees.
export const WALL = -1.9;    // The wall behind everything.
export const PUDDLE = { x: 4.6, z: 0.1, r: 1.05 };
export const LAWN = { x: -4.4, z: 0.1, w: 2.9, d: 1.5 };
export const DECK = { x: 0.95, z: 0, w: 1.5, d: 1.7, h: 0.09 };
const LAYERS = 6;            // Of bloom.

const textures = new THREE.TextureLoader();
function surface(name, repeat, more = {}) {
  const load = (kind, colour) => {
    const t = textures.load(`textures/${name}_${kind}.webp`);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(...repeat);
    t.anisotropy = 8;
    if (colour) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  const orm = load('ORM');
  return new THREE.MeshStandardMaterial({ map: load('BaseColor', true), normalMap: load('Normal'), roughnessMap: orm, metalnessMap: orm, metalness: 1, roughness: 1, ...more });
}
const solid = (geometry, material, x, y, z) => {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  return m;
};

const FULL_SCREEN = 'out vec2 uv0; void main() { uv0 = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0; gl_Position = vec4(uv0 * 2.0 - 1.0, 0.0, 1.0); }';
const pass = (fragmentShader, uniforms) => new THREE.RawShaderMaterial({
  glslVersion: THREE.GLSL3, vertexShader: `precision highp float;\n${FULL_SCREEN}`, uniforms, depthTest: false, depthWrite: false,
  fragmentShader: `precision highp float;\nin vec2 uv0; layout(location = 0) out vec4 o;\n${fragmentShader}`,
});

const SPRITE_VERTEX = `precision highp float;
${SHARED}
${SPRITE_CODE}
in vec2 corner;
in vec4 s0, s1, s2, s3, s4;
uniform mat4 viewProjection;
uniform vec3 eye, cameraRight, cameraUp, cameraForward, toSun, sun, above, below;
uniform vec4 flashAt[4], flashLight[4];
out vec2 p;
out float away;
flat out vec4 v0, v1, v2, v3, v4;
flat out vec3 l0, l1, l2, l3, l4, l5, l6;
void main() {
  GpuSprite s = GpuSprite(s0, s1, s2, s3, s4);
  SpriteFrame f = sprite_frame(s, eye, cameraRight, cameraUp);
  p = corner;
  vec3 at = s0.xyz + f.right * (corner.x * f.half_size.x) + f.up * (corner.y * f.half_size.y);
  away = dot(at - eye, cameraForward);
  gl_Position = viewProjection * vec4(at, 1.0);
  v0 = s0; v1 = s1; v2 = s2; v3 = s3; v4 = s4;
  mat3 turn = transpose(mat3(f.right, f.up, f.front));
  l0 = turn * toSun; l1 = sun; l2 = turn * vec3(0.0, 1.0, 0.0); l3 = above; l4 = below;
  vec3 way = vec3(0.0), light = vec3(0.0);
  for (int i = 0; i < 4; ++i) {
    vec3 d = flashAt[i].xyz - s0.xyz;
    float d2 = dot(d, d), far2 = flashAt[i].w * flashAt[i].w;
    if (d2 >= far2) continue;
    float window = 1.0 - (d2 / far2) * (d2 / far2);
    vec3 one = flashLight[i].rgb * (window * window / (d2 + 0.02));
    way += d / sqrt(max(d2, 1e-6)) * dot(one, vec3(0.33));
    light += one;
  }
  l5 = turn * (dot(way, way) > 1e-12 ? normalize(way) : vec3(0.0, 1.0, 0.0));
  l6 = light / 3.14159265;
}`;
const SPRITE_FRAGMENT = `precision highp float;
precision highp sampler2D;
${SHARED}
${SPRITE_CODE}
uniform sampler2D depthMap, billowMap;
uniform vec2 screen, planes;
in vec2 p;
in float away;
flat in vec4 v0, v1, v2, v3, v4;
flat in vec3 l0, l1, l2, l3, l4, l5, l6;
layout(location = 0) out vec4 o;
void main() {
  GpuSprite s = GpuSprite(v0, v1, v2, v3, v4);
  int kind = int(v4.x);
  float z = texture(depthMap, gl_FragCoord.xy / screen).r;
  float behind = planes.x * planes.y / (planes.y - z * (planes.y - planes.x));
  float gap = behind - away + sprite_bulge(kind, p, v0.w);
  if (gap < (sprite_lies_flat(kind) ? -0.012 - 0.004 * away : 0.0)) discard;
  vec4 b = texture(billowMap, billow_place(kind, p, v4.z, v4.y));
  b.xy = b.xy * 2.0 - 1.0;
  o = shade_sprite(p, b, s, length(fwidth(p)) * 0.7, SpriteLight(l0, l1, l2, l3, l4, l5, l6)) * sprite_fade(kind, v0.w, gap, away);
}`;

export class Stage {
  constructor(canvas) {
    const gl = this.gl = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFSoftShadowMap;
    gl.info.autoReset = false;
    this.camera = new THREE.PerspectiveCamera(36, 1, 0.05, 120);
    this.scene = new THREE.Scene();
    this.sun = new THREE.DirectionalLight('#fff', 3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    Object.assign(this.sun.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 1, far: 30 });
    this.sun.shadow.bias = -0.0002;
    this.sun.shadow.normalBias = 0.02;
    this.sun.shadow.radius = 4;
    this.scene.add(this.sun, this.sun.target);
    this.lamps = Array.from({ length: 4 }, () => new THREE.PointLight('#fff', 0, 5, 2));
    this.scene.add(...this.lamps);
    this.pmrem = new THREE.PMREMGenerator(gl);
    this.pushes = Array.from({ length: 16 }, () => new THREE.Vector4());
    this.seconds = { value: 0 };
    this.build();
    this.makePieces();
    this.makePasses();
    this.phase(1);
  }

  build() {
    const s = this.scene;
    const stone = surface('Cobblestone', [14, 14]);
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(34, 34).rotateX(-Math.PI / 2), stone);
    this.floor.receiveShadow = true;
    s.add(this.floor);
    const plaster = surface('Plaster', [3.2, 0.8], { color: '#f6e3c4' }), beam = surface('WoodPlank', [6, 0.12]);
    s.add(solid(new THREE.BoxGeometry(16, 3.4, 0.3), plaster, 0, 1.7, WALL - 0.15));
    s.add(solid(new THREE.BoxGeometry(16, 0.34, 0.12), surface('Cobblestone', [8, 0.17], { color: '#d8cdbd' }), 0, 0.17, WALL - 0.02));
    s.add(solid(new THREE.BoxGeometry(16.3, 0.16, 0.5), beam, 0, 3.46, WALL - 0.1));
    const tiles = surface('Terracotta', [1, 1]), tile = new THREE.CylinderGeometry(0.13, 0.16, 0.62, 14, 1, false, 0, Math.PI);
    const roof = new THREE.InstancedMesh(tile, tiles, 56), m = new THREE.Matrix4();
    for (let i = 0; i < 56; i++) roof.setMatrixAt(i, m.makeRotationFromEuler(new THREE.Euler(1.15, 0, 0)).setPosition(-7.9 + i * 0.287, 3.62 + 0.012 * Math.sin(i * 7.3), WALL - 0.02));
    roof.castShadow = roof.receiveShadow = true;
    s.add(roof);

    // Water, a wooden deck and grass, each used by one of the effects.
    const round = new THREE.Shape();
    for (let i = 0; i <= 64; i++) {
      const a = (i / 64) * Math.PI * 2, r = PUDDLE.r * (1 + 0.10 * Math.sin(a * 2 + 1) + 0.05 * Math.sin(a * 5));
      round[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r * 1.25, Math.sin(a) * r * 0.8);
    }
    this.water = new THREE.Mesh(new THREE.ShapeGeometry(round, 24).rotateX(-Math.PI / 2), new THREE.MeshPhysicalMaterial({ color: '#4c6468', roughness: 0.03, metalness: 0, transparent: true, opacity: 0.72, envMapIntensity: 1.5 }));
    this.water.position.set(PUDDLE.x, 0.006, PUDDLE.z);
    this.water.receiveShadow = true;
    s.add(this.water);
    const deck = surface('WoodPlank', [1.1, 1.2]);
    this.deck = solid(new THREE.BoxGeometry(DECK.w, DECK.h, DECK.d), deck, DECK.x, DECK.h / 2, DECK.z);
    s.add(this.deck);
    s.add(this.lawn());

    // Samples of what bullets can hit.
    this.samples = new THREE.Group();
    const frame = surface('WoodPlank', [0.5, 0.5], { color: '#a98a72' });
    const kinds = [['Stone', surface('Cobblestone', [0.35, 0.35])], ['Wood', surface('WoodPlank', [0.5, 0.5])], ['Metal', surface('IronForged', [0.6, 0.6], { color: '#c4c0bd' })],
      ['Clay', surface('Terracotta', [0.6, 0.6])], ['Glass', new THREE.MeshPhysicalMaterial({ color: '#9cc7bd', roughness: 0.05, envMapIntensity: 1.6 })], ['Plaster', surface('Plaster', [0.4, 0.4], { color: '#fbeedb' })]];
    kinds.forEach(([, material], i) => {
      const x = (i % 3 - 1) * 0.86, y = i < 3 ? 1.62 : 0.78;
      this.samples.add(solid(new THREE.BoxGeometry(0.80, 0.80, 0.05), frame, x, y, WALL + 0.03), solid(new THREE.BoxGeometry(0.70, 0.70, 0.05), material, x, y, WALL + 0.05));
    });
    this.samples.visible = false;
    s.add(this.samples);
  }

  lawn() {
    const bends = 4, count = 1500, at = [], colour = [], index = [], normal = [];
    let seed = 7;
    const random = (a, b) => { seed = (seed * 16807) % 2147483647; return a + (b - a) * (seed / 2147483647); };
    const root = new THREE.Color('#4f6a26'), tip = new THREE.Color('#a9b75a'), c = new THREE.Color();
    for (let i = 0; i < count; i++) {
      const x = LAWN.x + random(-1, 1) * LAWN.w / 2, z = LAWN.z + random(-1, 1) * LAWN.d / 2, h = random(0.16, 0.34), wide = random(0.006, 0.011);
      const turn = random(0, 6.283), lean = random(0.02, 0.09), first = at.length / 3, warm = random(0.8, 1.15);
      for (let b = 0; b <= bends; b++) {
        const t = b / bends, w = wide * (1 - t * t * 0.9);
        for (const side of [-1, 1]) {
          at.push(x + Math.cos(turn) * w * side + Math.sin(turn) * lean * t * t, h * t, z + Math.sin(turn) * w * side - Math.cos(turn) * lean * t * t);
          normal.push(Math.sin(turn) * 0.35, 0.9, -Math.cos(turn) * 0.35);
          c.lerpColors(root, tip, t).multiplyScalar(warm);
          colour.push(c.r, c.g, c.b);
        }
        if (b) { const k = first + b * 2; index.push(k - 2, k - 1, k, k, k - 1, k + 1); }
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(colour, 3));
    g.setIndex(index);
    const bend = (material) => {
      material.onBeforeCompile = (shader) => {
        Object.assign(shader.uniforms, { pushes: { value: this.pushes }, grassTime: this.seconds });
        shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>\n${SHARED}\n${GRASS_CODE}\nuniform vec4 pushes[16]; uniform float grassTime;`)
          .replace('#include <begin_vertex>', `#include <begin_vertex>
            vec2 lean = grass_breeze(transformed, transformed.y, grassTime);
            for (int i = 0; i < 16; ++i) lean += grass_push(position, position.y, pushes[i]);
            transformed += grass_lean(position.y, lean.x, lean.y);`);
      };
      return material;
    };
    const mesh = new THREE.Mesh(g, bend(new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.7 })));
    mesh.customDepthMaterial = bend(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }));
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }

  makePieces() {
    const { points, indices, meshes, materials } = pieceShapes;
    this.pieceGeometry = meshes.map(([first, count, base, size]) => {
      const g = new THREE.BufferGeometry(), all = new THREE.InterleavedBuffer(points.subarray(base * 6, (base + size) * 6), 6);
      g.setAttribute('position', new THREE.InterleavedBufferAttribute(all, 3, 0));
      g.setAttribute('normal', new THREE.InterleavedBufferAttribute(all, 3, 3));
      g.setIndex(new THREE.BufferAttribute(indices.slice(first, first + count), 1));
      return g;
    });
    this.pieceMaterial = materials.map(([r, g, b, metal, rough, coat, er, eg, eb, alpha]) => new THREE.MeshPhysicalMaterial({
      color: new THREE.Color(r, g, b), metalness: metal, roughness: rough, clearcoat: coat, emissive: new THREE.Color(er, eg, eb).multiplyScalar(FROM_GAME), side: THREE.DoubleSide,
      ...(alpha < 1 ? { transparent: true, opacity: alpha } : {}),
    }));
    this.piecePool = Array.from({ length: 280 }, () => {
      const m = new THREE.Mesh(this.pieceGeometry[0], this.pieceMaterial[0]);
      m.castShadow = m.receiveShadow = true;
      m.matrixAutoUpdate = m.visible = false;
      m.frustumCulled = false;
      this.scene.add(m);
      return m;
    });
  }

  makePasses() {
    const g = this.spriteGeometry = new THREE.InstancedBufferGeometry();
    g.setAttribute('corner', new THREE.Float32BufferAttribute([-1, -1, 1, -1, -1, 1, 1, 1], 2));
    g.setIndex([0, 1, 2, 2, 1, 3]);
    this.spriteData = new THREE.InstancedInterleavedBuffer(new Float32Array(1024 * 20), 20).setUsage(THREE.DynamicDrawUsage);
    for (let i = 0; i < 5; i++) g.setAttribute(`s${i}`, new THREE.InterleavedBufferAttribute(this.spriteData, 4, i * 4));
    const picture = new THREE.DataTexture(billow.data, billow.size, billow.size, THREE.RGBAFormat);
    picture.wrapS = picture.wrapT = THREE.RepeatWrapping;
    picture.magFilter = THREE.LinearFilter;
    picture.minFilter = THREE.LinearMipmapLinearFilter;
    picture.generateMipmaps = true;
    picture.needsUpdate = true;
    const vec = () => ({ value: new THREE.Vector3() });
    this.spriteMaterial = new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: SPRITE_VERTEX, fragmentShader: SPRITE_FRAGMENT, depthTest: false, depthWrite: false, side: THREE.DoubleSide, transparent: true,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquation: THREE.AddEquation,
      uniforms: {
        viewProjection: { value: new THREE.Matrix4() }, eye: vec(), cameraRight: vec(), cameraUp: vec(), cameraForward: vec(), toSun: vec(), sun: vec(), above: vec(), below: vec(),
        flashAt: { value: Array.from({ length: 4 }, () => new THREE.Vector4()) }, flashLight: { value: Array.from({ length: 4 }, () => new THREE.Vector4()) },
        depthMap: { value: null }, billowMap: { value: picture }, screen: { value: new THREE.Vector2() }, planes: { value: new THREE.Vector2(this.camera.near, this.camera.far) },
      },
    });
    this.spriteMesh = new THREE.Mesh(g, this.spriteMaterial);
    this.spriteMesh.frustumCulled = false;
    this.spriteScene = new THREE.Scene();
    this.spriteScene.add(this.spriteMesh);

    this.quadCamera = new THREE.Camera();
    this.quad = new THREE.Mesh(new THREE.BufferGeometry(), null);
    this.quad.geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(9), 3));
    this.quad.frustumCulled = false;
    const t = () => ({ value: null }), v2 = () => ({ value: new THREE.Vector2() });
    this.join = pass('uniform sampler2D a, b; void main() { vec4 s = texture(b, uv0); o = vec4(texture(a, uv0).rgb * (1.0 - s.a) + s.rgb * 0.3, 1.0); }', { a: t(), b: t() });
    this.shrink = pass(`uniform sampler2D a; uniform vec2 texel; uniform bool first;
      void main() {
        vec3 sum = vec3(0.0); float weights = 0.0;
        vec2 spots[5] = vec2[5](vec2(0.0), vec2(-1.0), vec2(1.0, -1.0), vec2(-1.0, 1.0), vec2(1.0));
        for (int i = 0; i < 5; ++i) {
          vec3 c = texture(a, uv0 + spots[i] * texel).rgb;
          float w = i == 0 ? 0.5 : 0.125;
          if (first) w /= 1.0 + dot(c, vec3(0.2126, 0.7152, 0.0722)) / 0.3 * 0.25;
          sum += c * w; weights += w;
        }
        o = vec4(sum / weights, 1.0);
      }`, { a: t(), texel: v2(), first: { value: false } });
    this.grow = pass(`uniform sampler2D small, large; uniform vec2 texel;
      vec3 at(vec2 d) { return texture(small, uv0 + d * texel).rgb; }
      void main() {
        vec3 c = at(vec2(0.0)) * 4.0 + (at(vec2(1.0, 0.0)) + at(vec2(-1.0, 0.0)) + at(vec2(0.0, 1.0)) + at(vec2(0.0, -1.0))) * 2.0
          + at(vec2(1.0)) + at(vec2(-1.0)) + at(vec2(1.0, -1.0)) + at(vec2(-1.0, 1.0));
        o = vec4(mix(texture(large, uv0).rgb, c / 16.0, 0.62), 1.0);
      }`, { small: t(), large: t(), texel: v2() });
    this.final = pass(`uniform sampler2D a, b; uniform float bloom;
      vec3 aces(vec3 c) {
        vec3 v = vec3(dot(vec3(0.59719, 0.35458, 0.04823), c), dot(vec3(0.07600, 0.90834, 0.01566), c), dot(vec3(0.02840, 0.13383, 0.83777), c));
        v = (v * (v + 0.0245786) - 0.000090537) / (v * (v * 0.983729 + 0.4329510) + 0.238081);
        return clamp(vec3(dot(vec3(1.60475, -0.53108, -0.07367), v), dot(vec3(-0.10208, 1.10813, -0.00605), v), dot(vec3(-0.00327, -0.07276, 1.07602), v)), 0.0, 1.0);
      }
      void main() {
        vec3 c = aces(mix(texture(a, uv0).rgb, texture(b, uv0).rgb, bloom) / 0.6);
        c = mix(1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, c * 12.92, vec3(lessThanEqual(c, vec3(0.0031308))));
        o = vec4(c + (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0, 1.0);
      }`, { a: t(), b: t(), bloom: { value: 0.055 } });
  }

  resize(width, height, ratio) {
    this.gl.setPixelRatio(ratio);
    this.gl.setSize(width, height, false);
    const w = Math.max(1, Math.floor(width * ratio)), h = Math.max(1, Math.floor(height * ratio));
    this.targets?.forEach((t) => t.dispose());
    const make = (w, h, more = {}) => new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false, ...more });
    this.solid = make(w, h, { depthBuffer: true, samples: 4, depthTexture: new THREE.DepthTexture(w, h, THREE.UnsignedIntType) });
    this.smoke = make(w, h);
    this.joined = make(w, h);
    this.down = [];
    this.up = [];
    for (let i = 0, x = w, y = h; i < LAYERS; i++) {
      x = Math.max(1, x >> 1), y = Math.max(1, y >> 1);
      this.down.push(make(x, y));
      this.up.push(make(x, y));
    }
    this.targets = [this.solid, this.smoke, this.joined, ...this.down, ...this.up];
    this.spriteMaterial.uniforms.screen.value.set(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // 0 for hiding, 1 for the hunt, 2 for the final frenzy.
  phase(which) {
    const l = this.light = lightOf(which, HEADING), u = this.spriteMaterial.uniforms;
    const v = (a) => new THREE.Vector3(...a);
    const dir = v(l.toSun), sun = v(l.sun), above = v(l.zenith).add(v(l.horizon)).multiplyScalar(0.5);
    const floor = new THREE.Vector3(0.42, 0.34, 0.26);
    const below = sun.clone().multiplyScalar(dir.y / Math.PI).add(above).multiply(floor).multiplyScalar(0.7);
    u.toSun.value.copy(dir); u.sun.value.copy(sun); u.above.value.copy(above); u.below.value.copy(below);
    this.final.uniforms.bloom.value = l.bloom;
    const most = Math.max(...l.sun);
    this.sun.color.setRGB(...l.sun.map((c) => c / most));
    this.sun.intensity = most * FROM_GAME;
    this.toSun = dir;
    const sky = new THREE.Scene(), part = (a, k) => ({ value: v(a).multiplyScalar(FROM_GAME * k) });
    sky.add(new THREE.Mesh(new THREE.SphereGeometry(50, 48, 32), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false,
      uniforms: { zenith: part(l.zenith, 1), horizon: part(l.horizon, 1), ground: { value: below.clone().multiplyScalar(FROM_GAME) }, toSun: { value: dir }, sunColour: part(l.sun, 0.35) },
      vertexShader: 'varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `varying vec3 d; uniform vec3 zenith, horizon, ground, toSun, sunColour;
        void main() {
          vec3 n = normalize(d);
          vec3 c = n.y < 0.0 ? mix(horizon * 0.6, ground, smoothstep(0.0, 0.2, -n.y)) : mix(horizon, zenith, smoothstep(0.0, 0.7, n.y));
          gl_FragColor = vec4(c + sunColour * (0.06 * pow(max(dot(n, toSun), 0.0), 8.0) + pow(max(dot(n, toSun), 0.0), 180.0)), 1.0);
        }`,
    })));
    this.scene.environment?.dispose();
    this.scene.environment = this.pmrem.fromScene(sky, 0.01, 0.1, 100).texture;
    const haze = new THREE.Color(...['x', 'y', 'z'].map((k) => (above[k] * 0.7 + below[k] * 0.3) * FROM_GAME * 1.4));
    this.scene.background = haze;
    this.scene.fog = new THREE.Fog(haze, 8, 26);
  }

  // Shadows are sharpest when they only cover what is on show.
  focus(x, z) {
    this.sun.target.position.set(x, 0.6, z);
    this.sun.position.copy(this.sun.target.position).addScaledVector(this.toSun, 12);
  }

  look(target, yaw, pitch, distance) {
    const c = this.camera, y = THREE.MathUtils.degToRad(yaw), p = THREE.MathUtils.degToRad(pitch);
    const fit = Math.max(1, 1.25 / c.aspect);  // Step back on a narrow screen.
    c.position.set(Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)).multiplyScalar(distance * fit).add(target);
    c.position.y = Math.max(c.position.y, 0.08);
    c.lookAt(target);
  }

  draw() {
    const { gl, camera, scene } = this;
    camera.updateMatrixWorld();
    const p = pieces(), l = flashes(), u = this.spriteMaterial.uniforms;
    this.piecePool.forEach((m, i) => {
      if (!(m.visible = i < p.count)) return;
      const at = i * 18;
      m.geometry = this.pieceGeometry[p.data[at]];
      m.material = this.pieceMaterial[p.data[at + 1]];
      m.matrix.fromArray(p.data, at + 2);
      m.matrixWorldNeedsUpdate = true;
    });
    for (let i = 0; i < 4; i++) {
      const lamp = this.lamps[i], on = i < l.count, at = i * 8;
      u.flashAt.value[i].set(0, 0, 0, 0);
      lamp.intensity = 0;
      if (!on) continue;
      const [x, y, z, reach, r, g, b] = l.data.subarray(at, at + 8), most = Math.max(r, g, b, 1e-6);
      u.flashAt.value[i].set(x, y, z, reach);
      u.flashLight.value[i].set(r, g, b, 0);
      lamp.position.set(x, y, z);
      lamp.distance = reach;
      lamp.color.setRGB(r / most, g / most, b / most);
      lamp.intensity = most * FROM_GAME;
    }
    gl.setRenderTarget(this.solid);
    gl.render(scene, camera);

    const vp = u.viewProjection.value.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const s = spritesFor(vp.elements, camera.projectionMatrix.elements);
    this.spriteData.array.set(s.data);
    this.spriteData.needsUpdate = true;
    this.spriteGeometry.instanceCount = s.count;
    const e = camera.matrixWorld.elements;
    u.eye.value.copy(camera.position);
    u.cameraRight.value.set(e[0], e[1], e[2]);
    u.cameraUp.value.set(e[4], e[5], e[6]);
    u.cameraForward.value.set(-e[8], -e[9], -e[10]);
    u.depthMap.value = this.solid.depthTexture;
    gl.setRenderTarget(this.smoke);
    gl.setClearColor(0, 0);
    gl.clear();
    if (s.count) gl.render(this.spriteScene, camera);

    const run = (material, target, values) => {
      for (const [k, v] of Object.entries(values)) material.uniforms[k].value = v;
      this.quad.material = material;
      gl.setRenderTarget(target);
      gl.render(this.quad, this.quadCamera);
    };
    const texel = (t) => new THREE.Vector2(1 / t.width, 1 / t.height);
    run(this.join, this.joined, { a: this.solid.texture, b: this.smoke.texture });
    let from = this.joined;
    this.down.forEach((t, i) => { run(this.shrink, t, { a: from.texture, texel: texel(from), first: i === 0 }); from = t; });
    for (let i = LAYERS - 2; i >= 0; i--) { run(this.grow, this.up[i], { small: from.texture, large: this.down[i].texture, texel: texel(from) }); from = this.up[i]; }
    run(this.final, null, { a: this.joined.texture, b: from.texture });
  }
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const loaded = new Map();
async function model(id) {
  const [text] = await (await fetch(`models/${id}.json`)).json();
  return (await loader.parseAsync(Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer, '')).scene;
}
const once = (id, make) => {
  if (!loaded.has(id)) loaded.set(id, make());
  return loaded.get(id);
};

// The warm rim of something that was just hit, from the same code as the game.
function glows(material, struck) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.struck = struck;
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\n${SHARED}\n${SPRITE_CODE}\nuniform float struck;`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += hit_glow(abs(dot(normal, normalize(vViewPosition))), struck) * 0.3;');
  };
}

export const loadProp = (id) => once(id, async () => {
  const scene = await model(id), struck = { value: 0 }, done = new Set();
  scene.traverse((o) => {
    if (!o.isMesh) return;
    if (o.name === 'collision') { o.visible = false; return; }
    o.castShadow = o.receiveShadow = true;
    const m = o.material;
    if (m.name.startsWith('GlassBottle')) {
      Object.assign(m, { transmission: 0, transparent: true, opacity: 0.55, roughness: 0.05, side: THREE.FrontSide, envMapIntensity: 1.4 });
      o.castShadow = false;
    }
    if (!done.has(m)) done.add(m), glows(m, struck);
  });
  const holder = new THREE.Group();
  holder.add(scene);
  holder.userData.struck = struck;
  return holder;
});

// Bare metal, wood and plastic. The finishes are on their own page.
const STEEL = ['#7d7f88', 1, 0.35], DARK = ['#26242a', 0.6, 0.5], BRASS = ['#d6a24a', 1, 0.3];
const PARTS = {
  mp5: [['#4b4a50', 0.7, 0.45], ['#2f2b30', 0, 0.6], ['#3b3a41', 0.7, 0.45], ['#2f2b30', 0, 0.6], STEEL, DARK, BRASS],
  'm4a1-s': [['#5a5b58', 0.7, 0.45], ['#35312f', 0, 0.6], ['#8e9096', 1, 0.35], ['#35312f', 0, 0.6], ['#3a3b44', 1, 0.35], DARK, BRASS],
  'ak-47': [['#55545b', 0.7, 0.45], ['#b5713a', 0, 0.45], ['#48474e', 0.7, 0.45], ['#8f4c26', 0, 0.45], ['#3a3b44', 1, 0.35], DARK, BRASS],
  'remington-870': [['#4e4d55', 0.7, 0.45], ['#a85f30', 0, 0.45], ['#8e9096', 1, 0.35], ['#7a2a1c', 0, 0.7], STEEL, DARK, BRASS],
  'desert-eagle': [['#c3c5ca', 1, 0.3], ['#2f2b30', 0, 0.6], ['#9a9ca3', 1, 0.35], ['#3a2a26', 0, 0.7], ['#8e9096', 1, 0.35], DARK, BRASS],
};
export const loadWeapon = (id) => once(id, async () => {
  const scene = await model(id), parts = PARTS[id], holder = new THREE.Group();
  const paint = parts.map(([c]) => new THREE.Color(c)), kind = parts.map(([, m, r]) => new THREE.Vector2(m, r));
  const material = new THREE.MeshStandardMaterial({ metalness: 1, roughness: 1 });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, { paint: { value: paint }, kind: { value: kind } });
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute float _zone; flat varying int zone;').replace('#include <begin_vertex>', '#include <begin_vertex>\nzone = int(_zone + 0.5);');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 paint[7]; uniform vec2 kind[7]; flat varying int zone;')
      .replace('#include <map_fragment>', 'diffuseColor.rgb = paint[zone];')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = kind[zone].y;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = kind[zone].x;');
  };
  scene.traverse((o) => { if (o.isMesh) o.material = material, o.castShadow = o.receiveShadow = true; });
  holder.add(scene);
  scene.updateMatrixWorld(true);
  const socket = (name) => scene.getObjectByName(`socket-${name}`)?.getWorldPosition(new THREE.Vector3()) ?? new THREE.Vector3();
  holder.userData = { muzzle: socket('muzzle'), eject: socket('eject'), grip: socket('grip'), sight: socket('sight'), bolt: scene.getObjectByName('bolt') ?? scene.getObjectByName('slide'), pump: scene.getObjectByName('pump') };
  return holder;
});
