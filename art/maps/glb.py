"""A small writer for .glb files: meshes, plain or textured materials, and nodes that share them."""
import json
import struct

import numpy as np


class Glb:
    def __init__(self):
        self.doc = dict(asset=dict(version="2.0", generator="art/maps"), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[],
                        accessors=[], bufferViews=[], buffers=[])
        self.data = bytearray()

    def _view(self, raw, target=None):
        self.data += b"\0" * (-len(self.data) % 4)
        v = dict(buffer=0, byteOffset=len(self.data), byteLength=len(raw))
        if target:
            v["target"] = target
        self.data += raw
        self.doc["bufferViews"].append(v)
        return len(self.doc["bufferViews"]) - 1

    def _accessor(self, a, kind, target, normalized=False, bounds=False):
        code = {"f": 5126, "H": 5123, "I": 5125, "B": 5121, "b": 5120}[a.dtype.char if a.dtype.char != "L" else "I"]
        out = dict(bufferView=self._view(a.tobytes(), target), componentType=code, count=len(a), type=kind)
        if normalized:
            out["normalized"] = True
        if bounds:
            out["min"], out["max"] = a.min(0).tolist(), a.max(0).tolist()
        self.doc["accessors"].append(out)
        return len(self.doc["accessors"]) - 1

    def material(self, name, colour=(1, 1, 1, 1), rough=.8, metal=0.0, **more):
        self.doc["materials"].append(dict(name=name, pbrMetallicRoughness=dict(baseColorFactor=[round(float(c), 4) for c in colour], roughnessFactor=rough,
                                                                              metallicFactor=metal), **more))
        return len(self.doc["materials"]) - 1

    def part(self, position, normal, index, material, uv=None, colour=None):
        p = np.asarray(position, "f4")
        at = dict(POSITION=self._accessor(p, "VEC3", 34962, bounds=True), NORMAL=self._accessor(np.asarray(normal, "f4"), "VEC3", 34962))
        if uv is not None:
            at["TEXCOORD_0"] = self._accessor(np.asarray(uv, "f4"), "VEC2", 34962)
        if colour is not None:
            at["COLOR_0"] = self._accessor(np.asarray(colour, "u1"), "VEC4", 34962, normalized=True)
        i = np.asarray(index).ravel()
        return dict(attributes=at, indices=self._accessor(i.astype("u2" if len(p) < 65535 else "u4"), "SCALAR", 34963), material=material)

    def mesh(self, name, parts):
        self.doc["meshes"].append(dict(name=name, primitives=parts))
        return len(self.doc["meshes"]) - 1

    def node(self, name, mesh, at=(0, 0, 0), turn=(0, 0, 0, 1), scale=None):
        n = dict(name=name, mesh=mesh)
        if any(abs(v) > 1e-9 for v in at):
            n["translation"] = [float(v) for v in at]
        if any(abs(v) > 1e-9 for v in turn[:3]):
            n["rotation"] = [float(v) for v in turn]
        if scale is not None:
            n["scale"] = [float(v) for v in scale]
        self.doc["nodes"].append(n)
        self.doc["scenes"][0]["nodes"].append(len(self.doc["nodes"]) - 1)

    def write(self, path):
        self.data += b"\0" * (-len(self.data) % 4)
        self.doc["buffers"] = [dict(byteLength=len(self.data))]
        text = json.dumps(self.doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(self.data)))
            f.write(struct.pack("<I4s", len(text), b"JSON") + text)
            f.write(struct.pack("<I4s", len(self.data), b"BIN\0") + self.data)
