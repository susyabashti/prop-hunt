// Finish compositor. Paints a weapon's texture set in one pass: base material per zone, then the
// finish on top, then wear. The same maths moves to Metal in the game.
import * as THREE from 'three';
import { ZONES } from './data.js';

const KIND = { steel: 0, wood: 1, polymer: 2, leather: 3, brass: 4, dark: 5, coat: 6, rubber: 7, paint: 8 };
const FAMILY = { stock: 0, mural: 1, candy: 2, pearl: 3, patina: 4, engraved: 5, hydro: 6 };

const vert = /* glsl */`
in vec3 position; in vec3 normal; in vec2 uv; in float zone;
uniform vec3 uOrigin;
out vec3 vP; out vec3 vN; out vec2 vUv; flat out int vZ;
void main() {
  // back to weapon space in millimetres: x along the barrel, y up, z towards the ejection side
  vP = vec3(position.z, position.y, -position.x) * 1000.0 - uOrigin;
  vN = vec3(normal.z, normal.y, -normal.x);
  vUv = uv; vZ = int(zone + .5);
  gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}`;

export const FINISH_GLSL = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D;
in vec3 vP; in vec3 vN; in vec2 vUv; flat in int vZ;
layout(location = 0) out vec4 oColor;   // rgb base colour, a: how much the colour shifts with angle
layout(location = 1) out vec4 oSurf;    // occlusion, roughness, metal, clear coat
layout(location = 2) out vec4 oNormal;  // rgb tangent normal, a: clear coat roughness
uniform sampler2D uMask, uArt;
uniform int uKind[7]; uniform vec3 uTint[7]; uniform float uCover[7];
uniform int uFamily, uVariant;
uniform vec3 uC[4];
uniform float uWear, uSeed, uMuzzle, uTail, uHalf, uTile, uTexel;
uniform vec4 uArtMap;  // width in mm, x offset, y offset, mirror text
uniform bool uRound;

float hash(vec3 p) { p = fract(p * .3183099 + vec3(.71, .113, .419)); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
vec2 hash2(vec2 p) { return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453); }
float noise(vec3 x) {
  vec3 i = floor(x), f = fract(x); f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = .5, s = 0.; for (int i = 0; i < 5; i++) { s += a * noise(p); p = p * 2.03 + 11.7; a *= .5; } return s; }
float dent(vec3 p) {  // distance to the nearest hammer blow, 0 at its centre
  vec3 i = floor(p), f = fract(p); float d = 1.;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) {
    vec3 g = vec3(x, y, z); vec3 o = vec3(hash(i + g), hash(i + g + 7.3), hash(i + g + 3.9)) * .7 + .15; d = min(d, length(g + o - f)); }
  return d;
}
// Wrap the weapon like a sheet: flat on the sides, carried over the top and under the belly.
vec2 sheet(vec3 p, vec3 n) { float o = smoothstep(.35, .8, abs(n.y)) * sign(n.y) * max(0., uHalf - abs(p.z)); return vec2(p.x, p.y + o); }
vec2 artUv(vec3 p, vec3 n) {
  vec2 q = sheet(p, n) - uArtMap.yz; if (uArtMap.w > .5 && p.z < 0.) q.x = -q.x;
  return vec2(q.x / uArtMap.x + .5, q.y / (uArtMap.x * .5) + .5);
}
float scratches(vec2 p, float amount) {
  float s = 0.;
  for (int k = 0; k < 4; k++) {
    float a = 1.1 + float(k) * .83; vec2 q = mat2(cos(a), -sin(a), sin(a), cos(a)) * p + float(k) * 37.;
    vec2 cell = vec2(q.x / 34., q.y / 4.2), id = floor(cell); vec2 h = hash2(id + float(k) * 9.1); vec2 f = fract(cell);
    float on = step(1. - amount * .5, h.x);
    float len = smoothstep(0., .25, f.x - h.y * .4) * smoothstep(0., .25, .95 - h.x * .3 - f.x);
    s = max(s, on * len * smoothstep(.075, .0, abs(f.y - .5 - (f.x - .5) * (h.y - .5) * .5)));
  }
  return s;
}

struct Surf { vec3 col; float rough, metal, coat, coatRough, shift; };

// ---- base materials: colour response and a height in millimetres
float woodRings(vec3 p) { if (vZ == 3) p = p.yxz; vec3 q = p * vec3(.010, .062, .075); q.yz += .95 * vec2(fbm(p * vec3(.009, .024, .024)), fbm(p * vec3(.011, .026, .026) + 9.)); return q.y * 2.4 + q.z * 1.3 + 1.6 * fbm(p * vec3(.006, .02, .02)); }
float baseHeight(int k, vec3 p) {
  if (k == 1) { float r = abs(fract(woodRings(p)) - .5) * 2.; return .10 * smoothstep(.1, .9, r) + .10 * noise(p * vec3(.05, 1.6, 1.6)); }
  if (k == 0) return .012 * noise(p * vec3(.03, 3.2, 3.2));
  if (k == 2) return .035 * noise(p * 1.7);
  if (k == 3) return -.16 * smoothstep(.55, .1, dent(p * .42)) + .02 * noise(p * 1.4);
  if (k == 7) return .03 * noise(p * 1.2);
  if (k == 6) return .010 * noise(p * 1.8);
  if (k == 8) return .02 * noise(p * vec3(.25, .9, .9));
  return 0.;
}
Surf baseSurf(int k, vec3 tint, vec3 p, float crease, float edge) {
  Surf s; s.shift = 0.; s.coat = 0.; s.coatRough = .3; s.col = tint; float n = fbm(p * .045);
  if (k == 0) { s.metal = 1.; s.rough = .30 + .10 * noise(p * vec3(.03, 2.4, 2.4)) + .06 * (n - .5); s.col *= .94 + .12 * n; }
  else if (k == 1) { float r = abs(fract(woodRings(p)) - .5) * 2.; s.metal = 0.; s.rough = .52 - .1 * r; s.col *= mix(.62, 1.16, smoothstep(.05, .85, r)) * (.86 + .3 * n) * (.9 + .2 * noise(p * vec3(.05, 1.6, 1.6)));
    s.col = mix(s.col, s.col * vec3(1.25, 1.12, .92), edge * .45); s.coat = .35; s.coatRough = .32; }
  else if (k == 2) { s.metal = 0.; s.rough = .52 + .08 * noise(p * 1.7); s.col *= .92 + .16 * n; }
  else if (k == 3) { s.metal = 0.; s.rough = .5; float d = smoothstep(.55, .1, dent(p * .42)); s.col *= mix(1.08, .72, d) * (.84 + .32 * n); s.col = mix(s.col, s.col * vec3(1.55, 1.4, 1.25), edge * .6); }
  else if (k == 4) { s.metal = 1.; s.rough = .20 + .10 * n; s.col *= mix(vec3(.45, .34, .30), vec3(1.), smoothstep(.15, .85, crease)); }
  else if (k == 5) { s.metal = .3; s.rough = .65; }
  else if (k == 6) { s.metal = .55; s.rough = .42 + .05 * noise(p * 1.8); s.col *= .92 + .16 * n; }
  else if (k == 7) { s.metal = 0.; s.rough = .42; s.col *= .92 + .16 * n; }
  else { s.metal = 0.; s.rough = .46; s.coat = .6; s.coatRough = .16; s.col *= .93 + .14 * n; }
  return s;
}

// ---- the finish itself
vec3 heat(float t) {  // oxide colours on case-hardened steel
  vec3 a = vec3(.80, .74, .60), b = vec3(.80, .47, .15), c = vec3(.42, .11, .30), d = vec3(.06, .16, .72), e = vec3(.16, .46, .92), f = vec3(.62, .70, .74);
  if (t < .18) return mix(a, b, t / .18); if (t < .36) return mix(b, c, (t - .18) / .18); if (t < .5) return mix(c, d, (t - .36) / .14);
  if (t < .72) return mix(d, e, (t - .5) / .22); return mix(e, f, (t - .72) / .28);
}
float swirl(vec3 p) { vec3 q = p * .016 + uSeed * 3.17; vec3 w = vec3(fbm(q), fbm(q + 5.2), fbm(q + 9.7)); vec3 r = vec3(fbm(q + 2.6 * w), fbm(q + 2.6 * w + 3.1), 0.); return fbm(q * 1.2 + 2.9 * r); }
float ripple(vec3 p) { vec3 q = p * vec3(.02, .03, .03) + uSeed * 2.3; float f = fbm(q) * 9. + p.y * .16 + 1.5 * fbm(q * 3.); return abs(fract(f) - .5) * 2.; }
float tileDome(vec2 uv) { vec2 f = abs(fract(uv * vec2(16., 8.)) - .5) * 2.; float m = max(f.x, f.y); return 1. - smoothstep(.86, .965, m); }

float finishHeight(vec3 p, vec3 n) {
  if (uFamily == 1) { if (uTile > .5) { vec2 u = artUv(p, n); vec2 id = floor(u * vec2(16., 8.)); vec2 h = hash2(id) - .5, f = fract(u * vec2(16., 8.)) - .5; return .42 * tileDome(u) + dot(h, f) * .16; }
    return .022 * noise(p * vec3(.22, .8, .8)); }
  if (uFamily == 2) return .020 * noise(p * vec3(.03, 3.0, 3.0));
  if (uFamily == 3) return .010 * noise(p * 1.3);
  if (uFamily == 4) { if (uVariant == 1) { float d = dent(p * .105 + uSeed); return .55 * smoothstep(0., .62, d); } if (uVariant == 2) return .05 * smoothstep(.35, .65, ripple(p)); return .008 * noise(p * 2.); }
  if (uFamily == 5) { float a = textureLod(uArt, artUv(p, n), 0.).r; return -.32 * a + .012 * noise(p * vec3(.03, 3.2, 3.2)); }
  return .03 * noise(p * 1.6);
}
Surf finishSurf(vec3 p, vec3 n, float crease, float edge) {
  Surf s; s.shift = 0.; s.coat = 0.; s.coatRough = .1; vec3 art = texture(uArt, artUv(p, n)).rgb;
  if (uFamily == 1) {
    s.col = art; s.metal = 0.; s.rough = .42 + .08 * noise(p * vec3(.22, .8, .8)); s.coat = 1.; s.coatRough = .09;
    s.col *= .93 + .14 * fbm(p * vec3(.05, .2, .2));
    if (uTile > .5) { vec2 u = artUv(p, n); float d = tileDome(u); vec2 h = hash2(floor(u * vec2(16., 8.))); s.col *= .88 + .22 * h.x; s.col = mix(vec3(.62, .54, .42), s.col, d); s.coat = d; s.rough = mix(.85, .22, d); s.coatRough = .05; }
  } else if (uFamily == 2) {
    float t = clamp((p.x - uTail) / max(1., uMuzzle - uTail), 0., 1.) * 3.; vec3 c = t < 1. ? mix(uC[0], uC[1], t) : t < 2. ? mix(uC[1], uC[2], t - 1.) : mix(uC[2], uC[3], t - 2.);
    s.col = c * (.9 + .2 * noise(p * vec3(.03, 3., 3.))); s.metal = 1.; s.rough = .24 + .08 * noise(p * vec3(.03, 2.4, 2.4)); s.coat = 1.; s.coatRough = .04; s.shift = 1.;
  } else if (uFamily == 3) { s.col = uC[0]; s.metal = .72; s.rough = .30 + .05 * noise(p * 1.3); s.coat = 1.; s.coatRough = .05; s.shift = 1.; }
  else if (uFamily == 4) {
    if (uVariant == 0) { float t = clamp((swirl(p) - .27) * 2.35, 0., 1.); s.col = heat(t) * (.9 + .2 * fbm(p * .3)); s.metal = 1.; s.rough = .24 + .10 * fbm(p * .12); s.coat = .5; s.coatRough = .12; }
    else if (uVariant == 1) { float d = dent(p * .105 + uSeed); float g = smoothstep(.44, .66, fbm(p * .028 + uSeed * 1.7) + .34 * (1. - crease) + .16 * smoothstep(.4, .8, d) - .10);
      vec3 cu = vec3(.86, .40, .19) * mix(1.1, .62, smoothstep(.25, .7, d)); vec3 ve = mix(vec3(.12, .42, .34), vec3(.36, .68, .56), fbm(p * .35));
      s.col = mix(cu, ve, g); s.metal = 1. - .95 * g; s.rough = mix(.26, .72, g); s.coat = .15 * (1. - g); s.coatRough = .2; }
    else { float r = ripple(p), m = smoothstep(.35, .65, r); s.col = mix(vec3(.16, .17, .20), vec3(.80, .81, .84), m); s.metal = 1.; s.rough = mix(.46, .20, m); s.coat = .3; s.coatRough = .1; }
  } else if (uFamily == 5) {
    float a = smoothstep(.35, .65, art.r); float ring = smoothstep(.08, .4, art.r) * (1. - a);
    Surf b = baseSurf(0, uC[0], p, crease, edge); s = b; s.rough = b.rough - .08; s.col = mix(s.col, uC[1], a); s.col *= 1. - .55 * ring; s.rough = mix(s.rough, .20, a); s.metal = 1.; s.coat = .35; s.coatRough = .08;
  } else { s.col = art; s.metal = 0.; s.rough = .62 + .08 * noise(p * 1.6); s.coat = 0.; s.coatRough = .5; }
  return s;
}

void main() {
  vec3 p = vP, n = normalize(vN); vec3 mk = texture(uMask, vUv).rgb; float ao = mk.r, edge = mk.g, crease = mk.b;
  int k = uKind[vZ]; float cover = uFamily == 0 ? 0. : uCover[vZ];
  float w = uWear < .15 ? uWear / .15 * .32 : .32 + .68 * pow((uWear - .15) / .85, .72);
  vec2 sh = sheet(p, n) + vec2(0., p.z * .35);

  Surf base = baseSurf(k, uTint[vZ], p, crease, edge), s = base;
  if (cover > .5) s = finishSurf(p, n, crease, edge);

  // --- wear: chips start on rounded edges, then spread
  bool bare = (cover < .5 && (k == 0 || k == 4 || k == 5)) || (cover > .5 && uFamily == 4) || (cover > .5 && uFamily == 5);
  bool soft = cover < .5 && (k == 1 || k == 3 || k == 7 || k == 2);
  float grain = .62 * (fbm(p * .085 + 4.) - .47) + .42 * (fbm(p * .42) - .47);
  float thr = mix(1.12, .20, pow(w, .75));
  float chip = smoothstep(thr, thr + .05, pow(edge, .72) * 1.15 + grain) * smoothstep(.02, .10, w) * smoothstep(.04, .2, edge);
  float patch_ = cover < .5 ? 0. : smoothstep(.70, .73, fbm(p * vec3(.035, .06, .06) + 21.) + .22 * max(0., w - .55)) * smoothstep(.55, .95, w);
  chip = max(chip, patch_);
  float scr = scratches(sh, .10 + w * .55) * smoothstep(.06, .34, w);
  float dirt = (1. - smoothstep(.25, .95, crease)) * smoothstep(.12, .8, w);
  float soot = smoothstep(uMuzzle - 190., uMuzzle - 8., p.x) * smoothstep(.45, 1., w) * (.55 + .6 * fbm(p * .06)) * (uRound ? 1. : 0.);

  // sun fade
  float lum = dot(s.col, vec3(.3, .6, .1)); float fade = smoothstep(.35, 1., w) * (.24 + .16 * n.y) * (bare || soft ? .3 : 1.);
  s.col = mix(s.col, mix(vec3(lum), vec3(.80, .70, .56), .35) * 1.05, fade); s.shift *= 1. - fade * .6;
  s.coat *= 1. - .75 * smoothstep(.3, 1., w); s.coatRough += .38 * smoothstep(.12, .9, w); s.rough = mix(s.rough, min(1., s.rough + .16), smoothstep(.3, 1., w));

  // what shows underneath
  Surf under; under.shift = 0.; under.coat = 0.; under.coatRough = .4;
  bool woody = vZ == 1 && (uKind[1] == 1 || uRound == false && uKind[1] == 1);
  if (cover > .5 && vZ == 1 && uFamily != 2) { under.col = woody ? vec3(.62, .40, .22) * (.8 + .4 * noise(p * vec3(.05, 1.2, 1.2))) : vec3(.20, .19, .20); under.metal = 0.; under.rough = .7; }
  else { under.col = vec3(.60, .60, .62) * (.85 + .25 * noise(p * vec3(.05, 2.6, 2.6))); under.metal = 1.; under.rough = .34; }
  if (soft) { under.col = base.col * (k == 1 ? vec3(1.75, 1.55, 1.3) : vec3(1.7)); under.metal = 0.; under.rough = k == 1 ? .72 : .34; }
  if (bare) { under.col = mix(s.col * 1.25, vec3(.66, .64, .62), .55); under.rough = .22; }
  float hit = bare ? max(smoothstep(.1, .8, edge) * smoothstep(.05, .8, w) * .7, scr * .35) : max(chip, scr * (soft ? .4 : .85));
  s.col = mix(s.col, under.col, hit); s.metal = mix(s.metal, under.metal, hit); s.rough = mix(s.rough, under.rough, hit); s.coat *= 1. - hit; s.shift *= 1. - hit;
  // handling shine, then warm tarnish, dirt and soot
  if (soft) s.rough = mix(s.rough, s.rough * .72, edge * smoothstep(.05, .3, w));
  if (s.metal > .5) s.col = mix(s.col, s.col * vec3(.86, .66, .44), .55 * smoothstep(.2, .8, w) * (1. - crease * .7) * fbm(p * .05 + 2.));
  s.col = mix(s.col, vec3(.10, .07, .05), dirt * .72); s.rough = mix(s.rough, .85, dirt * .7); s.metal *= 1. - dirt * .6; s.coat *= 1. - dirt;
  s.col = mix(s.col, vec3(.025, .022, .022), clamp(soot, 0., .88)); s.rough = mix(s.rough, .8, clamp(soot, 0., .8)); s.coat *= 1. - clamp(soot, 0., 1.);

  // --- relief, from a height field one texel to either side
  vec3 px = dFdx(p), py = dFdy(p); vec2 g; vec3 q;
  #define HGT(P) (cover > .5 ? finishHeight(P, n) : baseHeight(k, P))
  float h0 = HGT(p); q = p + px; float h1 = HGT(q); q = p + py; float h2 = HGT(q);
  float lx = max(length(px), 1e-4), ly = max(length(py), 1e-4);
  g = vec2((h1 - h0) / lx, (h2 - h0) / ly) * (1. - chip * .85);
  g += vec2(dFdx(chip), dFdy(chip)) * vec2(-.05 / lx, -.05 / ly) * (bare ? 0. : 1.);
  g = clamp(g, -1.2, 1.2);
  vec3 nt = normalize(vec3(-g, 1.));

  oColor = vec4(max(s.col, vec3(0.)), clamp(s.shift, 0., 1.));
  oSurf = vec4(ao, clamp(s.rough, .06, 1.), clamp(s.metal, 0., 1.), clamp(s.coat, 0., 1.));
  oNormal = vec4(nt * .5 + .5, clamp(s.coatRough, .04, 1.));
}`;

const lin = h => new THREE.Color(h);
const LEAF = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); LEAF.needsUpdate = true;

export class Compositor {
  constructor(renderer) {
    this.r = renderer; this.cam = new THREE.Camera(); this.scene = new THREE.Scene();
    this.u = { uMask: { value: LEAF }, uArt: { value: LEAF }, uKind: { value: new Int32Array(7) }, uTint: { value: ZONES.map(() => new THREE.Color()) }, uCover: { value: new Float32Array(7) },
      uFamily: { value: 0 }, uVariant: { value: 0 }, uC: { value: [0, 1, 2, 3].map(() => new THREE.Color()) }, uWear: { value: 0 }, uSeed: { value: 0 }, uMuzzle: { value: 0 }, uTail: { value: 0 },
      uHalf: { value: 20 }, uTile: { value: 0 }, uTexel: { value: 0 }, uArtMap: { value: new THREE.Vector4() }, uRound: { value: true }, uOrigin: { value: new THREE.Vector3() } };
    this.mat = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: 'precision highp float;' + vert, fragmentShader: FINISH_GLSL, uniforms: this.u, side: THREE.DoubleSide, depthTest: false, depthWrite: false, blending: THREE.NoBlending });
    // fills the gaps between texture islands from their nearest edge, so no seams show when far away
    this.pad = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, blending: THREE.NoBlending, uniforms: { a: { value: null }, b: { value: null }, c: { value: null } },
      vertexShader: 'precision highp float; in vec3 position; void main() { gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `precision highp float; precision highp sampler2D; uniform sampler2D a, b, c; layout(location = 0) out vec4 A; layout(location = 1) out vec4 B; layout(location = 2) out vec4 C;
      void main() { ivec2 p = ivec2(gl_FragCoord.xy), q = p, m = textureSize(c, 0) - 1; if (texelFetch(c, p, 0).b < .1) { bool hit = false;
        for (int r = 1; r <= 6 && !hit; r++) for (int i = 0; i < 8 && !hit; i++) { ivec2 d = ivec2(i < 3 ? 1 : i < 6 ? -1 : 0, i % 3 - 1); if (i > 5) d = ivec2(0, i == 6 ? 1 : -1); ivec2 t = clamp(p + d * r, ivec2(0), m); if (texelFetch(c, t, 0).b > .1) { q = t; hit = true; } } }
        A = texelFetch(a, q, 0); B = texelFetch(b, q, 0); C = texelFetch(c, q, 0); if (C.b < .1) { A = vec4(.2, .2, .2, 0.); B = vec4(1., .5, 0., 0.); C = vec4(.5, .5, 1., .3); } }` });
    this.quad = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)), this.pad); this.quad.frustumCulled = false;
    this.quadScene = new THREE.Scene(); this.quadScene.add(this.quad); this.raw = new Map();
  }
  scratch(size) {
    if (!this.raw.has(size)) { const t = new THREE.WebGLRenderTarget(size, size, { count: 3, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); t.textures[0].colorSpace = THREE.SRGBColorSpace; this.raw.set(size, t); }
    return this.raw.get(size);
  }
  target(size) {
    const t = new THREE.WebGLRenderTarget(size, size, { count: 3, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, anisotropy: 8, type: THREE.UnsignedByteType });
    t.textures[0].colorSpace = THREE.SRGBColorSpace; return t;
  }
  // weapon: loaded model, finish: entry of FINISHES or null, wear: 0..1, seed: any number
  paint(target, weapon, finish, wear = 0, seed = 1) {
    const u = this.u, d = weapon.def, stock = d.stock, z = finish?.zones || {};
    ZONES.forEach((name, i) => {
      const [kind, tint] = z[name] || stock[name]; u.uKind.value[i] = KIND[kind]; u.uTint.value[i].set(tint);
      u.uCover.value[i] = finish && (finish.cover.includes(name) || (d.whole && name === 'furniture' && finish.family !== 'engraved')) ? 1 : 0;
    });
    u.uFamily.value = FAMILY[finish ? finish.family : 'stock']; u.uVariant.value = finish?.variant || 0;
    (finish?.colors || []).forEach((c, i) => u.uC.value[i].set(c));
    u.uArt.value = finish?.art ? weapon.art(finish.art) : LEAF; u.uMask.value = weapon.mask;
    u.uWear.value = wear; u.uSeed.value = seed; u.uMuzzle.value = weapon.max.x; u.uTail.value = weapon.min.x; u.uHalf.value = weapon.half; u.uTile.value = finish?.tile || 0;
    const f = finish?.focus, aw = f ? d.focus.h * f.w : d.art.w * (finish?.artScale || 1);
    u.uArtMap.value.set(aw, f ? d.focus.x - (f.u - .5) * aw : d.art.x, f ? d.focus.y - (f.v - .5) * aw * .5 : d.art.y, finish?.flipText ? 1 : 0);
    u.uRound.value = !['karambit', 'mallet'].includes(d.id); u.uOrigin.value.copy(weapon.origin);
    const r = this.r, raw = this.scratch(target.width), old = r.getRenderTarget(), ac = r.autoClear, sc0 = r.getScissorTest(); r.autoClear = false; r.setScissorTest(false);
    r.setRenderTarget(raw); r.setClearColor(0, 0); r.clear(); this.scene.children.length = 0; for (const m of weapon.uvMeshes(this.mat)) this.scene.add(m); r.render(this.scene, this.cam);
    ['a', 'b', 'c'].forEach((k, i) => this.pad.uniforms[k].value = raw.textures[i]); r.setRenderTarget(target); r.render(this.quadScene, this.cam);
    r.setRenderTarget(old); r.autoClear = ac; r.setScissorTest(sc0);
  }
}

// The material the weapon is drawn with: standard PBR plus colour that shifts with viewing angle.
export function weaponMaterial() {
  const m = new THREE.MeshPhysicalMaterial({ roughness: 1, metalness: 1, clearcoat: 1, clearcoatRoughness: 1, aoMapIntensity: 1, normalScale: new THREE.Vector2(1, 1) });
  m.userData.u = { uShiftMode: { value: 0 }, uShiftC: { value: [0, 1, 2, 3].map(() => new THREE.Color()) } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, m.userData.u);
    s.fragmentShader = s.fragmentShader.replace('varying vec3 vViewPosition;', `varying vec3 vViewPosition; uniform int uShiftMode; uniform vec3 uShiftC[4];
      vec3 ramp4(float t) { t = clamp(t, 0., 1.) * 3.; return t < 1. ? mix(uShiftC[0], uShiftC[1], t) : t < 2. ? mix(uShiftC[1], uShiftC[2], t - 1.) : mix(uShiftC[2], uShiftC[3], t - 2.); }`)
      .replace('#include <clearcoat_normal_fragment_begin>', `#include <clearcoat_normal_fragment_begin>
      { float fx = diffuseColor.a; float nv = clamp(dot(nonPerturbedNormal, normalize(vViewPosition)), 0., 1.);
        if (uShiftMode == 1) diffuseColor.rgb = mix(diffuseColor.rgb, pow(max(diffuseColor.rgb, vec3(1e-4)), vec3(mix(.60, 2.3, pow(1. - nv, 1.4)))), fx);
        if (uShiftMode == 2) diffuseColor.rgb = mix(diffuseColor.rgb, ramp4(pow(1. - nv, .72) * 1.45 + .12 * nonPerturbedNormal.y - 1.5 * vViewPosition.x / vViewPosition.z + .16), fx); diffuseColor.a = 1.; }`)
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
      material.clearcoat = texture2D(roughnessMap, vRoughnessMapUv).a; material.clearcoatRoughness = clamp(texture2D(normalMap, vNormalMapUv).a, .05, 1.);`);
  };
  m.apply = (target, finish) => {
    m.map = target.textures[0]; m.aoMap = m.roughnessMap = m.metalnessMap = target.textures[1]; m.normalMap = target.textures[2];
    m.userData.u.uShiftMode.value = finish?.family === 'candy' ? 1 : finish?.family === 'pearl' ? 2 : 0;
    (finish?.colors || []).forEach((c, i) => m.userData.u.uShiftC.value[i].set(c)); m.needsUpdate = m.version === 0;
  };
  return m;
}
