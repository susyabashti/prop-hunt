// What is in the world, in a form any renderer can draw.
#pragma once
#include <string>
#include <vector>

#include "render/gpu_types.h"
#include "render/look.h"

namespace ph {

struct Aabb {
    float3 lo, hi;
};

struct Mesh {
    GpuMesh gpu;
    float3 centre;       // Bounding sphere, used to skip what the camera cannot see.
    float radius = 0;
    Aabb bounds;
    uint32_t simpler = 0;  // A lighter version for far away and for shadows. May be the mesh itself.
};

struct Instance {
    float4x4 transform;
    uint32_t mesh = 0;
    uint32_t material = 0;
    bool moves = false;        // Moving objects receive stored bounce light but do not add to it.
    bool transparent = false;
    bool casts_shadow = true;  // Off for the ground, which has nothing below it to shade.
    bool hunter = false;       // Gets the edge light. A Prop, a decoy and a loose object never do.
};

struct Scene {
    std::vector<GpuVertex> vertices;
    std::vector<uint32_t> indices;
    std::vector<Mesh> meshes;
    std::vector<GpuMaterial> materials;
    std::vector<Instance> instances;  // Still objects first, then moving ones.
    std::vector<GpuLight> lights;
    std::vector<Aabb> solids;         // What players bump into.
    Daylight daylight;
    float sun_heading = 157.f;        // Degrees, clockwise from north (-Z) seen from above.
    Aabb bounds;                      // The part of the world that gets bounce light.
    float light_spacing = 0.5f;       // Metres between stored light points.
    float3 reflection_centre;
    Aabb reflection_box;
    float3 spawn;
    float spawn_yaw = 0;
    bool separate_draws = false;      // Draw every object on its own, as final art mostly will be.

    size_t still_count() const {
        size_t n = 0;
        while (n < instances.size() && !instances[n].moves) ++n;
        return n;
    }
    size_t triangles_of(const Instance& i) const { return meshes[i.mesh].gpu.index_count / 3; }
};

// Moves the animated placeholders to where they are at `seconds`.
void animate(Scene& scene, float seconds);

}  // namespace ph
