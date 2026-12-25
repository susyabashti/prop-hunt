// The approval stage: one warm sun, one cool sky, soft shadows. The same code draws the pictures
// on the cards and the live 3D viewer, so what you approve is what a real-time renderer shows.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

export { THREE };

// From the design system's foundations
export const PHASES = {
  hiding: { sun: '#ffe8d5', elevation: 42, power: 3.0, sky: 1.0 },
  hunt: { sun: '#ffe0c5', elevation: 34, power: 3.4, sky: 0.9 },
  frenzy: { sun: '#ffd5ad', elevation: 18, power: 4.0, sky: 0.75 },
};
const SUN_AZIMUTH = -40;

const SKY = /* glsl */ `
  varying vec3 dir;
  uniform vec3 ground, horizon, middle, zenith, sunDir, sunColor;
  void main() {
    vec3 d = normalize(dir);
    float h = d.y;
    vec3 c = h < 0.0 ? mix(horizon * 0.75, ground, smoothstep(0.0, 0.35, -h))
                     : mix(mix(horizon, middle, smoothstep(0.0, 0.32, h)), zenith, smoothstep(0.25, 1.0, h));
    float s = max(dot(d, sunDir), 0.0);
    c += sunColor * (pow(s, 6.0) * 0.35 + pow(s, 60.0) * 2.0);
    // Sunlit walls and dark doorways around the square, so metal and glaze have something to reflect
    float a = atan(d.x, d.z);
    float wall = smoothstep(0.02, -0.02, h - 0.20 - 0.10 * step(0.0, sin(a * 5.0 + 1.0)) - 0.06 * step(0.3, sin(a * 11.0)));
    float lit = 0.5 + 0.5 * dot(normalize(vec3(-d.x, 0.0, -d.z)), normalize(vec3(sunDir.x, 0.0, sunDir.z)));
    vec3 plaster = vec3(0.80, 0.62, 0.42) * mix(0.40, 1.5, lit * lit);
    float door = step(0.93, sin(a * 9.0 + 0.6)) * step(h, 0.13);
    plaster = mix(plaster, vec3(0.05, 0.05, 0.08), door);
    c = mix(c, plaster, wall * step(0.0, h) * 0.9);
    gl_FragColor = vec4(c, 1.0);
  }`;

function lin(hex) {
  return new THREE.Color(hex);
}

function sunDir(elevation) {
  const e = THREE.MathUtils.degToRad(elevation), a = THREE.MathUtils.degToRad(SUN_AZIMUTH);
  return new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
}

export function makeRenderer(canvas, opts = {}) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: true, ...opts });
  r.toneMapping = THREE.ACESFilmicToneMapping;
  r.toneMappingExposure = 1.0;
  r.shadowMap.enabled = true;
  r.shadowMap.type = THREE.PCFSoftShadowMap;
  return r;
}

export class Stage {
  constructor(renderer, { floor = '#d9b98f', back = '#e9d3b4' } = {}) {
    this.renderer = renderer;
    this.scene = new THREE.Scene();
    this.scene.background = null;
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.02, 200);
    this.sun = new THREE.DirectionalLight('#fff', 3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.bias = -0.0002;
    this.sun.shadow.radius = 5;
    this.scene.add(this.sun, this.sun.target);
    this.floor = new THREE.Mesh(
      new THREE.CircleGeometry(1, 96).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        transparent: true, lights: true, toneMapped: true,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.lights, { tint: { value: lin(floor) }, sky: { value: new THREE.Color() }, sunC: { value: new THREE.Color() }, contact: { value: null }, contactSize: { value: 1 } }]),
        vertexShader: /* glsl */ `
          #include <common>
          #include <shadowmap_pars_vertex>
          varying vec2 q; varying vec3 wp;
          void main() {
            #include <beginnormal_vertex>
            #include <defaultnormal_vertex>
            #include <begin_vertex>
            vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
            #include <shadowmap_vertex>
            q = position.xz; wp = worldPosition.xyz;
            gl_Position = projectionMatrix * viewMatrix * worldPosition;
          }`,
        fragmentShader: /* glsl */ `
          #include <common>
          #include <packing>
          #include <lights_pars_begin>
          #include <shadowmap_pars_fragment>
          #include <shadowmask_pars_fragment>
          uniform vec3 tint, sky, sunC; uniform sampler2D contact; uniform float contactSize; varying vec2 q; varying vec3 wp;
          void main() {
            float m = getShadowMask();
            vec2 k = wp.xz / contactSize + 0.5;
            float ao = all(greaterThan(k, vec2(0.0))) && all(lessThan(k, vec2(1.0))) ? texture2D(contact, k).r : 0.0;
            vec3 c = tint * (sunC * m * (1.0 - 0.35 * ao) + sky * (1.0 - 0.80 * ao));
            gl_FragColor = vec4(c, smoothstep(1.0, 0.15, length(q)));
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
      }));
    this.floor.receiveShadow = true;
    this.scene.add(this.floor);
    this.back = back;
    this.holder = new THREE.Group();
    this.scene.add(this.holder);
    this.pmrem = new THREE.PMREMGenerator(renderer);
    this.envs = {};
    this.phase('hunt');
  }

  phase(name) {
    const p = PHASES[name];
    this.current = name;
    const d = sunDir(p.elevation);
    if (!this.envs[name]) {
      const sky = new THREE.Mesh(new THREE.SphereGeometry(50, 48, 32), new THREE.ShaderMaterial({
        side: THREE.BackSide, depthWrite: false,
        uniforms: {
          ground: { value: lin('#bf9a72').multiplyScalar(0.55) }, horizon: { value: lin('#f3d9b8').multiplyScalar(1.1) },
          middle: { value: lin('#b4bfd2') }, zenith: { value: lin('#7d95bf').multiplyScalar(1.05) },
          sunDir: { value: d.clone() }, sunColor: { value: lin(p.sun) },
        },
        vertexShader: 'varying vec3 dir; void main(){ dir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
        fragmentShader: SKY,
      }));
      const s = new THREE.Scene();
      s.add(sky);
      this.envs[name] = this.pmrem.fromScene(s, 0.01, 0.1, 100).texture;
    }
    this.scene.environment = this.envs[name];
    this.scene.environmentIntensity = p.sky;
    this.sun.color.set(p.sun);
    this.sun.intensity = p.power;
    this.dir = d;
    this.floor.material.uniforms.sunC.value.set(p.sun).multiplyScalar(p.power * d.y / Math.PI);
    this.floor.material.uniforms.sky.value.set('#8ba0d6').multiplyScalar(0.66 * p.sky);
    this.aim();
  }

  // Fit the sun's shadow and the floor to whatever is on the stage
  aim() {
    if (!this.radius) return;
    const r = this.radius;
    this.sun.position.copy(this.centre).addScaledVector(this.dir, r * 6);
    this.sun.target.position.copy(this.centre);
    const c = this.sun.shadow.camera, k = r * 1.5;
    c.left = c.bottom = -k; c.right = c.top = k;
    c.near = r * 0.5; c.far = r * 14;
    c.updateProjectionMatrix();
    this.sun.shadow.normalBias = r * 0.012;
    this.floor.scale.setScalar(r * 7);
  }

  show(object, { extra } = {}) {
    this.holder.clear();
    this.holder.add(object);
    if (extra) this.holder.add(extra);
    const b = new THREE.Box3();
    this.holder.updateMatrixWorld(true);
    this.holder.traverse((o) => { if (o.isMesh && o.name !== 'collision') b.expandByObject(o); });
    this.centre = b.getCenter(new THREE.Vector3());
    this.radius = b.getSize(new THREE.Vector3()).length() / 2;
    this.aim();
    this.ground();
  }

  // Soft darkening where the object meets the floor: draw its height from below, then blur it
  ground() {
    const size = this.radius * 3.2, reach = this.radius * 0.42, N = 256;
    const opt = { type: THREE.HalfFloatType, depthBuffer: true };
    this.rtA ??= new THREE.WebGLRenderTarget(N, N, opt);
    this.rtB ??= new THREE.WebGLRenderTarget(N, N, opt);
    const cam = new THREE.OrthographicCamera(-size / 2, size / 2, size / 2, -size / 2, 0, reach);
    cam.position.set(0, 0, 0);
    cam.up.set(0, 0, 1);
    cam.lookAt(0, 1, 0);
    this.near ??= new THREE.ShaderMaterial({
      side: THREE.DoubleSide,
      vertexShader: 'varying float h; void main(){ vec4 p = projectionMatrix * modelViewMatrix * vec4(position,1.0); h = p.z * 0.5 + 0.5; gl_Position = p; }',
      fragmentShader: 'varying float h; void main(){ gl_FragColor = vec4(vec3(pow(1.0 - clamp(h,0.0,1.0), 2.5)), 1.0); }',
    });
    this.blur ??= new THREE.ShaderMaterial({
      uniforms: { t: { value: null }, d: { value: new THREE.Vector2() } }, depthTest: false,
      vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: `varying vec2 u; uniform sampler2D t; uniform vec2 d;
        void main(){ float s = 0.0, w = 0.0; for (int i = -8; i <= 8; i++) { float g = exp(-float(i * i) / 26.0); s += texture2D(t, u + d * float(i)).r * g; w += g; } gl_FragColor = vec4(vec3(s / w), 1.0); }`,
    });
    this.quad ??= new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.blur);
    const r = this.renderer, clear = r.getClearColor(new THREE.Color()), alpha = r.getClearAlpha();
    const env = this.scene.environment;
    this.floor.visible = false;
    this.scene.overrideMaterial = this.near;
    r.setClearColor(0x000000, 1);
    r.shadowMap.enabled = false;
    r.setRenderTarget(this.rtA);
    r.clear();
    r.render(this.scene, cam);
    this.scene.overrideMaterial = null;
    r.shadowMap.enabled = true;
    this.floor.visible = true;
    const flat = new THREE.Camera();
    for (let i = 0; i < 2; i++) {
      for (const [a, b, x, y] of [[this.rtA, this.rtB, 1, 0], [this.rtB, this.rtA, 0, 1]]) {
        this.blur.uniforms.t.value = a.texture;
        this.blur.uniforms.d.value.set(x, y).multiplyScalar((i + 0.7) / N);
        r.setRenderTarget(b);
        r.render(this.quad, flat);
      }
    }
    r.setRenderTarget(null);
    r.setClearColor(clear, alpha);
    this.scene.environment = env;
    this.floor.material.uniforms.contact.value = this.rtA.texture;
    this.floor.material.uniforms.contactSize.value = size;
  }

  look(yaw, pitch, zoom = 1, aspect = 1) {
    const y = THREE.MathUtils.degToRad(yaw), p = THREE.MathUtils.degToRad(pitch);
    const d = new THREE.Vector3(Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p));
    const f = THREE.MathUtils.degToRad(this.camera.fov) / 2;
    const fit = Math.min(1, aspect);
    this.camera.aspect = aspect;
    this.camera.position.copy(this.centre).addScaledVector(d, this.radius / Math.sin(f) / fit / zoom);
    this.camera.lookAt(this.centre);
    this.camera.near = Math.min(0.02, this.radius * 0.1);
    this.camera.updateProjectionMatrix();
  }

  draw() {
    this.renderer.render(this.scene, this.camera);
  }
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

export async function loadProp(url, onProgress) {
  const g = await new Promise((ok, no) => loader.load(url, ok, onProgress, no));
  g.scene.traverse((o) => {
    if (!o.isMesh) return;
    if (o.name === 'collision') { o.visible = false; return; }
    o.castShadow = o.receiveShadow = true;
    const m = o.material, n = m.name;
    for (const t of [m.map, m.normalMap, m.roughnessMap, m.aoMap]) if (t) t.anisotropy = 8;
    if (m.map) o.userData.baked = true;
    if (n.startsWith('GlassBottle')) {
      Object.assign(m, { transmission: 1, thickness: 0.012, ior: 1.45, roughness: 0.04, clearcoat: 0, envMapIntensity: 1.1, side: THREE.FrontSide });
      m.attenuationColor = m.color.clone(); m.attenuationDistance = 0.05;
      m.color.lerp(new THREE.Color('#fff'), 0.12);
      o.castShadow = false; o.renderOrder = 2;
    }
    if (n.startsWith('Liquid')) {
      m.transmission = 0; m.transparent = false; m.clearcoat = 1; m.roughness = 0.08;
    }
    if (n.startsWith('Glow')) { m.toneMapped = true; o.castShadow = false; }
  });
  return g.scene;
}
