// A finished model as the game uses it: shapes, materials, a skeleton, expressions and animations.
// Loaded from one .glb file. docs/architecture/content-pipeline.md has the rules the files follow.
#pragma once
#include <cstdint>
#include <functional>
#include <memory>
#include <span>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "anim/clip.h"
#include "core/pages.h"
#include "render/gpu_types.h"
#include "scene/scene.h"

namespace ph {

constexpr int kMaxBones = 128;  // In one skeleton.

struct ModelMaterial {
    std::string name;
    GpuMaterial values = {};  // Image numbers in here count within this model.
    bool cutout = false;      // Has holes, such as hair cards. Those are also seen from both sides, unless the file says otherwise.
    bool two_sided = false;   // Marked so in the file. Only Hunters are drawn that way, because most tools mark everything.
    bool glass = false;
};

// A lighter version of a part, over the same vertices.
struct ModelLevel {
    GpuMesh mesh = {};
    float error = 0;  // How far its surface is from the full one, at most.
};

// One shape with one material, attached to one node.
struct ModelPart {
    std::string name;
    int node = 0;
    int skin = -1;      // Which skeleton bends it, or -1 for a solid part.
    int material = -1;  // -1 when the file gives none.
    GpuMesh mesh = {};  // Places in this model's own lists.
    Aabb bounds;        // In its rest shape. For cloth, as far as it can swing.
    bool cloth = false; // Hangs loose. Its vertices say how loose, see render/pack.h.
    std::vector<std::pair<int, Aabb>> around_bones;  // For each bone that pulls on it, the vertices it pulls, seen from that bone.

    std::vector<std::string> expressions;
    uint32_t first_morph = 0;                 // Each expression has one entry for every vertex.
    float morph_move = 0, morph_turn = 0;     // The size of a full entry.

    std::vector<ModelLevel> simpler, shadow;  // For far away and for shadows, each lighter than the one before.
};

struct ModelSkin {
    std::string name;
    std::vector<int> bones;         // Node numbers.
    std::vector<float4x4> to_bone;  // From the model's rest shape into each bone's own space.
};

// How a shot pushes a first-person weapon about in the hands, and the springs that bring it back. Each weapon's numbers come
// from art/weapons/roster/recoil.py, and play/recoil.h plays them.
struct Kickback {
    struct Spring {
        float push = 0;  // The speed a shot gives it, in metres or radians a second.
        float stiff = 0, damping = 0;
    };
    // The bolt hits its stop, and closes again.
    struct Knock {
        float after = 0;         // Seconds since the shot.
        float back = 0, up = 0;  // Parts of the shot's own push.
    };
    float3 about;                 // What the weapon turns about, in its own space: the butt in the shoulder, or the wrists.
    Spring back, up, side, roll;
    float loose = 0;              // How much one shot differs from the next.
    float braced = 1;             // How much is left of the push once the body leans into a burst.
    std::vector<Knock> knocks;    // In order of time.
};

struct Model {
    LongList<GpuVertex> vertices;
    LongList<uint32_t> indices;
    std::vector<GpuInfluence> influences;  // One for each vertex, or empty when no part has a skeleton.
    std::vector<GpuMorph> morphs;
    std::vector<uint8_t> zones;            // For weapons: which area of the paint rules each vertex is in. Empty when the file does not say.

    std::vector<ModelPart> parts;
    std::vector<ModelMaterial> materials;
    std::vector<ImageFile> images;
    std::vector<Node> nodes;  // Parents always come before their children.
    std::vector<ModelSkin> skins;
    std::vector<Clip> clips;
    std::vector<float3> collision;  // Corners of the simple shape used for bumping and hits.
    float held_view = 0;            // For a first-person weapon: the view it is posed for, in degrees from top to bottom. 0 if the file does not say.
    Kickback kickback;              // For the same. Nothing moves if the file does not say.

    int find_node(std::string_view name) const;          // -1 when there is none.
    const Clip* find_clip(std::string_view name) const;  // Null when there is none.
    void forget_triangles();                             // Once a scene has them, and nobody will look at them here again.
};

// Reads a whole .glb file. Its pictures stay where they are in `file`. On failure returns false, and `error` says what is
// wrong with the file.
bool load_glb(const SharedBytes& file, Model& out, std::string& error);
// The same from disk, with simpler versions of every part added. Null on failure. With `keeps` it is only those parts:
// see piece_of() in assets/join.h.
std::shared_ptr<Model> load_model(const std::string& path, std::string& error, const std::function<bool(const Model& whole, const ModelPart& part)>& keeps = {});

}  // namespace ph
