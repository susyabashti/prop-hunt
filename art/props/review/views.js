// The ways to look at a prop in the viewer, its texture sheets, and the stand-in Hunter.
import * as THREE from 'three';
import { loadProp } from './stage.js';

const clay = new THREE.MeshStandardMaterial({ color: '#cbbfae', roughness: 0.75 });
const wire = new THREE.LineBasicMaterial({ color: '#2b1d16', transparent: true, opacity: 0.55 });
const hull = new THREE.MeshBasicMaterial({ color: '#22a699', transparent: true, opacity: 0.32, depthWrite: false });
const hullLine = new THREE.LineBasicMaterial({ color: '#0d5a54' });

function channel(m, view) {
  const map = view === 'colour' ? m.map : view === 'bumps' ? m.normalMap : m.roughnessMap;
  const plain = view === 'colour' ? m.color : new THREE.Color().setScalar(view === 'rough' ? m.roughness : view === 'metal' ? m.metalness : 0.5);
  if (!map) return new THREE.MeshBasicMaterial({ color: plain, toneMapped: false });
  if (view === 'colour') return new THREE.MeshBasicMaterial({ map, toneMapped: false });
  const pick = { rough: 'vec3(t.g)', metal: 'vec3(t.b)', bumps: 't.rgb' }[view];
  return new THREE.ShaderMaterial({
    uniforms: { map: { value: map } },
    vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec2 u; uniform sampler2D map; void main(){ vec4 t = texture2D(map, u); gl_FragColor = vec4(${pick}, 1.0); }`,
  });
}

export function setView(object, view) {
  const meshes = [];
  object.traverse((o) => { if (o.isMesh) meshes.push(o); });
  for (const o of meshes) {
    o.userData.finished ??= o.material;
    for (const c of [...o.children]) if (c.userData.overlay) o.remove(c);
    if (o.name === 'collision') {
      o.visible = view === 'hit';
      o.castShadow = o.receiveShadow = false;
      if (o.visible) {
        o.material = hull;
        o.renderOrder = 5;
        const e = new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 12), hullLine);
        e.userData.overlay = true;
        o.add(e);
      }
      continue;
    }
    const m = o.userData.finished;
    if (view === 'finished' || view === 'hit') o.material = m;
    else if (view === 'shape') o.material = clay;
    else if (view === 'triangles') {
      o.material = clay;
      const e = new THREE.LineSegments(new THREE.WireframeGeometry(o.geometry), wire);
      e.userData.overlay = true;
      o.add(e);
    } else o.material = (o.userData[view] ??= channel(m, view));
  }
}

export function sheets(object) {
  let m = null;
  object.traverse((o) => { if (o.isMesh && o.name !== 'collision' && o.material.map) m ??= o.material; });
  if (!m) return [];
  return [['Colour', m.map], ['Shine, metal and creases', m.roughnessMap], ['Fine relief', m.normalMap]].filter(([, t]) => t).map(([name, t]) => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 384;
    canvas.getContext('2d').drawImage(t.image, 0, 0, 384, 384);
    return { name, canvas };
  });
}

// A plain figure with the approved Hunter proportions: 1.8 m tall and 3.5 heads high
export function hunterFigure(object) {
  const g = new THREE.Group(), m = new THREE.MeshStandardMaterial({ color: '#8d7f73', roughness: 0.9 });
  const add = (geo, x, y, z = 0, rz = 0) => {
    const o = new THREE.Mesh(geo, m);
    o.position.set(x, y, z);
    o.rotation.z = rz;
    o.castShadow = o.receiveShadow = true;
    g.add(o);
  };
  add(new THREE.SphereGeometry(0.257, 40, 28), 0, 1.543);
  add(new THREE.CapsuleGeometry(0.235, 0.36, 10, 32), 0, 0.95);
  for (const s of [-1, 1]) {
    add(new THREE.CapsuleGeometry(0.115, 0.40, 8, 20), s * 0.125, 0.36);
    add(new THREE.SphereGeometry(0.14, 24, 16).scale(0.95, 0.75, 1.35), s * 0.135, 0.105, 0.05);
    add(new THREE.CapsuleGeometry(0.08, 0.42, 8, 20), s * 0.335, 0.90, 0, s * 0.30);
  }
  const box = new THREE.Box3();
  object.traverse((o) => { if (o.isMesh && o.name !== 'collision') box.expandByObject(o); });
  g.position.set(box.min.x - 0.75, 0, Math.min(0, box.min.z * 0.3));
  return g;
}

// Another model standing next to this one, to compare their sizes
export async function beside(object, url) {
  const other = await loadProp(url), a = new THREE.Box3(), b = new THREE.Box3();
  for (const [o, box] of [[object, a], [other, b]]) o.traverse((m) => { if (m.isMesh && m.name !== 'collision') box.expandByObject(m, true); });
  other.position.x = a.min.x - 0.06 - b.max.x;
  return other;
}
