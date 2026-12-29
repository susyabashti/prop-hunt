#include "sim/solids.h"

#include "sim/jolt.h"

#include <Jolt/Physics/Collision/CastResult.h>
#include <Jolt/Physics/Collision/CollideShape.h>
#include <Jolt/Physics/Collision/CollisionCollectorImpl.h>
#include <Jolt/Physics/Collision/CollisionDispatch.h>
#include <Jolt/Physics/Collision/RayCast.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexHullShape.h>
#include <Jolt/Physics/Collision/Shape/MeshShape.h>
#include <Jolt/Physics/Collision/Shape/StaticCompoundShape.h>
#include <Jolt/Physics/Collision/ShapeCast.h>

#include <algorithm>
#include <functional>

namespace ph {
namespace {

constexpr int kSides = 20;            // Around cylinders and capsules.
constexpr float kRounding = 0.004f;   // How much Jolt may round corners. Small, so hits match what is seen.

}  // namespace

JPH::RefConst<JPH::Shape> build_solid(const SolidShape& s, uint64_t user_data) {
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

void Ground::triangles(int x, int z, int (&c)[6]) const {
    const int a = z * across + x, b = a + 1, d = a + across, e = d + 1;
    const float falling = abs(heights[size_t(a)] - heights[size_t(e)]), rising = abs(heights[size_t(b)] - heights[size_t(d)]);
    if (falling <= rising) c[0] = a, c[1] = d, c[2] = e, c[3] = a, c[4] = e, c[5] = b;
    else c[0] = a, c[1] = d, c[2] = b, c[3] = b, c[4] = d, c[5] = e;
    if (ceiling) std::swap(c[1], c[2]), std::swap(c[4], c[5]);
}

static JPH::RefConst<JPH::Shape> build_ground(const StaticSolid& s, uint64_t user_data) {
    const Ground& g = *s.ground;
    const float middle = s.shape.size.y * 0.5f;
    JPH::TriangleList triangles;
    g.each_triangle([&](const int* c) {
        const auto at = [&](int i) { const float3 p = g.corner(i); return JPH::Float3(p.x, p.y - middle, p.z); };
        triangles.push_back(JPH::Triangle(at(c[0]), at(c[1]), at(c[2])));
    });
    JPH::Ref<JPH::Shape> result = JPH::MeshShapeSettings(triangles).Create().Get();
    result->SetUserData(user_data);
    return result.GetPtr();
}

static JPH::RefConst<JPH::Shape> build_hull(const StaticSolid& s, uint64_t user_data) {
    JPH::Array<JPH::Vec3> points;
    for (float3 p : s.hull->corners) points.push_back({p.x, p.y - s.shape.size.y * 0.5f, p.z});
    JPH::ConvexHullShapeSettings hull(points, kRounding);
    hull.mHullTolerance = 0.001f;
    const JPH::ShapeSettings::ShapeResult made = hull.Create();
    if (made.HasError()) return build_solid({SolidShape::Kind::kBox, s.shape.size}, user_data);  // Too flat for a hull.
    JPH::Ref<JPH::Shape> result = made.Get();
    result->SetUserData(user_data);
    return result.GetPtr();
}

JPH::RefConst<JPH::Shape> build_part(const StaticSolid& s, uint64_t user_data) {
    if (s.ground) return build_ground(s, user_data);
    if (!s.hull) return build_solid(s.shape, user_data);
    using Kept = JPH::RefConst<JPH::Shape>;
    const Hull& h = *s.hull;
    std::call_once(h.once, [&] { h.shape = std::make_shared<const Kept>(build_hull(s, user_data)), h.number = user_data; });
    return h.number == user_data ? *static_cast<const Kept*>(h.shape.get()) : build_hull(s, user_data);
}

namespace {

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

class SweepCollector : public JPH::CastShapeCollector {
public:
    // `blocked_at_start` says whether anything that already touches the shape is truly in the way.
    SweepCollector(float3 direction, std::function<bool()> blocked_at_start) : direction_(direction), blocked_at_start_(std::move(blocked_at_start)) {}
    uint32_t body = 0;
    bool found = false;
    float fraction = 1;
    float3 normal;
    uint32_t hit_body = 0;
    void AddHit(const JPH::ShapeCastResult& r) override {
        if (found && r.mFraction >= fraction) return;
        if (r.mPenetrationAxis.LengthSq() < 1e-12f) return;
        const float3 out = from_jolt(-r.mPenetrationAxis.Normalized());
        if (dot(out, direction_) > -0.03f) return;  // Sliding along it or leaving it.
        // A sweep that begins in contact with a wall can report it as if it stood straight in the way.
        if (r.mFraction <= 0) {
            if (blocked_ < 0) blocked_ = blocked_at_start_();
            if (!blocked_) return;
        }
        found = true;
        fraction = r.mFraction;
        normal = out;
        hit_body = body;
    }

private:
    float3 direction_;
    std::function<bool()> blocked_at_start_;
    int blocked_ = -1;  // Not asked yet.
};

}  // namespace

struct Solids::Geometry {
    std::vector<JPH::RefConst<JPH::Shape>> shapes;  // What gets hit.
    std::vector<JPH::RefConst<JPH::Shape>> movers;  // What moves around.
    JPH::RefConst<JPH::Shape> map;
    std::vector<Material> materials;
    std::vector<bool> see_through;
    JPH::Mat44 map_place = JPH::Mat44::sIdentity();
    std::vector<std::pair<float3, std::shared_ptr<const Ground>>> grounds;  // Where each begins. Also part of `map`.
};

bool Skip::skips(const Body& b) const {
    if (all_bodies || b.id == self || (living && b.living)) return true;
    for (uint32_t id : also)
        if (id == b.id) return true;
    return false;
}

Solids::Solids(const std::vector<StaticSolid>& map, const std::vector<SolidShape>& shapes, std::vector<Water> waters)
    : shapes_(shapes), waters_(std::move(waters)), geometry_(std::make_unique<Geometry>()) {
    start_jolt();
    for (const SolidShape& s : shapes) {
        geometry_->shapes.push_back(build_solid(s, 0));
        // A round bottom would catch on every kerb, so capsules get around on a flat one.
        const bool round = s.kind == SolidShape::Kind::kCapsule;
        geometry_->movers.push_back(round ? build_solid({SolidShape::Kind::kCylinder, s.size}, 0) : geometry_->shapes.back());
    }
    JPH::StaticCompoundShapeSettings all;
    for (const StaticSolid& s : map) {
        if (s.ground) geometry_->grounds.push_back({s.pose.position, s.ground});
        JPH::RefConst<JPH::Shape> shape = build_part(s, geometry_->materials.size());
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

float Solids::water_above(float3 at) const {
    float above = 0;
    for (const Water& w : waters_)
        if (at.x >= w.lo.x && at.x <= w.hi.x && at.z >= w.lo.z && at.z <= w.hi.z && at.y >= w.lo.y - 0.1f) above = max(above, w.hi.y - at.y);
    return above;
}

namespace {
// A ball around a shape, to leave out most of the others without looking closely.
struct Ball {
    float3 middle;
    float radius = 0;
    Ball(const SolidShape& s, const Pose& p) : middle(p.position + rotate(p.turn, {0, s.size.y * 0.5f, 0})), radius(ph::length(s.size) * 0.5f) {}
    bool misses(const Ball& other, float reach) const {
        const float3 gap = middle - other.middle;
        const float near = radius + other.radius + reach;
        return dot(gap, gap) > near * near;
    }
};

// Ground is only a surface, and Jolt overlooks it from behind. So a low shape that moves into a slope can get its middle
// below it in one step, and would be free to fall out of the map. This brings the middle back.
bool sunk_into(const Ground& g, float3 at, Touch& out) {
    constexpr float kFurthest = 0.2f;  // More than one step gets, and less than there is between a cave and the land above.
    const float u = at.x / g.cell + 0.5f * float(g.across - 1), v = at.z / g.cell + 0.5f * float(g.deep - 1);
    if (!(u >= 0 && v >= 0 && u < float(g.across - 1) && v < float(g.deep - 1))) return false;
    const int x = int(u), z = int(v);
    if (!g.filled[size_t(z * (g.across - 1) + x)]) return false;
    int c[6];
    g.triangles(x, z, c);
    for (int k = 0; k < 6; k += 3) {
        const float3 a = g.corner(c[k]), b = g.corner(c[k + 1]), d = g.corner(c[k + 2]);
        const auto left = [&](float3 p, float3 q) { return ((q.x - p.x) * (at.z - p.z) - (q.z - p.z) * (at.x - p.x)) * (g.ceiling ? -1.f : 1.f); };
        if (left(a, b) > 0 || left(b, d) > 0 || left(d, a) > 0) continue;
        const float3 normal = normalize(cross(b - a, d - a));
        const float above = dot(at - a, normal);
        if (above >= 0 || above < -kFurthest) return false;
        out = {normal, kFurthest * 0.05f - above, 0};
        return true;
    }
    return false;
}

}  // namespace

void Solids::touches(ShapeId id, const Pose& pose, float reach, const Skip& skip, std::vector<Touch>& out) const {
    const JPH::Shape& shape = *geometry_->movers[id];
    const JPH::Mat44 at = place(shape, shapes_[id], pose);
    const JPH::AABox bounds = grown(shape.GetWorldSpaceBounds(at, JPH::Vec3::sReplicate(1)), reach + 0.01f);
    JPH::CollideShapeSettings settings;
    settings.mMaxSeparationDistance = reach;
    TouchCollector collector(out);
    const JPH::Vec3 one = JPH::Vec3::sReplicate(1);
    const Ball ball(shapes_[id], pose);
    if (geometry_->map) JPH::CollisionDispatch::sCollideShapeVsShape(&shape, geometry_->map, one, one, at, geometry_->map_place, {}, {}, settings, collector);
    Touch sunk;
    for (const auto& [from, ground] : geometry_->grounds)
        if (sunk_into(*ground, ball.middle - from, sunk)) out.push_back(sunk);
    for (const Body& b : bodies_) {
        if (skip.skips(b) || ball.misses({shapes_[b.shape], b.pose}, reach + 0.05f)) continue;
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
    settings.mUseShrunkenShapeAndConvexRadius = true;  // Without it Jolt overlooks a surface close by now and then, and things sink into it.
    const float3 direction = travel / length;
    const Ball ball(shapes_[id], pose);
    SweepCollector collector(direction, [&] {
        std::vector<Touch> touching;
        touches(id, pose, 0.0025f, skip, touching);  // A little more than the gap that a walk keeps.
        return std::any_of(touching.begin(), touching.end(), [&](const Touch& t) { return dot(t.normal, direction) < -0.03f; });
    });
    if (geometry_->map) JPH::CollisionDispatch::sCastShapeVsShapeWorldSpace(cast, settings, geometry_->map, one, {}, geometry_->map_place, {}, {}, collector);
    for (const Body& b : bodies_) {
        if (skip.skips(b) || ball.misses({shapes_[b.shape], b.pose}, length + 0.05f)) continue;
        const JPH::Shape& other = *geometry_->shapes[b.shape];
        const JPH::Mat44 there = place(other, shapes_[b.shape], b.pose);
        if (!bounds.Overlaps(other.GetWorldSpaceBounds(there, one))) continue;
        collector.body = b.id;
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

namespace {
// Whether a ray passes a shape by a wide margin.
bool well_clear(const SolidShape& shape, const Pose& pose, float3 from, float3 direction, float length) {
    const float3 middle = pose.position + rotate(pose.turn, {0, shape.size.y * 0.5f, 0});
    const float along = clamp(dot(middle - from, direction), 0, length);
    const float3 gap = from + direction * along - middle;
    return dot(gap, gap) > dot(shape.size, shape.size) * 0.25f + 0.01f;
}
}  // namespace

bool Solids::clear(float3 from, float3 direction, float length, const Skip& skip) const {
    RayHit hit;
    for (const Body& b : bodies_)
        if (!skip.skips(b) && !well_clear(shapes_[b.shape], b.pose, from, direction, length) && ray_at(b.shape, b.pose, from, direction, length, hit)) return false;
    if (!geometry_->map) return true;
    const JPH::RayCast ray{geometry_->map_place.InversedRotationTranslation() * to_jolt(from), to_jolt(direction * length)};
    JPH::RayCastResult found;
    return !geometry_->map->CastRay(ray, {}, found);
}

float Solids::light(float3 from, float3 direction, float length, float3& normal) const {
    constexpr float kStep = 0.12f;
    Skip skip;
    skip.all_bodies = true;
    RayHit hit;
    float done = 0;
    for (int i = 0; i < 8 && done < length; ++i) {
        if (!ray(from + direction * done, direction, length - done, skip, hit)) return length;
        done += hit.distance;
        if (!hit.see_through) return normal = hit.normal, done;
        done += kStep;
    }
    return length;
}

namespace {
// Leaves out the parts of the map that a bullet flies through.
class SolidOnly : public JPH::ShapeFilter {
public:
    SolidOnly(const std::vector<bool>& see_through) : see_through_(see_through) {}
    bool ShouldCollide(const JPH::Shape* shape, const JPH::SubShapeID&) const override {
        return shape->GetType() == JPH::EShapeType::Compound || !see_through_[size_t(shape->GetUserData())];
    }

private:
    const std::vector<bool>& see_through_;
};
}  // namespace

bool Solids::ray(float3 from, float3 direction, float length, const Skip& skip, RayHit& hit) const { return cast(from, direction, length, skip, false, hit); }
bool Solids::shot(float3 from, float3 direction, float length, const Skip& skip, RayHit& hit) const { return cast(from, direction, length, skip, true, hit); }

bool Solids::cast(float3 from, float3 direction, float length, const Skip& skip, bool through, RayHit& hit) const {
    bool any = false;
    float nearest = length;
    if (geometry_->map) {
        const JPH::RayCast ray{geometry_->map_place.InversedRotationTranslation() * to_jolt(from), to_jolt(direction * length)};
        JPH::RayCastResult found;
        bool hits;
        if (through) {
            JPH::ClosestHitCollisionCollector<JPH::CastRayCollector> nearest_hit;
            geometry_->map->CastRay(ray, {}, {}, nearest_hit, SolidOnly(geometry_->see_through));
            if ((hits = nearest_hit.HadHit())) found = nearest_hit.mHit;
        } else {
            hits = geometry_->map->CastRay(ray, {}, found);
        }
        if (hits) {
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
        if (skip.skips(b) || well_clear(shapes_[b.shape], b.pose, from, direction, nearest)) continue;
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
