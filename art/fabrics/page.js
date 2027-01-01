// Shows the fabrics on a Hunter on a web page, as the game draws them. After loading a model:
//
//   import { dress } from './fabrics/page.js'
//   await dress(THREE, gltf, './fabrics/fabrics.jpg')   // a copy of content/fabrics/fabrics.jpg
//
// Unpack the model with art/characters/tools/web.py, which keeps the picture that says where each fabric is exact.
const SIZE = 512
let squares = null

async function load(THREE, url) {
  const image = await createImageBitmap(await (await fetch(url)).blob(), { colorSpaceConversion: 'none' })
  const canvas = new OffscreenCanvas(SIZE, image.height), c = canvas.getContext('2d', { willReadFrequently: true })
  c.drawImage(image, 0, 0)
  const t = new THREE.DataArrayTexture(new Uint8Array(c.getImageData(0, 0, SIZE, image.height).data.buffer), SIZE, SIZE, image.height / SIZE)
  Object.assign(t, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, anisotropy: 8, needsUpdate: true })
  return t
}

const LOOK_UP = /* glsl */ `
  uniform sampler2D fabricMap; uniform highp sampler2DArray fabricSquares;
  // xy how steep the threads are on the sheet, z how light they are. See art/fabrics/sheet.py.
  vec3 threads(vec2 uv) {
    vec2 dx = dFdx(uv), dy = dFdy(uv);
    vec3 q = floor(textureLod(fabricMap, uv, 0.).xyz * 255. + .5);
    float kind = floor(q.x / 8.);
    if (kind < 1.) return vec3(0., 0., 1.);
    float turn = q.y * 6.2831853 / 256., strong = (q.x - kind * 8.) / 7.;
    mat2 r = mat2(cos(turn), sin(turn), -sin(turn), cos(turn)), to = r * (q.z * .5);
    vec3 s = textureGrad(fabricSquares, vec3(to * uv, kind - 1.), to * dx, to * dy).xyz * 2. - 1.;
    return vec3(r * s.xy * strong, 1. + s.z * strong);
  }`

export async function dress(THREE, gltf, url = './fabrics/fabrics.jpg') {
  const materials = new Set()
  gltf.scene.traverse(o => o.isMesh && materials.add(o.material))
  for (const m of materials) {
    const use = m.userData.fabric
    if (!use) continue
    squares ??= load(THREE, url)
    const where = await gltf.parser.getDependency('texture', use.index), all = await squares
    Object.assign(where, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false, colorSpace: THREE.NoColorSpace, needsUpdate: true })
    const before = m.onBeforeCompile
    m.onBeforeCompile = (shader, renderer) => {
      before?.call(m, shader, renderer)
      shader.uniforms.fabricMap = { value: where }
      shader.uniforms.fabricSquares = { value: all }
      const bump = THREE.ShaderChunk.normal_fragment_maps.replaceAll('mapN.xy *= normalScale;', 'mapN.xy *= normalScale; mapN.xy -= fabricHere.xy * mapN.z;')
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\n' + LOOK_UP)
        .replace('#include <map_fragment>', '#include <map_fragment>\nvec3 fabricHere = threads(vMapUv); diffuseColor.rgb *= fabricHere.z;')
        .replace('#include <normal_fragment_maps>', bump)
    }
    m.customProgramCacheKey = () => 'fabric'
    m.needsUpdate = true
  }
}
