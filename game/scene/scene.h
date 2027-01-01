// What is in the world, in a form any renderer can draw.
#pragma once
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "anim/clip.h"
#include "core/bytes.h"
#include "core/pages.h"
#include "render/cloud.h"
#include "render/gpu_types.h"
#include "render/look.h"
#include "render/sprites.h"

namespace ph {

struct Mesh {
    GpuMesh gpu;
    float3 centre;       // Bounding sphere, used to skip what the camera cannot see.
    float radius = 0;
    Aabb bounds;
    // The next lighter version, for far away and for shadows. The mesh itself if there is none.
    uint32_t simpler = 0, shadow = 0;
    float error = 0;       // How far the surface is from the full version, at most.
    int bend = -1;         // Its place in Scene::bends if its shape changes each frame. base_vertex then counts bent vertices.
};

struct Instance {
    float4x4 transform;
    uint32_t mesh = 0;
    uint32_t material = 0;
    float fade = 1;            // Below 1 only some of its dots are drawn, and at 0 none. Its shadow stays. Only for things that move.
    bool moves = false;        // Moving objects receive stored bounce light but do not add to it.
    bool transparent = false;
    bool casts_shadow = true;  // Off for the ground, which has nothing below it to shade.
    bool hunter = false;       // Gets the edge light. A Prop, a decoy and a loose object never do.
    bool cutout = false;       // Has holes, such as hair, so it is drawn from both sides.
    bool in_hand = false;      // The player's own weapon and hands, drawn over the world.
    bool grass = false;        // Sways, and bends away from whatever stands in it.
    bool cloth = false;        // Hangs loose and moves with the wind, though it is one of the still things.
    bool shown = true;
    float struck = 0;          // 1 at the moment a shot hits it, then down to 0. It glows warmly at its edges.
};

struct Model;
struct Painting;

// A picture for a surface, still in its JPEG, PNG or WebP form. The platform decodes it. Or one the platform paints
// itself, by the rules in render/paint.h, when a finished weapon or a pair of gloves is loaded.
struct ImageFile {
    std::string name;
    SharedBytes file;
    bool colour = true;  // False when it holds measurements, such as roughness, and not colours.
    std::shared_ptr<const Painting> painting = nullptr;  // Then `file` is empty, and three images in a row share one painting.
    int sheet = 0;                                       // Which of its pictures this is: 0 colour, 1 surface, 2 normal.
    // In a scene: how many of the models that may be on show use it. At 0 a small version is enough. With neither a file
    // nor a painting, nothing shows it yet.
    int users = 1;
    bool exact = false;  // Holds numbers that must not be squeezed or blended, see art/fabrics/sheet.py.
};

// The swing of cloth after something went past it. What the numbers mean is at cloth_brush() in render/cloth.h.
struct ClothBrush {
    float4 place, push;
};

// A model whose shapes and materials are in the scene's lists, ready to be placed any number of times.
struct SceneModel {
    std::shared_ptr<const Model> model;
    uint32_t first_vertex = 0, first_index = 0, first_influence = 0, first_morph = 0, first_material = 0;
    std::vector<uint32_t> images;  // Their places in Scene::images, in the model's order.
    bool resting = false;          // See rest_model().
};

// A placed model that can move and be animated. Has one instance and one mesh for each part of its model.
struct Puppet {
    uint32_t model = 0;
    uint32_t first_instance = 0, first_bone = 0;
    float4x4 place;  // Where it stands in the world.
    Stance pose;
};

// A part of the map that turns for ever on its axle, such as a cogwheel. Players never bump into it.
struct Wheel {
    uint32_t instance = 0;
    float4x4 holder;              // Where what holds it is. That never moves.
    Joint axle;
    const Track* turn = nullptr;  // Once round. It belongs to the map's model.
};

struct Scene {
    LongList<GpuVertex> vertices;
    LongList<uint32_t> indices;
    std::vector<Mesh> meshes;
    std::vector<GpuMaterial> materials;
    std::vector<Instance> instances;  // Still objects first, then moving ones.
    std::vector<GpuLight> lights;
    std::vector<GpuSprite> sprites;   // Smoke, sparkles, splashes and so on. Filled anew every frame, in any order.
    std::vector<std::shared_ptr<const SmokeCloud>> clouds;  // Large smoke, at most PH_MAX_CLOUDS. Also anew every frame.
    std::vector<GpuFlash> flashes;    // Short lights such as muzzle flashes, at most PH_MAX_FLASHES. Also anew every frame.
    std::vector<float4> pushes;       // Everything that parts grass, near or far: the middle of its foot and how wide it is.
    std::vector<ClothBrush> brushes;  // Every swing of cloth that has not died away yet, near or far.
    std::vector<float3> cloth;        // Where loose cloth hangs, as points half a metre apart.
    std::vector<Aabb> solids;         // What players bump into.
    std::vector<Aabb> waters;         // Water to swim in. None of the boxes is inside another. At most PH_MAX_WATERS are drawn.
    std::vector<ImageFile> images;
    // Goes up when the game gave images another painting. To show another finish, change `painting` in all images that
    // hold the old one, and `shift` in the materials that use them, and raise this once. The old finish stays on screen,
    // pictures and `shift` together, until the new one has been painted in the background. If it changes again before
    // that, the last one counts. Images that hold the same Painting object share its pictures. Two objects are painted
    // twice, even when they say the same, and one that was changed in place is not painted again.
    uint32_t repainted = 0;
    std::vector<SceneModel> models;
    std::vector<Puppet> puppets;
    std::vector<Wheel> wheels;
    LongList<GpuInfluence> influences;
    LongList<GpuMorph> morphs;
    std::vector<GpuBend> bends;       // One for each part of a puppet whose shape changes.
    std::vector<float4x4> bones;
    uint32_t bent_vertices = 0;       // How many vertices all of those make together.
    Daylight daylight;
    float sun_heading = 157.f;        // Degrees, clockwise from north (-Z) seen from above.
    std::optional<SkyColours> sky;    // Instead of the look's own.
    Aabb bounds;                      // The part of the world that gets bounce light.
    float light_spacing = 0.5f;       // Metres between stored light points.
    float3 reflection_centre;
    Aabb reflection_box;
    float3 spawn;
    float spawn_yaw = 0;
    bool separate_draws = false;      // Draw every object on its own, as final art mostly will be.
    bool full_shapes = false;         // Never use simpler versions. For finding out whether they show.

    uint32_t rearranged = 0;          // Goes up when a moving object gets another shape, or is shown or hidden.

    size_t placeholders = 0;          // How many of the moving instances, from the first, animate() places.

    size_t still_count() const {
        size_t n = 0;
        while (n < instances.size() && !instances[n].moves) ++n;
        return n;
    }
    size_t triangles_of(const Instance& i) const { return meshes[i.mesh].gpu.index_count / 3; }
    // The renderer has a copy of all shapes of its own, and nothing else looks at them. So whoever keeps a scene for long
    // calls this once the renderer is there.
    void let_go_of_shapes() {
        const auto let_go = [](auto& list) { std::remove_reference_t<decltype(list)>().swap(list); };  // clear() would keep the memory.
        let_go(vertices), let_go(indices), let_go(influences), let_go(morphs);
    }
};

// Moves the animated placeholders and the wheels to where they are at `seconds`.
void animate(Scene& scene, float seconds);
void turn_wheels(Scene& scene, double seconds);

}  // namespace ph
