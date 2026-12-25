// A finished model as the game uses it: shapes, materials, a skeleton, expressions and animations.
// Loaded from one .glb file. docs/architecture/content-pipeline.md has the rules the files follow.
#pragma once
#include <cstdint>
#include <memory>
#include <span>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "anim/clip.h"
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

struct Model {
    std::vector<GpuVertex> vertices;
    std::vector<uint32_t> indices;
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

    int find_node(std::string_view name) const;          // -1 when there is none.
    const Clip* find_clip(std::string_view name) const;  // Null when there is none.
};

// Reads a whole .glb file. On failure returns false, and `error` says what is wrong with the file.
bool load_glb(std::span<const uint8_t> file, Model& out, std::string& error);
// The same from disk, with simpler versions of every part added. Null on failure.
std::shared_ptr<const Model> load_model(const std::string& path, std::string& error);

}  // namespace ph
