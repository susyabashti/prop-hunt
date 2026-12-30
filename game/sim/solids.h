// Solid things, and the questions movement and shooting ask about them. Jolt Physics does the
// geometry behind this header, and nothing outside solids.cpp needs to know about it.
#pragma once
#include <memory>
#include <mutex>
#include <vector>

#include "core/quat.h"

namespace ph {

enum class Material : uint8_t { kStone, kWood, kMetal, kCeramic, kGlass, kFabric, kRubber, kPlaster, kWater, kSnow, kIce, kFlesh };

// Stands upright with its origin at the centre of its base, like every model.
struct SolidShape {
    enum class Kind : uint8_t { kBox, kCylinder, kCapsule, kHull, kGround };
    Kind kind = Kind::kBox;
    float3 size;  // Full width, height and depth. Width and depth may differ for every kind.
};

// Uneven ground, such as snow, rock and the roof of a cave: heights at the corners of a grid. Only the surface is solid,
// and only from the side that faces the air.
struct Ground {
    float cell = 0.5f;           // Metres from one corner to the next.
    int across = 0, deep = 0;    // Corners along X and Z.
    std::vector<float> heights;  // Row after row along X, above the lowest one.
    std::vector<uint8_t> filled; // One for each square between the corners. 0 is a hole.
    bool ceiling = false;        // Faces down.

    float height(int x, int z) const { return heights[size_t(z * across + x)]; }
    // The corners of both triangles of a square, seen from the side that faces the air. A square bends along its flatter diagonal.
    void triangles(int x, int z, int (&corners)[6]) const;
    // Calls use(three corners) for each triangle. The middle of the grid is the origin.
    template <typename Use> void each_triangle(Use use) const {
        for (int z = 0; z + 1 < deep; ++z)
            for (int x = 0; x + 1 < across; ++x) {
                if (!filled[size_t(z * (across - 1) + x)]) continue;
                int c[6];
                triangles(x, z, c);
                use(c);
                use(c + 3);
            }
    }
    float3 corner(int index) const {
        const int x = index % across, z = index / across;
        return {(float(x) - 0.5f * float(across - 1)) * cell, heights[size_t(index)], (float(z) - 0.5f * float(deep - 1)) * cell};
    }
};

// The corners of a shape without dents, from the middle of its base.
struct Hull {
    explicit Hull(std::vector<float3> all) : corners(std::move(all)) {}
    const std::vector<float3> corners;

    // What the physics made of them. It is made once, for everyone who has the same map. See build_part().
    mutable std::once_flag once;
    mutable std::shared_ptr<const void> shape;
    mutable uint64_t number = 0;
};

// Part of the map. Never moves.
struct StaticSolid {
    SolidShape shape;
    Pose pose;
    Material material = Material::kStone;
    bool see_through = false;  // Railings, glass, and anything that is not drawn.
    std::shared_ptr<const Hull> hull;      // For Kind::kHull. The size is that of the box around it.
    std::shared_ptr<const Ground> ground;  // For Kind::kGround. The size is that of the box around it.
};

// A pool, filled to the top of the box. Bodies move through it.
struct Water {
    float3 lo, hi;
};

using ShapeId = uint16_t;

// Something that can come, go or move: a loose object, a decoy or a living Prop.
struct Body {
    uint32_t id = 0;       // Never 0. That stands for the map.
    ShapeId shape = 0;
    Pose pose;
    bool living = false;   // Living Props do not get in each other's way.
};

// Which bodies a question should leave out.
struct Skip {
    uint32_t self = 0;
    bool living = false;
    bool all_bodies = false;
    std::vector<uint32_t> also;
    bool skips(const Body& b) const;
};

struct Touch {
    float3 normal;         // Points out of the solid.
    float depth = 0;       // Below 0 is a gap.
    uint32_t body = 0;
};

struct SweepHit {
    float distance = 0;
    float3 normal;
    uint32_t body = 0;
};

struct RayHit {
    float distance = 0;
    float3 point, normal;
    uint32_t body = 0;     // 0 is the map.
    Material material = Material::kStone;  // Only set for the map, like the next.
    bool see_through = false;
};

class Solids {
public:
    // `shapes` are the shapes bodies and questions can use, by index.
    Solids(const std::vector<StaticSolid>& map, const std::vector<SolidShape>& shapes, std::vector<Water> waters = {});
    ~Solids();
    Solids(Solids&&) noexcept;
    Solids& operator=(Solids&&) noexcept;

    const SolidShape& shape(ShapeId id) const { return shapes_[id]; }
    // Metres of water above this point, or 0.
    float water_above(float3 at) const;

    std::vector<Body>& bodies() { return bodies_; }
    const std::vector<Body>& bodies() const { return bodies_; }

    // Everything within `reach` of the shape.
    void touches(ShapeId shape, const Pose& pose, float reach, const Skip& skip, std::vector<Touch>& out) const;
    bool fits(ShapeId shape, const Pose& pose, const Skip& skip, float tolerance = 0.01f) const;

    // Moves the shape along `travel` until something is in the way. Sliding along a surface or moving
    // away from it does not count.
    bool sweep(ShapeId shape, const Pose& pose, float3 travel, const Skip& skip, SweepHit& hit) const;

    bool ray(float3 from, float3 direction, float length, const Skip& skip, RayHit& hit) const;
    // The same for a bullet, which goes on through railings and glass.
    bool shot(float3 from, float3 direction, float length, const Skip& skip, RayHit& hit) const;
    // Whether nothing is in the way. Quicker, because it does not matter what that would be.
    bool clear(float3 from, float3 direction, float length, const Skip& skip) const;
    // How far light gets before the map stops it, up to `length`, and which way the map faces there. It passes railings
    // and glass, and all bodies.
    float light(float3 from, float3 direction, float length, float3& normal) const;
    // The same as ray() for one shape anywhere, such as where a Prop was a moment ago.
    bool ray_at(ShapeId shape, const Pose& pose, float3 from, float3 direction, float length, RayHit& hit) const;

private:
    bool cast(float3 from, float3 direction, float length, const Skip& skip, bool through, RayHit& hit) const;

    struct Geometry;
    std::vector<SolidShape> shapes_;
    std::vector<Body> bodies_;
    std::vector<Water> waters_;
    std::unique_ptr<Geometry> geometry_;
};

}  // namespace ph
