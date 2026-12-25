#include "sim/solids.h"

#include <Jolt/Jolt.h>

#include <Jolt/Core/Factory.h>
#include <Jolt/Physics/Collision/CastResult.h>
#include <Jolt/Physics/Collision/CollideShape.h>
#include <Jolt/Physics/Collision/CollisionCollectorImpl.h>
#include <Jolt/Physics/Collision/CollisionDispatch.h>
#include <Jolt/Physics/Collision/RayCast.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexHullShape.h>
#include <Jolt/Physics/Collision/Shape/StaticCompoundShape.h>
#include <Jolt/Physics/Collision/ShapeCast.h>
#include <Jolt/RegisterTypes.h>

namespace ph {
namespace {

constexpr int kSides = 20;            // Around cylinders and capsules.
constexpr float kRounding = 0.004f;   // How much Jolt may round corners. Small, so hits match what is seen.

JPH::Vec3 to_jolt(float3 v) { return {v.x, v.y, v.z}; }
JPH::Quat to_jolt(Quat q) { return JPH::Quat(q.x, q.y, q.z, q.w).Normalized(); }
float3 from_jolt(JPH::Vec3Arg v) { return {v.GetX(), v.GetY(), v.GetZ()}; }

void start_jolt() {
    static const bool started = [] {
        JPH::RegisterDefaultAllocator();
        JPH::Factory::sInstance = new JPH::Factory();
        JPH::RegisterTypes();
        return true;
    }();
    (void)started;
}

JPH::RefConst<JPH::Shape> build(const SolidShape& s, uint64_t user_data) {
    const float3 half = s.size * 0.5f;
    JPH::Ref<JPH::Shape> result;
    if (s.kind == SolidShape::Kind::kBox) {
        // Centred, then lifted when it is placed. See base_to_centre().
        result = new JPH::BoxShape(to_jolt(half), kRounding);
    } else {
        JPH::Array<JPH::Vec3> points;
        auto ring = [&](float y, float scale) {
            for (int i = 0; i < kSides; ++i) {
                const float a = 2 * kPi * float(i) / kSides;
                points.push_back({half.x * scale * cos(a), y, half.z * scale * sin(a)});
            }
        };
        if (s.kind == SolidShape::Kind::kCylinder) {
            ring(-half.y, 1);
            ring(half.y, 1);
        } else {
            const float cap = min(half.y, min(half.x, half.z));
            for (int i = 0; i < 4; ++i) {
                const float a = kPi / 2 * (float(i) + 0.35f) / 4;
                ring(-half.y + cap * (1 - sin(a)), cos(a) < 0.25f ? 0.25f : cos(a));
                ring(half.y - cap * (1 - sin(a)), cos(a) < 0.25f ? 0.25f : cos(a));
            }
            ring(-half.y, 0.45f);  // A small flat foot, so it can stand.
            ring(half.y, 0.45f);
            ring(-half.y + cap, 1);
            ring(half.y - cap, 1);
        }
        JPH::ConvexHullShapeSettings hull(points, kRounding);
        hull.mHullTolerance = 0.001f;
        result = hull.Create().Get();
    }
    result->SetUserData(user_data);
    return result.GetPtr();
}

// Our poses are at the centre of the base. Jolt's are at the centre of mass.
JPH::Mat44 place(const JPH::Shape& shape, const SolidShape& s, const Pose& p) {
    const JPH::Quat turn = to_jolt(p.turn);
    const JPH::Vec3 centre = to_jolt(p.position) + turn * (JPH::Vec3(0, s.size.y * 0.5f, 0) + shape.GetCenterOfMass());
    return JPH::Mat44::sRotationTranslation(turn, centre);
}

JPH::AABox grown(JPH::AABox box, float by) {
    box.ExpandBy(JPH::Vec3::sReplicate(by));
    return box;
}

class TouchCollector : public JPH::CollideShapeCollector {
public:
    TouchCollector(std::vector<Touch>& out) : out_(out) {}
    uint32_t body = 0;
    void AddHit(const JPH::CollideShapeResult& r) override {
        const JPH::Vec3 axis = r.mPenetrationAxis;
        if (axis.LengthSq() < 1e-12f) return;
        out_.push_back({from_jolt(-axis.Normalized()), r.mPenetrationDepth, body});
    }

private:
    std::vector<Touch>& out_;
};

// Which way out of one solid that a shape already touches.
class SideCollector : public JPH::CollideShapeCollector {
public:
    explicit SideCollector(JPH::SubShapeID part) : part_(part) {}
    bool found = false;
    float3 normal;
    void AddHit(const JPH::CollideShapeResult& r) override {
        if (r.mSubShapeID2 != part_ || r.mPenetrationAxis.LengthSq() < 1e-12f) return;
        found = true;
        normal = from_jolt(-r.mPenetrationAxis.Normalized());
    }

private:
    JPH::SubShapeID part_;
};

class SweepCollector : public JPH::CastShapeCollector {
public:
    SweepCollector(const JPH::ShapeCast& cast, float3 direction) : cast_(cast), direction_(direction) {}
    uint32_t body = 0;
    const JPH::Shape* other = nullptr;  // What it may hit, and where that is.
    JPH::Mat44 there;
    bool found = false;
    float fraction = 1;
    float3 normal;
    uint32_t hit_body = 0;
    void AddHit(const JPH::ShapeCastResult& r) override {
        if (found && r.mFraction >= fraction) return;
        if (r.mPenetrationAxis.LengthSq() < 1e-12f) return;
        float3 out = from_jolt(-r.mPenetrationAxis.Normalized());
        if (r.mFraction <= 1e-5f && dot(out, direction_) < -0.9999f) {
            // For something it only just touches at the start, Jolt says "straight against you" when it cannot
            // tell. Ask again which side it is on, or a body would hang in the air by the wall it leans on.
            SideCollector side(r.mSubShapeID2);
            JPH::CollideShapeSettings settings;
            settings.mMaxSeparationDistance = 0.01f;
            const JPH::Vec3 one = JPH::Vec3::sReplicate(1);
            JPH::CollisionDispatch::sCollideShapeVsShape(cast_.mShape, other, one, one, cast_.mCenterOfMassStart, there, {}, {}, settings, side);
            if (side.found) out = side.normal;
        }
        if (dot(out, direction_) > -0.03f) return;  // Sliding along it or leaving it.
        found = true;
        fraction = r.mFraction;
        normal = out;
        hit_body = body;
    }

private:
    const JPH::ShapeCast& cast_;
    float3 direction_;
};

}  // namespace

struct Solids::Geometry {
    std::vector<JPH::RefConst<JPH::Shape>> shapes;  // What gets hit.
    std::vector<JPH::RefConst<JPH::Shape>> movers;  // What moves around.
    JPH::RefConst<JPH::Shape> map;
    std::vector<Material> materials;
    std::vector<bool> see_through;
    JPH::Mat44 map_place = JPH::Mat44::sIdentity();
};

bool Skip::skips(const Body& b) const {
    if (all_bodies || b.id == self || (living && b.living)) return true;
    for (uint32_t id : also)
        if (id == b.id) return true;
    return false;
}

Solids::Solids(const std::vector<StaticSolid>& map, const std::vector<SolidShape>& shapes) : shapes_(shapes), geometry_(std::make_unique<Geometry>()) {
    start_jolt();
    for (const SolidShape& s : shapes) {
        geometry_->shapes.push_back(build(s, 0));
        // A round bottom would catch on every kerb, so capsules get around on a flat one.
        const bool round = s.kind == SolidShape::Kind::kCapsule;
        geometry_->movers.push_back(round ? build({SolidShape::Kind::kCylinder, s.size}, 0) : geometry_->shapes.back());
    }
    JPH::StaticCompoundShapeSettings all;
    for (const StaticSolid& s : map) {
        JPH::RefConst<JPH::Shape> shape = build(s.shape, geometry_->materials.size());
        geometry_->materials.push_back(s.material);
        geometry_->see_through.push_back(s.see_through);
        const JPH::Quat turn = to_jolt(s.pose.turn);
        all.AddShape(to_jolt(s.pose.position) + turn * JPH::Vec3(0, s.shape.size.y * 0.5f, 0), turn, shape);
    }
    if (map.empty()) return;
    geometry_->map = all.Create().Get();
    geometry_->map_place = JPH::Mat44::sTranslation(geometry_->map->GetCenterOfMass());
}

Solids::~Solids() = default;
Solids::Solids(Solids&&) noexcept = default;
Solids& Solids::operator=(Solids&&) noexcept = default;

void Solids::touches(ShapeId id, const Pose& pose, float reach, const Skip& skip, std::vector<Touch>& out) const {
    const JPH::Shape& shape = *geometry_->movers[id];
    const JPH::Mat44 at = place(shape, shapes_[id], pose);
    const JPH::AABox bounds = grown(shape.GetWorldSpaceBounds(at, JPH::Vec3::sReplicate(1)), reach + 0.01f);
    JPH::CollideShapeSettings settings;
    settings.mMaxSeparationDistance = reach;
    TouchCollector collector(out);
    const JPH::Vec3 one = JPH::Vec3::sReplicate(1);
    if (geometry_->map) JPH::CollisionDispatch::sCollideShapeVsShape(&shape, geometry_->map, one, one, at, geometry_->map_place, {}, {}, settings, collector);
    for (const Body& b : bodies_) {
        if (skip.skips(b)) continue;
        const JPH::Shape& other = *geometry_->shapes[b.shape];
        const JPH::Mat44 there = place(other, shapes_[b.shape], b.pose);
        if (!bounds.Overlaps(other.GetWorldSpaceBounds(there, one))) continue;
        collector.body = b.id;
        JPH::CollisionDispatch::sCollideShapeVsShape(&shape, &other, one, one, at, there, {}, {}, settings, collector);
    }
}

bool Solids::fits(ShapeId shape, const Pose& pose, const Skip& skip, float tolerance) const {
    std::vector<Touch> found;
    touches(shape, pose, 0, skip, found);
    for (const Touch& t : found)
        if (t.depth > tolerance) return false;
    return true;
}

bool Solids::sweep(ShapeId id, const Pose& pose, float3 travel, const Skip& skip, SweepHit& hit) const {
    const float length = ph::length(travel);
    if (length < 1e-6f) return false;
    const JPH::Shape& shape = *geometry_->movers[id];
    const JPH::Mat44 at = place(shape, shapes_[id], pose);
    const JPH::Vec3 one = JPH::Vec3::sReplicate(1);
    const JPH::ShapeCast cast(&shape, one, at, to_jolt(travel));
    JPH::AABox bounds = cast.mShapeWorldBounds;
    bounds.Encapsulate(cast.mShapeWorldBounds.mMin + to_jolt(travel));
    bounds.Encapsulate(cast.mShapeWorldBounds.mMax + to_jolt(travel));
    JPH::ShapeCastSettings settings;
    settings.mReturnDeepestPoint = true;
    SweepCollector collector(cast, travel / length);
    collector.other = geometry_->map;
    collector.there = geometry_->map_place;
    if (geometry_->map) JPH::CollisionDispatch::sCastShapeVsShapeWorldSpace(cast, settings, geometry_->map, one, {}, geometry_->map_place, {}, {}, collector);
    for (const Body& b : bodies_) {
        if (skip.skips(b)) continue;
        const JPH::Shape& other = *geometry_->shapes[b.shape];
        const JPH::Mat44 there = place(other, shapes_[b.shape], b.pose);
        if (!bounds.Overlaps(other.GetWorldSpaceBounds(there, one))) continue;
        collector.body = b.id;
        collector.other = &other;
        collector.there = there;
        JPH::CollisionDispatch::sCastShapeVsShapeWorldSpace(cast, settings, &other, one, {}, there, {}, {}, collector);
    }
    if (!collector.found) return false;
    hit = {max(0.f, collector.fraction) * length, collector.normal, collector.hit_body};
    return true;
}

bool Solids::ray_at(ShapeId id, const Pose& pose, float3 from, float3 direction, float length, RayHit& hit) const {
    const JPH::Shape& shape = *geometry_->shapes[id];
    const JPH::Mat44 back = place(shape, shapes_[id], pose).InversedRotationTranslation();
    const JPH::RayCast ray{back * to_jolt(from), back.Multiply3x3(to_jolt(direction * length))};
    JPH::RayCastResult found;
    if (!shape.CastRay(ray, {}, found)) return false;
    const JPH::Vec3 local = ray.GetPointOnRay(found.mFraction);
    hit.distance = found.mFraction * length;
    hit.point = from + direction * hit.distance;
    hit.normal = from_jolt(back.Transposed3x3().Multiply3x3(shape.GetSurfaceNormal(found.mSubShapeID2, local)));
    hit.body = 0;
    return true;
}

bool Solids::ray(float3 from, float3 direction, float length, const Skip& skip, RayHit& hit) const {
    bool any = false;
    float nearest = length;
    if (geometry_->map) {
        const JPH::RayCast ray{geometry_->map_place.InversedRotationTranslation() * to_jolt(from), to_jolt(direction * length)};
        JPH::RayCastResult found;
        if (geometry_->map->CastRay(ray, {}, found)) {
            any = true;
            nearest = found.mFraction * length;
            hit.distance = nearest;
            hit.point = from + direction * nearest;
            hit.normal = from_jolt(geometry_->map->GetSurfaceNormal(found.mSubShapeID2, ray.GetPointOnRay(found.mFraction)));
            hit.body = 0;
            const size_t which = geometry_->map->GetSubShapeUserData(found.mSubShapeID2);
            hit.material = geometry_->materials[which];
            hit.see_through = geometry_->see_through[which];
        }
    }
    for (const Body& b : bodies_) {
        if (skip.skips(b)) continue;
        // Skip bodies the ray passes well clear of.
        const float3 size = shapes_[b.shape].size, middle = b.pose.position + rotate(b.pose.turn, {0, size.y * 0.5f, 0});
        const float along = clamp(dot(middle - from, direction), 0, nearest);
        const float3 gap = from + direction * along - middle;
        if (dot(gap, gap) > dot(size, size) * 0.25f + 0.01f) continue;
        RayHit there;
        if (!ray_at(b.shape, b.pose, from, direction, length, there) || there.distance >= nearest) continue;
        any = true;
        nearest = there.distance;
        there.body = b.id;
        hit = there;
    }
    return any;
}

}  // namespace ph
