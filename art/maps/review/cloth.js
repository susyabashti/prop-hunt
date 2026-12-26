// Hanging cloth that moves with the very code the game moves it with (game/render/cloth.h, packed next to the model).
import * as THREE from 'three';

const MOST = 16;  // Brushes at a time.
const EVERY = 0.55;  // Metres between two brushes of the same body.
const start = `
#define PH_FN
#define float3 vec3
#define float4 vec4
`;

export class Cloth {
  constructor(code) {
    this.uniforms = {
      seconds: { value: 0 }, breeze: { value: 1 }, shadowsMove: { value: 1 },
      places: { value: Array.from({ length: MOST }, () => new THREE.Vector4()) },
      pushes: { value: Array.from({ length: MOST }, () => new THREE.Vector4()) },
    };
    this.blows = true;
    this.next = 0;
    this.last = new THREE.Vector3(1e6, 0, 0);
    this.code = `${start}${code}
      attribute float _slack;
      uniform float seconds, breeze, shadowsMove;
      uniform vec4 places[${MOST}], pushes[${MOST}];
      vec3 windAt(vec3 at) {
        vec3 w = cloth_breeze(at, seconds) * breeze;
        for (int i = 0; i < ${MOST}; i++) if (pushes[i].w > 0.0) w += cloth_brush(at, places[i], pushes[i]);
        return w;
      }
      #include <common>`;
  }

  // Lets every piece of cloth under `root` move, its shadow as well.
  hang(root) {
    const materials = new Map();
    root.traverse((o) => {
      if (!o.isMesh) return;
      if (!materials.has(o.material)) materials.set(o.material, this.loosen(o.material));
      o.customDepthMaterial = materials.get(o.material);
      o.frustumCulled = false;
    });
  }

  // Changes a material so that what it is on moves. Returns what to draw the shadow with.
  loosen(m) {
    const before = m.onBeforeCompile;
    m.onBeforeCompile = (s, r) => {
      before.call(m, s, r);
      Object.assign(s.uniforms, this.uniforms);
      s.vertexShader = s.vertexShader.replace('#include <common>', this.code)
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
          float lean = cloth_lean(normal, _slack, windAt(position));
          vec3 clothMoved = cloth_moved(normal, _slack, lean), along = cloth_along(normal), across = cross(normal, along);
          objectNormal = cloth_normal(normal, along, across, _slack, lean, cloth_lean(normal, _slack, windAt(position + along * PH_CLOTH_STEP)), cloth_lean(normal, _slack, windAt(position + across * PH_CLOTH_STEP)));`)
        .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed += clothMoved;')
        // Where shadows do not move, cloth is lit as if it hung still. Otherwise it would dip into its own shadow.
        .replace('#include <shadowmap_vertex>', 'worldPosition.xyz -= clothMoved * (1.0 - shadowsMove);\n#include <shadowmap_vertex>');
    };
    m.customProgramCacheKey = () => 'cloth';
    const dark = new THREE.MeshDepthMaterial({ map: m.alphaTest ? m.map : null, alphaTest: m.alphaTest });
    dark.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, this.uniforms);
      s.vertexShader = s.vertexShader.replace('#include <common>', this.code)
        .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed += cloth_moved(normal, _slack, cloth_lean(normal, _slack, windAt(position))) * shadowsMove;');
    };
    dark.customProgramCacheKey = () => 'cloth shadow';
    return dark;
  }

  // Turns the wind on or off. Says which it is now.
  wind() {
    this.blows = !this.blows;
    return this.blows;
  }

  // A body went to `at` and is `tall`. Only one that moves brushes cloth.
  pass(at, speed, tall, wide) {
    if (this.last.distanceTo(at) < EVERY) return;
    const x = at.x - this.last.x, z = at.z - this.last.z, l = Math.hypot(x, z) || 1, hard = Math.min(speed / 5, 1.3) * wide;
    this.last.copy(at);
    if (speed < 0.8 || l > 3) return;
    this.uniforms.places.value[this.next].set(at.x, at.y, at.z, 0);
    this.uniforms.pushes.value[this.next].set(x / l * 0.45 * hard, 0.3 * hard, z / l * 0.45 * hard, tall);
    this.next = (this.next + 1) % MOST;
  }

  step(dt) {
    const u = this.uniforms;
    u.seconds.value += dt;
    u.breeze.value += (this.blows - u.breeze.value) * Math.min(1, dt * 2);
    u.places.value.forEach((p, i) => { p.w += dt; if (p.w > 2.6) u.pushes.value[i].w = 0; });
  }
}
