// What the few files that use Jolt Physics share. Nothing else should include this.
#pragma once
#include <Jolt/Jolt.h>

#include <Jolt/Core/Factory.h>
#include <Jolt/Physics/Collision/Shape/Shape.h>
#include <Jolt/RegisterTypes.h>

#include "sim/solids.h"

namespace ph {

inline JPH::Vec3 to_jolt(float3 v) { return {v.x, v.y, v.z}; }
inline JPH::Quat to_jolt(Quat q) { return JPH::Quat(q.x, q.y, q.z, q.w).Normalized(); }
inline float3 from_jolt(JPH::Vec3Arg v) { return {v.GetX(), v.GetY(), v.GetZ()}; }
inline Quat from_jolt(JPH::QuatArg q) { return {q.GetX(), q.GetY(), q.GetZ(), q.GetW()}; }

// Call this before anything else of Jolt's. Only the first call does something.
inline void start_jolt() {
    static const bool started = [] {
        JPH::RegisterDefaultAllocator();
        JPH::Factory::sInstance = new JPH::Factory();
        JPH::RegisterTypes();
        return true;
    }();
    (void)started;
}

// Centred on the origin, while a SolidShape stands on it.
JPH::RefConst<JPH::Shape> build_solid(const SolidShape& s, uint64_t user_data);
// The same for a part of the map, which may be uneven ground or have a shape of its own.
JPH::RefConst<JPH::Shape> build_part(const StaticSolid& s, uint64_t user_data);

}  // namespace ph
