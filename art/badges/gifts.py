"""What a level can bring for your Prop: the game's own small things, one of each, and the barrel that tries them out."""
from kit import *
import bpy, os
from mathutils import Matrix, Vector
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../content/')
SCALE = 2.2
# How each is turned from standing upright, in degrees, so that it shows what it is.
TURN = {'lemon': (24, 20, -28), 'button': (62, 14, 0), 'gull-feather': (68, 0, 38), 'toy-block': (28, 38, 0), 'small-cog': (62, 18, 0), 'apple': (20, 10, 8), 'marble': (20, 30, 0), 'seashell': (78, 0, 0), 'gold-leaf': (72, 0, 32),
        'pencil': (30, 24, 38), 'cork': (26, 20, 24), 'clay-cup': (24, 30, 0), 'vine-leaf': (72, 0, -20), 'wood-shaving': (30, 40, 10), 'tin-mug': (22, 24, 0), 'gold-coin': (66, 22, 0), 'barrel': (8, 20, 0)}
def draw(name):
    name, _, step = name.partition('@')  # barrel@3 is the barrel, turned by three sixteenths of a whole turn.
    bpy.context.scene.view_settings.exposure = -.62  # Paint and paper take less light than gold does.
    file = 'props/village/wine-barrel.glb' if name == 'barrel' else f'clutter/{name}.glb'
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=P + file); new = [o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update()
    x, y, z = (math.radians(a) for a in TURN[name]); turn = Matrix.Rotation(z, 4, 'Z') @ Matrix.Rotation(x, 4, 'X') @ Matrix.Rotation(y, 4, 'Y') @ Matrix.Rotation(-pi / 2, 4, 'X')  # Blender stands things up along z, and the camera here looks down on it.
    ms = [o for o in new if o.type == 'MESH' and not o.name.startswith('collision')]; [bpy.data.objects.remove(o) for o in new if o.type == 'MESH' and o not in ms]; at = [turn @ o.matrix_world @ v.co for o in ms for v in o.data.vertices]; lo, hi = [min(p[i] for p in at) for i in range(3)], [max(p[i] for p in at) for i in range(3)]
    s = 2 / max(hi[0] - lo[0], hi[1] - lo[1]); T = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector([(a + b) / 2 for a, b in zip(lo, hi)])) @ turn
    T = T @ Matrix.Rotation(2 * pi * int(step or 0) / 16, 4, 'Z')  # Around its own axis, in the same place.
    for o in ms: w = T @ o.matrix_world; o.parent = None; o.matrix_world = w
