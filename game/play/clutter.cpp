#include "play/clutter.h"

#include "sim/jolt.h"

#include <Jolt/Core/JobSystemSingleThreaded.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyActivationListener.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Collision/CastResult.h>
#include <Jolt/Physics/Collision/ContactListener.h>
#include <Jolt/Physics/Collision/RayCast.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexHullShape.h>
#include <Jolt/Physics/Collision/Shape/CylinderShape.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
#include <Jolt/Physics/PhysicsSettings.h>
#include <Jolt/Physics/PhysicsSystem.h>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iterator>
#include <unordered_map>

#include "core/json.h"
#include "sim/map_file.h"

namespace ph {
namespace {

constexpr float kStep = 1.f / 120;         // Small things need short steps.
constexpr int kMostSteps = 12;             // In one frame. After a long wait they simply fall behind.
constexpr float kFastest = 9;              // Metres per second. More would only be a blur.
constexpr float kRollingDrag = 1.8f;       // How fast a rolling thing slows down, in metres per second, each second.
constexpr float kBrisk = 0.4f;             // From this speed on, somebody kicks things. Below it they only make room.
constexpr size_t kMostThings = 200;        // On one map.
constexpr size_t kMostStanding = 2000;     // Movers that stand still. Far more than a match has.
constexpr int kMostKnocks = 6;             // In one update.
constexpr float kFeet = 0.3f;              // Metres above the ground. Only feet move what somebody let go of.
constexpr float kFromTheHand = 0.7f;       // Seconds. Until then it falls past whoever let go of it.
constexpr float kInWater = 7;              // How fast water slows down what sinks in it, a second.

// What touches what: the things touch everything, and nothing else touches anything. But what somebody let go of is heavy,
// and sinks in water.
constexpr JPH::ObjectLayer kMap = 0, kStanding = 1, kWater = 2, kLoose = 3, kDropped = 4;
bool may_move(JPH::ObjectLayer layer) { return layer >= kLoose; }
bool touch(JPH::ObjectLayer a, JPH::ObjectLayer b) { return (may_move(a) || may_move(b)) && !(a == kWater && b == kDropped) && !(a == kDropped && b == kWater); }

class Layers : public JPH::BroadPhaseLayerInterface {
    JPH::uint GetNumBroadPhaseLayers() const override { return 2; }
    JPH::BroadPhaseLayer GetBroadPhaseLayer(JPH::ObjectLayer layer) const override { return JPH::BroadPhaseLayer(may_move(layer)); }
#if defined(JPH_EXTERNAL_PROFILE) || defined(JPH_PROFILE_ENABLED)
    const char* GetBroadPhaseLayerName(JPH::BroadPhaseLayer) const override { return "layer"; }
#endif
};
class LayerPairs : public JPH::ObjectLayerPairFilter {
    bool ShouldCollide(JPH::ObjectLayer a, JPH::ObjectLayer b) const override { return touch(a, b); }
};
class LayerAgainstTree : public JPH::ObjectVsBroadPhaseLayerFilter {
    bool ShouldCollide(JPH::ObjectLayer a, JPH::BroadPhaseLayer b) const override { return may_move(a) || b == JPH::BroadPhaseLayer(1); }
};

float bounce_of(Material m) {
    switch (m) {
        case Material::kRubber: return 0.6f;
        case Material::kGlass: case Material::kMetal: case Material::kIce: return 0.32f;
        case Material::kCeramic: case Material::kStone: return 0.25f;
        case Material::kFabric: case Material::kSnow: return 0.05f;
        default: return 0.28f;
    }
}
// How much of its bounce steel keeps on such a floor.
float hardness_of(Material m) {
    switch (m) {
        case Material::kFabric: case Material::kFlesh: case Material::kSnow: return 0.3f;
        case Material::kRubber: return 0.6f;
        case Material::kWood: return 0.8f;
        default: return 1;
    }
}

JPH::RefConst<JPH::Shape> build_thing(const ClutterKind& k) {
    const float3 half = k.size * 0.5f;
    const float least = min(half.x, min(half.y, half.z)), rounding = min(0.004f, least * 0.4f);
    if (k.shape == ClutterKind::Shape::kBall) {
        if (max(half.x, max(half.y, half.z)) < least * 1.03f) return new JPH::SphereShape((half.x + half.y + half.z) / 3);
        // A lemon rolls and lies like one. Points spread evenly over it, along a spiral from top to bottom.
        JPH::Array<JPH::Vec3> points;
        for (int i = 0; i < 96; ++i) {
            const float up = 1 - (float(i) + 0.5f) / 48, around = float(i) * 2.39996f, wide = sqrt(max(0.f, 1 - up * up));
            points.push_back(to_jolt(float3(wide * cos(around), up, wide * sin(around)) * half));
        }
        return JPH::ConvexHullShapeSettings(points, 0.001f).Create().Get();
    }
    if (k.shape == ClutterKind::Shape::kHull) {
        JPH::Array<JPH::Vec3> points;
        for (const float3& c : k.corners) points.push_back(to_jolt(c - float3(0, half.y, 0)));
        const JPH::Shape::ShapeResult made = JPH::ConvexHullShapeSettings(points, 0.0015f).Create();
        if (made.IsValid()) return made.Get();
    }
    if (k.shape == ClutterKind::Shape::kCylinder) return new JPH::CylinderShape(half.y, (half.x + half.z) / 2, rounding);
    return new JPH::BoxShape(to_jolt(half), rounding);
}

// How far a point is outside of a shape's outline seen from above, and the way out of it. 0 or less is inside.
float outside(const SolidShape& shape, const Pose& pose, float3 at, float3& out) {
    const Quat back = inverse(pose.turn);
    const float3 p = rotate(back, at - pose.position);
    const float2 half(shape.size.x * 0.5f, shape.size.z * 0.5f);
    float2 way;
    float far;
    if (shape.kind == SolidShape::Kind::kBox) {
        const float2 over(abs(p.x) - half.x, abs(p.z) - half.y);
        const float2 side(p.x < 0 ? -1.f : 1.f, p.z < 0 ? -1.f : 1.f);
        if (over.x > 0 && over.y > 0) far = length(over), way = {side.x * over.x / far, side.y * over.y / far};
        else if (over.x > over.y) far = over.x, way = {side.x, 0};
        else far = over.y, way = {0, side.y};
    } else {
        const float middle = length(float2(p.x, p.z));
        way = middle > 1e-4f ? float2(p.x / middle, p.z / middle) : float2(1, 0);
        far = middle - 1 / max(1e-4f, length(float2(way.x / half.x, way.y / half.y)));
    }
    out = rotate(pose.turn, {way.x, 0, way.y});
    out.y = 0;
    const float flat = length(out);
    out = flat > 1e-4f ? out / flat : float3(1, 0, 0);
    return far;
}

bool over_the_ground(const SolidShape& shape, const Pose& pose, float3 at) {
    const float up = at.y - pose.position.y;
    return up > -0.05f && up < shape.size.y + 0.03f;
}

}  // namespace

namespace {

// A file that is missing or empty is no failure, but `there` is false then.
bool read_json(const std::string& path, Json& json, bool& there, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(in)), {});
    there = !text.empty();
    std::string why;
    if (!there || Json::parse(text, json, why)) return true;
    return error = path + ": " + why, false;
}

bool numbers(const Json& j, float* to, size_t count) {
    if (j.size() != count) return false;
    for (size_t i = 0; i < count; ++i)
        if (!(abs(to[i] = j[i].as_float(NAN)) < 1000)) return false;
    return true;
}

std::string what_is_wrong(const std::string& path, const std::string& name, const char* why) { return path + ": " + name.substr(0, 40) + " " + why; }

}  // namespace

bool load_clutter_kinds(const std::string& content, std::vector<ClutterKind>& out, std::string& error) {
    const std::string folder = content + "/clutter/", list = folder + "clutter.json";
    Json what;
    bool there = false;
    if (!read_json(list, what, there, error)) return false;
    if (!there) return error = list + " is missing", false;
    const auto wrong = [&](const std::string& name, const char* why) { return error = what_is_wrong(list, name, why), false; };
    for (const Json& j : what["kinds"].items) {
        static const char* const shapes[] = {"ball", "box", "cylinder"};
        ClutterKind k;
        k.id = j["id"].text, k.model = folder + j["model"].text;
        if (k.id.empty() || j["model"].text.empty()) return wrong(k.id, "needs an id and a model");
        const auto shape = std::find(std::begin(shapes), std::end(shapes), j["shape"].text);
        if (shape == std::end(shapes)) return wrong(k.id, "has a shape that the game does not know");
        k.shape = ClutterKind::Shape(shape - std::begin(shapes));
        float size[3];
        if (!numbers(j["size"], size, 3) || min(size[0], min(size[1], size[2])) < 0.0005f || max(size[0], max(size[1], size[2])) > 1) return wrong(k.id, "needs a size of three numbers, at most a metre");
        k.size = {size[0], size[1], size[2]};
        k.grams = j["grams"].as_float(0);
        if (!(k.grams >= 0.1f && k.grams <= 20000)) return wrong(k.id, "needs a weight in grams");
        if (!find_material(j["material"].text, k.material)) return wrong(k.id, "has a material that the game does not know");
        k.flutters = j["flutters"].as_bool(false);
        out.push_back(std::move(k));
    }
    return true;
}

bool load_clutter(const std::string& content, MapId map, ClutterPlan& out, std::string& error) {
    out = {};
    const std::string places = content + "/maps/" + map_folder(map) + "/clutter.json";
    Json where;
    bool there = false;
    if (!read_json(places, where, there, error)) return false;
    if (!there) return true;
    if (!load_clutter_kinds(content, out.kinds, error)) return false;
    const auto wrong = [&](const std::string& path, const std::string& name, const char* why) { return error = what_is_wrong(path, name, why), false; };
    for (const Json& j : where["things"].items) {
        const std::string& id = j["id"].text;
        const auto kind = std::find_if(out.kinds.begin(), out.kinds.end(), [&](const ClutterKind& k) { return k.id == id; });
        if (kind == out.kinds.end()) return wrong(places, id, "is not in the list of kinds");
        ClutterThing t;
        t.kind = int(kind - out.kinds.begin());
        float at[3], turn[4];
        if (!numbers(j["at"], at, 3)) return wrong(places, id, "needs a place of three numbers");
        t.pose.position = {at[0], at[1], at[2]};
        if (!j["turn"]) {
            t.pose.turn = turned_by(radians(j["yaw"].as_float(0)));
        } else {
            if (!numbers(j["turn"], turn, 4)) return wrong(places, id, "needs a turn of four numbers");
            const Quat q{turn[0], turn[1], turn[2], turn[3]};
            if (abs(likeness(q, q) - 1) > 0.02f) return wrong(places, id, "has a turn that is not a rotation");
            t.pose.turn = unit(q);
        }
        out.things.push_back(t);
    }
    if (out.things.size() > kMostThings) return error = places + " has more than " + std::to_string(kMostThings) + " things", false;
    return true;
}

struct Clutter::World : JPH::ContactListener {
    const ClutterPlan& plan;
    Layers layers;
    LayerPairs pairs;
    LayerAgainstTree against_tree;
    JPH::TempAllocatorImplWithMallocFallback scratch{1 << 20};
    JPH::JobSystemSingleThreaded jobs{JPH::cMaxPhysicsJobs};
    JPH::PhysicsSystem system;
    std::vector<JPH::BodyID> loose;                // One for each thing, and then for what was let go of. Those may be missing.
    std::vector<int> kinds;                        // Theirs.
    std::vector<JPH::RefConst<JPH::Shape>> of_kind;
    std::vector<Pose> before, now;                 // The last two steps.
    std::vector<float> rushed;                     // Seconds until a rush of air or a foot can lift it again.
    std::vector<bool> wet;                         // It is in water.
    std::vector<StaticSolid> waters;
    struct Standing {
        SolidShape shape;
        Pose pose;
        JPH::BodyID body;                          // While it stands still and nothing is left inside of it.
        float resting = 0;                         // Seconds since it last moved.
        bool here = false;
    };
    std::unordered_map<uint32_t, Standing> others;
    // Shapes take a while to make, and most movers share theirs with others.
    std::vector<std::pair<SolidShape, JPH::RefConst<JPH::Shape>>> shapes;
    std::vector<Clutter::Knock> knocks;
    bool listening = false;
    float owed = 0;
    uint32_t dice = 0x9E3779B9;

    World(const std::vector<StaticSolid>& map, const ClutterPlan& p) : plan(p) {
        const auto most = JPH::uint(map.size() + p.things.size() + size_t(p.room) + kMostStanding);
        system.Init(most, 0, 4096, 2048, layers, against_tree, pairs);
        JPH::PhysicsSettings settings;
        // Meant for crates and people. These things are ten times smaller.
        settings.mPenetrationSlop = 0.001f;
        settings.mSpeculativeContactDistance = 0.004f;
        settings.mMinVelocityForRestitution = 0.5f;
        settings.mPointVelocitySleepThreshold = 0.02f;
        settings.mTimeBeforeSleep = 0.3f;
        system.SetPhysicsSettings(settings);
        system.SetGravity({0, -9.8f, 0});
        system.SetContactListener(this);
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        uint64_t number = 0;  // As in Solids, which has the same shapes.
        for (const StaticSolid& s : map) {
            JPH::BodyCreationSettings b(build_part(s, number++), centre(s.pose, s.shape.size.y), to_jolt(s.pose.turn), JPH::EMotionType::Static, s.material == Material::kWater ? kWater : kMap);
            b.mFriction = 0.7f;
            b.mUserData = JPH::uint64(s.material);
            if (s.material == Material::kWater) waters.push_back(s);
            bodies.CreateAndAddBody(b, JPH::EActivation::DontActivate);
        }
        for (const ClutterKind& k : p.kinds) of_kind.push_back(build_thing(k));
        for (const ClutterThing& t : p.things) {
            kinds.push_back(t.kind);
            loose.push_back(bodies.CreateAndAddBody(body(t.kind, t.pose, kLoose), JPH::EActivation::DontActivate));
        }
        system.OptimizeBroadPhase();
        for (const ClutterThing& t : p.things) before.push_back(t.pose);
        const size_t all = p.things.size() + size_t(p.room);
        loose.resize(all);
        kinds.resize(all);
        before.resize(all);
        now = before;
        rushed.assign(all, 0);
        wet.assign(all, false);
        listening = true;
    }

    JPH::BodyCreationSettings body(int kind, const Pose& pose, JPH::ObjectLayer layer) const {
        const ClutterKind& k = plan.kinds[size_t(kind)];
        JPH::BodyCreationSettings b(of_kind[size_t(kind)], centre(pose, k.size.y), to_jolt(pose.turn), JPH::EMotionType::Dynamic, layer);
        b.mOverrideMassProperties = JPH::EOverrideMassProperties::CalculateInertia;
        b.mMassPropertiesOverride.mMass = k.grams / 1000;
        b.mFriction = 0.55f;
        b.mRestitution = k.flutters ? 0 : bounce_of(k.material);
        b.mLinearDamping = k.flutters ? 3.f : 0.1f;
        b.mAngularDamping = k.flutters ? 2.f : 0.3f;
        b.mMaxLinearVelocity = kFastest * 1.3f;
        b.mMaxAngularVelocity = 45;
        b.mMotionQuality = JPH::EMotionQuality::LinearCast;
        return b;
    }

    static JPH::Vec3 centre(const Pose& p, float height) { return to_jolt(p.position + rotate(p.turn, {0, height * 0.5f, 0})); }
    const ClutterKind& kind(size_t i) const { return plan.kinds[size_t(kinds[i])]; }
    float height(size_t i) const { return kind(i).size.y; }
    bool missing(size_t i) const { return loose[i].IsInvalid(); }
    bool was_dropped(size_t i) const { return i >= plan.things.size(); }
    void take_away(size_t i) {
        if (missing(i)) return;
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        bodies.RemoveBody(loose[i]);
        bodies.DestroyBody(loose[i]);
        loose[i] = {};
    }
    float3 middle(size_t i) const { return now[i].position + rotate(now[i].turn, {0, height(i) * 0.5f, 0}); }
    float roll() {
        dice ^= dice << 13, dice ^= dice >> 17, dice ^= dice << 5;
        return float(dice >> 8) / 16777216.f;
    }

    void put(size_t i, const Pose& pose, JPH::EActivation activation) {
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        bodies.SetPositionAndRotation(loose[i], centre(pose, height(i)), to_jolt(pose.turn), activation);
        now[i] = pose;
    }
    void read(size_t i) {
        const JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        JPH::RVec3 at;
        JPH::Quat turn;
        bodies.GetPositionAndRotation(loose[i], at, turn);
        now[i].turn = from_jolt(turn);
        now[i].position = from_jolt(JPH::Vec3(at)) - rotate(now[i].turn, {0, height(i) * 0.5f, 0});
    }

    // How much of a push a thing takes on, if `grams` weighs as much as whatever pushes.
    float share(size_t i, float grams) const { return grams / (grams + kind(i).grams); }
    void kick(size_t i, float3 velocity, float spin) {
        const float speed = length(velocity);
        if (speed <= 1e-3f) return;
        velocity = velocity * min(1.f, kFastest / speed);
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        bodies.SetLinearAndAngularVelocity(loose[i], to_jolt(velocity), to_jolt(float3(velocity.z, roll() - 0.5f, -velocity.x) * spin));
        bodies.ActivateBody(loose[i]);
    }

    void step() {
        system.Update(kStep, 1, &scratch, &jobs);
        // What rolls has to stop some time. The physics has no word for that.
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        for (size_t i = 0; i < loose.size(); ++i) {
            if (missing(i) || !bodies.IsActive(loose[i])) continue;
            if (was_dropped(i)) sink(i);
            const ClutterKind& k = kind(i);
            if (k.shape == ClutterKind::Shape::kBox || k.shape == ClutterKind::Shape::kHull) continue;
            JPH::Vec3 going, turning;
            bodies.GetLinearAndAngularVelocity(loose[i], going, turning);
            if (std::fabs(going.GetY()) > 0.3f) continue;
            const float flat = length(float2(going.GetX(), going.GetZ())), spin = turning.Length();
            const float slower = flat > 0 ? max(0.f, 1 - kRollingDrag * kStep / flat) : 1, calmer = spin > 0 ? max(0.f, 1 - kRollingDrag * kStep / (spin * k.size.x * 0.5f)) : 1;
            bodies.SetLinearAndAngularVelocity(loose[i], {going.GetX() * slower, going.GetY(), going.GetZ() * slower}, turning * calmer);
        }
    }

    void sink(size_t i) {
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        const float3 size = kind(i).size, at = from_jolt(JPH::Vec3(bodies.GetPosition(loose[i])));
        const float3 lowest = at - float3(0, 0.5f * min(size.x, min(size.y, size.z)), 0);
        const auto around = std::find_if(waters.begin(), waters.end(), [&](const StaticSolid& s) {
            float3 out;
            return lowest.y > s.pose.position.y - 0.05f && lowest.y < s.pose.position.y + s.shape.size.y && outside(s.shape, s.pose, at, out) < 0;
        });
        const bool in = around != waters.end();
        JPH::Vec3 going, turning;
        bodies.GetLinearAndAngularVelocity(loose[i], going, turning);
        if (in && !wet[i] && going.GetY() < -0.8f && knocks.size() < size_t(kMostKnocks))
            knocks.push_back({{at.x, around->pose.position.y + around->shape.size.y, at.z}, Material::kWater, -going.GetY(), kind(i).grams});
        wet[i] = in;
        // A puddle is too shallow to slow anything down.
        if (in && around->shape.size.y > 0.05f) bodies.SetLinearAndAngularVelocity(loose[i], going * (1 - kInWater * kStep), turning * (1 - kInWater * kStep));
    }

    // Moves what is in the way of newcomers beside them, and lets it come to rest there before anyone sees it.
    void set_aside(const std::vector<const Clutter::Mover*>& newcomers) {
        std::vector<size_t> aside;
        for (size_t i = 0; i < loose.size(); ++i) {
            if (missing(i)) continue;
            const float reach = length(float2(kind(i).size.x, kind(i).size.z)) * 0.5f;
            Pose p = now[i];
            bool in_the_way = false;
            // Twice, since the way out of one may lead into another.
            for (int n = 0; n < 2; ++n)
                for (const Clutter::Mover* m : newcomers) {
                    const float3 at = p.position + rotate(p.turn, {0, height(i) * 0.5f, 0});
                    float3 out;
                    if (!over_the_ground(m->shape, m->pose, at)) continue;
                    const float far = outside(m->shape, m->pose, at, out);
                    if (far > reach) continue;
                    p.position = p.position + out * (reach + 0.01f - far) + float3(0, in_the_way ? 0 : 0.004f, 0);
                    in_the_way = true;
                }
            if (!in_the_way) continue;
            aside.push_back(i);
            put(i, p, JPH::EActivation::DontActivate);
        }
        if (aside.empty()) return;
        // Whatever else is on the move waits meanwhile.
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        struct Waiting {
            size_t thing;
            Pose pose;
            JPH::Vec3 velocity, spin;
        };
        std::vector<Waiting> waiting;
        for (size_t i = 0; i < loose.size(); ++i) {
            if (missing(i) || !bodies.IsActive(loose[i]) || std::find(aside.begin(), aside.end(), i) != aside.end()) continue;
            Waiting w{i, now[i], {}, {}};
            bodies.GetLinearAndAngularVelocity(loose[i], w.velocity, w.spin);
            waiting.push_back(w);
            bodies.DeactivateBody(loose[i]);
        }
        listening = false;
        for (size_t i : aside) bodies.SetLinearAndAngularVelocity(loose[i], JPH::Vec3::sZero(), JPH::Vec3::sZero()), bodies.ActivateBody(loose[i]);
        for (int n = 0; n < 90 && system.GetNumActiveBodies(JPH::EBodyType::RigidBody) > 0; ++n) step();
        for (size_t i = 0; i < loose.size(); ++i) {
            if (missing(i)) continue;
            if (bodies.IsActive(loose[i])) bodies.DeactivateBody(loose[i]);
            read(i);
            before[i] = now[i];
        }
        for (const Waiting& w : waiting) {
            put(w.thing, w.pose, JPH::EActivation::Activate);
            bodies.SetLinearAndAngularVelocity(loose[w.thing], w.velocity, w.spin);
            before[w.thing] = w.pose;
        }
        listening = true;
    }

    const JPH::Shape* shape_of(const SolidShape& s) {
        for (const auto& [known, shape] : shapes)
            if (known.kind == s.kind && known.size.x == s.size.x && known.size.y == s.size.y && known.size.z == s.size.z) return shape;
        return shapes.emplace_back(s, build_solid(s, 0)).second;
    }

    void stand(Standing& s) {
        JPH::BodyCreationSettings b(shape_of(s.shape), centre(s.pose, s.shape.size.y), to_jolt(s.pose.turn), JPH::EMotionType::Static, kStanding);
        b.mFriction = 0.6f;
        s.body = system.GetBodyInterfaceNoLock().CreateAndAddBody(b, JPH::EActivation::DontActivate);
    }
    // Whatever leaned on it falls.
    void leave(Standing& s) {
        if (s.body.IsInvalid()) return;
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        JPH::AABox around = bodies.GetTransformedShape(s.body).GetWorldSpaceBounds();
        around.ExpandBy(JPH::Vec3::sReplicate(0.05f));
        bodies.RemoveBody(s.body);
        bodies.DestroyBody(s.body);
        s.body = {};
        bodies.ActivateBodiesInAABox(around, {}, {});
    }

    // Shoves what one mover runs into. Returns whether anything is still inside of it.
    bool shove(const Clutter::Mover& m, float3 velocity) {
        const float speed = length(float2(velocity.x, velocity.z));
        const float wide = max(m.shape.size.x, m.shape.size.z) * 0.5f;
        bool inside = false;
        JPH::BodyInterface& bodies = system.GetBodyInterfaceNoLock();
        for (size_t i = 0; i < loose.size(); ++i) {
            if (missing(i)) continue;
            const float3 at = middle(i), gap = at - m.pose.position;
            const ClutterKind& k = kind(i);
            if (abs(gap.x) > wide + 1.6f || abs(gap.z) > wide + 1.6f || !over_the_ground(m.shape, m.pose, at)) continue;
            float3 out;
            const float reach = length(float2(k.size.x, k.size.z)) * 0.35f, far = outside(m.shape, m.pose, at, out);
            const float3 going = from_jolt(bodies.GetLinearVelocity(loose[i]));
            if (far > reach) {
                // The air behind someone who runs lifts leaves.
                if (!k.flutters || speed < 3 || far > 0.7f || rushed[i] > 0 || gap.y > 0.5f) continue;
                rushed[i] = 0.3f;
                const float much = 1 - far / 0.7f;
                kick(i, going + (out * 0.5f + velocity / speed * 0.6f + float3(0, 0.9f + 0.7f * roll(), 0)) * (speed * 0.4f * much), 6);
                continue;
            }
            // Feet pass over what lies there, stay beside it, or now and then catch it and send it a little way.
            if (m.walks && was_dropped(i)) {
                if (speed < kBrisk || far > 0 || gap.y > kFeet || rushed[i] > 0) continue;
                rushed[i] = kFromTheHand;
                kick(i, (velocity * (0.25f + 0.25f * roll()) + out * (speed * 0.2f) + float3(0, speed * 0.08f, 0)) * share(i, 5000), 5);
                continue;
            }
            inside = true;
            if (speed < kBrisk) {
                if (dot(going, out) < 0.5f) kick(i, {out.x * 0.7f, max(going.y, 0.f), out.z * 0.7f}, 4);
                continue;
            }
            // Along with them and out of their way, with a little hop. Never slower than whoever comes behind.
            if (dot(going - velocity, out) > 0.2f) continue;
            const float3 ahead = velocity / speed, across(-ahead.z, 0, ahead.x);
            const float side = dot(gap, across) + (roll() - 0.5f) * 0.1f < 0 ? -1.f : 1.f;
            float3 way = normalize(ahead * 0.7f + out * (0.5f + 0.3f * roll()) + across * (side * (0.3f + 0.4f * roll())));
            if (dot(way, out) < 0.3f) way = normalize(way + out * (0.4f - dot(way, out)));
            const float needed = (speed * dot(ahead, out) + 0.5f) / max(0.3f, dot(way, out));
            const float fast = max(needed, speed * (0.75f + 0.45f * roll()) + 0.4f) * share(i, 10000);
            kick(i, way * fast + float3(0, speed * (0.14f + 0.24f * roll()) * share(i, 2000), 0), 0.6f / max(0.02f, reach));
        }
        return inside;
    }

    // Called by the physics for every new contact.
    void OnContactAdded(const JPH::Body& a, const JPH::Body& b, const JPH::ContactManifold& m, JPH::ContactSettings& how) override {
        if (a.GetObjectLayer() == kMap || b.GetObjectLayer() == kMap) {
            const JPH::Body &floor = a.GetObjectLayer() == kMap ? a : b, &other = a.GetObjectLayer() == kMap ? b : a;
            if (other.GetObjectLayer() == kDropped) how.mCombinedRestitution *= hardness_of(Material(floor.GetUserData()));
        }
        if (!listening || knocks.size() >= size_t(kMostKnocks)) return;
        const JPH::RVec3 at = m.GetWorldSpaceContactPointOn1(0);
        const float speed = std::fabs((a.GetPointVelocity(at) - b.GetPointVelocity(at)).Dot(m.mWorldSpaceNormal));
        if (speed < 0.8f) return;
        const JPH::BodyID which = may_move(a.GetObjectLayer()) ? a.GetID() : b.GetID();
        const size_t i = size_t(std::find(loose.begin(), loose.end(), which) - loose.begin());
        if (i < loose.size() && !kind(i).flutters) knocks.push_back({from_jolt(JPH::Vec3(at)), kind(i).material, speed, kind(i).grams, was_dropped(i)});
    }
};

Clutter::Clutter(const std::vector<StaticSolid>& map, ClutterPlan plan) : plan_(std::move(plan)) {
    for (const ClutterThing& t : plan_.things) shown_.push_back(t.pose);
    shown_.resize(shown_.size() + size_t(plan_.room));
    moved_.assign(shown_.size(), false);
    if (shown_.empty()) return;
    start_jolt();
    world_ = std::make_unique<World>(map, plan_);
}
Clutter::~Clutter() = default;

void Clutter::expect(std::span<const SolidShape> shapes) {
    if (!world_) return;
    for (const SolidShape& s : shapes) world_->shape_of(s);
}

void Clutter::reset() {
    if (!world_) return;
    World& w = *world_;
    JPH::BodyInterface& bodies = w.system.GetBodyInterfaceNoLock();
    for (auto& [id, s] : w.others) w.leave(s);
    w.others.clear();
    for (size_t i = plan_.things.size(); i < shown_.size(); ++i) w.take_away(i);
    next_place_ = 0;
    for (size_t i = 0; i < plan_.things.size(); ++i) {
        const Pose& home = plan_.things[i].pose;
        bodies.SetLinearAndAngularVelocity(w.loose[i], JPH::Vec3::sZero(), JPH::Vec3::sZero());
        bodies.DeactivateBody(w.loose[i]);
        w.put(i, home, JPH::EActivation::DontActivate);
        w.before[i] = home;
        w.rushed[i] = 0;
    }
    w.knocks.clear();
    w.owed = 0;
}

void Clutter::update(float seconds, std::span<const Mover> movers) {
    if (!world_) return;
    World& w = *world_;
    JPH::BodyInterface& bodies = w.system.GetBodyInterfaceNoLock();
    for (float& r : w.rushed) r = max(0.f, r - seconds);
    for (auto& [id, s] : w.others) s.here = false;
    std::vector<const Mover*> newcomers;
    for (const Mover& m : movers) {
        auto [found, fresh] = w.others.try_emplace(m.id);
        World::Standing& s = found->second;
        const float3 step = m.pose.position - s.pose.position;
        // Nobody covers this much ground in a frame. They were out of sight in between.
        fresh = fresh || length(step) > max(0.5f, 25 * seconds);
        const bool changed = !fresh && (m.shape.kind != s.shape.kind || length(m.shape.size - s.shape.size) > 1e-4f);
        s.here = true;
        s.shape = m.shape;
        if (fresh) {
            w.leave(s);
            s.pose = m.pose;
            s.resting = 1;
            newcomers.push_back(&m);
            if (!m.walks) w.stand(s);
            continue;
        }
        // A Prop that waits sways a little. That moves nothing, or the things beside it would give it away.
        const float3 velocity = seconds > 0 ? step / seconds : float3();
        const bool still = length(step) < 0.004f + 0.05f * seconds && abs(likeness(m.pose.turn, s.pose.turn)) > 0.998f && !changed;
        if (still && !s.body.IsInvalid()) continue;
        w.leave(s);
        s.resting = still ? s.resting + seconds : 0;
        s.pose = m.pose;
        const bool inside = w.shove(m, velocity);
        if (!m.walks && !inside && s.resting > 0.1f) w.stand(s);
    }
    for (auto s = w.others.begin(); s != w.others.end();) {
        if (s->second.here) {
            ++s;
            continue;
        }
        w.leave(s->second);
        s = w.others.erase(s);
    }
    if (!newcomers.empty()) w.set_aside(newcomers);

    std::fill(moved_.begin(), moved_.end(), false);
    if (stirring() == 0) {
        w.owed = 0;
    } else {
        w.owed = min(w.owed + seconds, kStep * float(kMostSteps));
        while (w.owed >= kStep) {
            w.owed -= kStep;
            w.step();
            for (size_t i = 0; i < shown_.size(); ++i) {
                if (w.missing(i)) continue;
                w.before[i] = w.now[i];
                if (bodies.IsActive(w.loose[i]) || w.owed < kStep) w.read(i);
                // One that fell out of the world stays where it was last seen.
                if (w.now[i].position.y < -50) bodies.DeactivateBody(w.loose[i]);
            }
        }
    }
    const float along = w.owed / kStep;
    for (size_t i = 0; i < shown_.size(); ++i) {
        const Pose at{mix(w.before[i].position, w.now[i].position, along), blend(w.before[i].turn, w.now[i].turn, along)};
        moved_[i] = length(at.position - shown_[i].position) > 1e-6f || abs(likeness(at.turn, shown_[i].turn)) < 0.9999999f;
        shown_[i] = at;
    }
}

void Clutter::shot(float3 from, float3 direction, float length, float force) {
    if (!world_) return;
    World& w = *world_;
    const JPH::RRayCast ray{to_jolt(from), to_jolt(direction * length)};
    JPH::RayCastResult hit;
    struct : JPH::ObjectLayerFilter {
        bool ShouldCollide(JPH::ObjectLayer layer) const override { return may_move(layer); }
    } only;
    if (!w.system.GetNarrowPhaseQueryNoLock().CastRay(ray, hit, {}, only)) return;
    const size_t i = size_t(std::find(w.loose.begin(), w.loose.end(), hit.mBodyID) - w.loose.begin());
    if (i >= w.loose.size()) return;
    w.kick(i, (direction + float3(0, 0.3f + 0.3f * w.roll(), 0)) * (force / (w.kind(i).grams / 1000 + 0.05f)), 8);
}

void Clutter::burst(float3 at, float reach, float speed) {
    if (!world_) return;
    World& w = *world_;
    for (size_t i = 0; i < shown_.size(); ++i) {
        if (w.missing(i)) continue;
        const float3 gap = w.middle(i) - at;
        const float far = ph::length(gap);
        if (far > reach) continue;
        const float3 flat(gap.x, 0, gap.z);
        const float3 out = ph::length(flat) > 0.01f ? normalize(flat) : float3(1, 0, 0);
        const float much = speed * (1 - 0.8f * far / reach) * w.share(i, 1200);
        w.kick(i, (out + float3(0, 0.5f + 0.5f * w.roll(), 0)) * much, 5);
    }
}

int Clutter::drop(const Drop& what) {
    World& w = *world_;
    const int place = next_place_;
    next_place_ = (next_place_ + 1) % plan_.room;
    const size_t i = plan_.things.size() + size_t(place);
    w.take_away(i);
    w.kinds[i] = what.kind;
    JPH::BodyCreationSettings b = w.body(what.kind, what.pose, kDropped);
    const float3 middle = from_jolt(JPH::Vec3(b.mPosition)), way = middle - what.from;
    const float far = length(way);
    struct : JPH::ObjectLayerFilter {
        bool ShouldCollide(JPH::ObjectLayer layer) const override { return layer == kMap || layer == kStanding; }
    } walls;
    JPH::RayCastResult hit;
    if (far > 0.01f && w.system.GetNarrowPhaseQueryNoLock().CastRay({to_jolt(what.from), to_jolt(way)}, hit, {}, walls)) b.mPosition += to_jolt(way * (max(0.f, hit.mFraction - 0.05f / far) - 1));
    // The physics counts the speed of the centre of its weight.
    const float3 heart = rotate(what.pose.turn, from_jolt(b.GetShape()->GetCenterOfMass()));
    const float3 velocity = what.velocity + cross(what.spin, heart);
    const float speed = length(velocity), spin = length(what.spin);
    b.mLinearVelocity = to_jolt(velocity * min(1.f, kFastest / max(speed, 1e-3f)));
    b.mAngularVelocity = to_jolt(what.spin * min(1.f, 40 / max(spin, 1e-3f)));
    w.loose[i] = w.system.GetBodyInterfaceNoLock().CreateAndAddBody(b, JPH::EActivation::Activate);
    w.rushed[i] = kFromTheHand;
    w.wet[i] = false;
    if (w.missing(i)) return place;
    w.read(i);
    w.before[i] = shown_[i] = w.now[i];
    return place;
}

const Pose* Clutter::dropped(int place) const {
    const size_t i = plan_.things.size() + size_t(place);
    return world_ && !world_->missing(i) ? &shown_[i] : nullptr;
}

int Clutter::stirring() const { return world_ ? int(world_->system.GetNumActiveBodies(JPH::EBodyType::RigidBody)) : 0; }

const std::vector<Clutter::Knock>& Clutter::knocks() const {
    static const std::vector<Knock> none;
    return world_ ? world_->knocks : none;
}

std::vector<Clutter::Knock> Clutter::take_knocks() {
    return world_ ? std::exchange(world_->knocks, {}) : std::vector<Knock>();
}

}  // namespace ph
