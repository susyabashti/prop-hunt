"""A small writer for binary glTF files: quantized meshes, named nodes, skins and clips."""
import json
import struct

import numpy as np

FLOAT, SHORT, USHORT, UINT, UBYTE = 5126, 5122, 5123, 5125, 5121


class Glb:
    def __init__(self):
        self.blobs, self.views, self.accs, self.meshes, self.nodes = [], [], [], [], []
        self.skins, self.clips, self.materials, self.size = [], [], [], 0
        self.images = []

    def push(self, arr, target=None, **acc):
        arr = np.ascontiguousarray(arr)
        raw = arr.tobytes()
        view = {"buffer": 0, "byteOffset": self.size, "byteLength": len(raw)}
        if target:
            view["target"] = target
        if target == 34962 and arr.ndim == 2:
            view["byteStride"] = arr.strides[0]
        self.views.append(view)
        self.accs.append({"bufferView": len(self.views) - 1, "count": len(arr), **acc})
        raw += b"\0" * (-len(raw) % 4)
        self.blobs.append(raw)
        self.size += len(raw)
        return len(self.accs) - 1

    def material(self, name):
        if name not in [m["name"] for m in self.materials]:
            self.materials.append({"name": name, "pbrMetallicRoughness": {"metallicFactor": 0.6, "roughnessFactor": 0.45}})
        return [m["name"] for m in self.materials].index(name)

    def picture_material(self, name, color, normal, orm, metal=0):
        """A finished surface from three PNG files, given as bytes and kept inside the glTF file. metal: 1 if orm marks some."""
        first = len(self.images)
        for raw in (color, normal, orm):
            self.push(np.frombuffer(raw, np.uint8), componentType=UBYTE, type="SCALAR")
            self.accs.pop()
            self.images.append({"bufferView": len(self.views) - 1, "mimeType": "image/png"})
        self.materials.append({"name": name, "normalTexture": {"index": first + 1}, "occlusionTexture": {"index": first + 2}, "pbrMetallicRoughness": {
            "baseColorTexture": {"index": first}, "metallicRoughnessTexture": {"index": first + 2}, "metallicFactor": metal, "roughnessFactor": 1}})

    def mesh(self, name, pos, nor, uv, faces, zone=None, joints=None, weights=None, material="finish", shapes=None):
        """Positions in metres, uv with v pointing up. shapes: {name: (moves, changes of the normals)}. Returns the mesh index."""
        u, inv = np.unique(faces, return_inverse=True)
        p = pos[u].astype(np.float32)
        n4 = np.zeros((len(u), 4), np.int16)
        n4[:, :3] = np.round(np.clip(nor[u], -1, 1) * 32767)
        t = np.round(np.clip(uv[u] * [1, -1] + [0, 1], 0, 1) * 65535).astype(np.uint16)
        attrs = {"POSITION": self.push(p, 34962, componentType=FLOAT, type="VEC3", min=p.min(0).tolist(), max=p.max(0).tolist()),
                 "NORMAL": self.push(n4, 34962, componentType=SHORT, type="VEC3", normalized=True),
                 "TEXCOORD_0": self.push(t, 34962, componentType=USHORT, type="VEC2", normalized=True)}
        if zone is not None:
            z = np.zeros((len(u), 4), np.uint8)
            z[:, 0] = zone[u]
            attrs["_ZONE"] = self.push(z, 34962, componentType=UBYTE, type="VEC4")
        if joints is not None:
            w = weights[u].astype(np.float64)
            w /= w.sum(1, keepdims=True)
            q = np.floor(w * 255 + .5).astype(int)
            q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)
            attrs["JOINTS_0"] = self.push(joints[u].astype(np.uint8), 34962, componentType=UBYTE, type="VEC4")
            attrs["WEIGHTS_0"] = self.push(q.astype(np.uint8), 34962, componentType=UBYTE, type="VEC4", normalized=True)
        whole = {"attributes": attrs, "material": self.material(material),
                 "indices": self.push(inv.reshape(-1).astype(np.uint32), 34963, componentType=UINT, type="SCALAR")}
        self.meshes.append({"name": name, "primitives": [whole]})
        if shapes:
            vec = lambda q: self.push(q[u].astype(np.float32), 34962, componentType=FLOAT, type="VEC3", min=q[u].astype(np.float32).min(0).tolist(), max=q[u].astype(np.float32).max(0).tolist())
            whole["targets"] = [{"POSITION": vec(move), "NORMAL": vec(turn)} for move, turn in shapes.values()]
            self.meshes[-1].update(weights=[0.0] * len(shapes), extras={"targetNames": list(shapes)})
        return len(self.meshes) - 1

    def node(self, name, **fields):
        self.nodes.append({"name": name, **fields})
        return len(self.nodes) - 1

    def skin(self, name, joints, inverse_bind):
        m = np.asarray(inverse_bind, np.float32).transpose(0, 2, 1).reshape(len(joints), 16)
        self.skins.append({"name": name, "joints": joints, "inverseBindMatrices": self.push(m, componentType=FLOAT, type="MAT4")})
        return len(self.skins) - 1

    def clip(self, name, tracks, extras=None):
        """An animation. tracks: (node index, "translation" or "rotation", times, values)."""
        channels, samplers, seen = [], [], {}
        for node, what, t, v in tracks:
            t = np.asarray(t, np.float32)
            key = t.tobytes()
            if key not in seen:
                seen[key] = self.push(t, componentType=FLOAT, type="SCALAR", min=[float(t[0])], max=[float(t[-1])])
            out = self.push(np.asarray(v, np.float32), componentType=FLOAT, type="VEC3" if what == "translation" else "VEC4")
            samplers.append({"input": seen[key], "output": out, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": what}})
        self.clips.append({"name": name, "channels": channels, "samplers": samplers, **({"extras": extras} if extras else {})})

    def save(self, path, roots, extras=None):
        doc = {"asset": {"version": "2.0", "generator": "prop-hunt weapon kit"},
               "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
               "scene": 0, "scenes": [{"nodes": roots, **({"extras": extras} if extras else {})}], "nodes": self.nodes, "meshes": self.meshes, "materials": self.materials,
               "accessors": self.accs, "bufferViews": self.views, "buffers": [{"byteLength": self.size}]}
        textures = [{"source": i, "sampler": 0} for i in range(len(self.images))]
        for key, items in (("skins", self.skins), ("animations", self.clips), ("images", self.images), ("textures", textures), ("samplers", [{"wrapS": 10497, "wrapT": 33071}] * bool(textures))):
            if items:
                doc[key] = items
        if not self.meshes:
            for key in ("meshes", "materials", "extensionsUsed", "extensionsRequired"):
                doc.pop(key)
        js = json.dumps(doc, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        body = b"".join(self.blobs)
        with open(path, "wb") as fh:
            fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(body)))
            fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            fh.write(struct.pack("<II", len(body), 0x004E4942) + body)
