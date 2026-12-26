// How hanging cloth sways in the wind, and how it swings when someone brushes past. Like grass.h, this is compiled
// into the shaders, the C++ tests and the page where the movement is approved.
//
// Each corner of a cloth knows its slack: how many metres of it hang free of what holds it, 0 where it is tied. Wind is
// told as how far cloth leans for each metre of slack. Cloth moves along its own normal, so both of its sides stay
// together. Slack below zero belongs to cloth that hangs against a wall and can only move away from it.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

#define PH_CLOTH_MOST 0.55f   // Cloth never leans further than this.
#define PH_BRUSH_LASTS 2.6f   // Seconds until the swing after a brush has died away.
#define PH_BRUSH_REACH 1.15f  // How far from a body cloth still feels it go past.
#define PH_CLOTH_STEP 0.12f   // How far apart the lean is looked at to find how cloth is bent.

// A breeze in slow gusts, with ripples that run along with it. There is more of it higher up.
PH_FN float3 cloth_breeze(float3 at, float seconds) {
    float gust = (0.6f + 0.4f * sin(at.x * 0.21f + at.z * 0.17f - seconds * 0.7f)) * (1.f + 0.12f * clamp(at.y, 0.f, 8.f));
    float ripple = sin(at.x * 1.6f + at.z * 1.3f + at.y * 0.9f - seconds * 2.2f);
    float flutter = sin(at.x * 3.7f - at.z * 3.1f + at.y * 2.6f - seconds * 5.1f);
    float along = 0.07f + 0.12f * ripple + 0.05f * flutter;
    return float3(along * 0.8f, 0.12f * sin(at.x * 2.3f + at.z * 1.9f - seconds * 2.6f) + 0.04f * flutter, along * 0.6f) * gust;
}

// The swing after something went past. `place` is where its foot was, and how many seconds ago. `push` is how hard it
// pushed the way it was going, in x and z, and outwards, in y, and in w how tall it is. All 0 for none.
PH_FN float3 cloth_brush(float3 at, float4 place, float4 push) {
    float3 away = float3(at.x - place.x, at.y - clamp(at.y, place.y, place.y + push.w), at.z - place.z);
    float far = length(away) + 1e-4f, since = max(place.w - far * 0.1f, 0.f);  // Cloth further away follows a little later.
    float felt = (1.f - smoothstep(0.35f, PH_BRUSH_REACH, far)) * (1.f - smoothstep(PH_BRUSH_LASTS * 0.6f, PH_BRUSH_LASTS, place.w));
    return (float3(push.x, 0.f, push.z) + away * (push.y / far)) * (felt * exp(-1.7f * since) * sin(5.4f * since));
}

// How far cloth leans along its normal for each metre of slack.
PH_FN float cloth_lean(float3 normal, float slack, float3 wind) {
    float lean = dot(normal, wind);
    lean *= PH_CLOTH_MOST / (PH_CLOTH_MOST + abs(lean));
    return slack < 0.f ? 0.5f * (lean + sqrt(lean * lean + 0.002f)) : lean;
}

PH_FN float3 cloth_moved(float3 normal, float slack, float lean) { return normal * (lean * abs(slack)); }

// Two directions that lie in the cloth. The second is cross(normal, cloth_along(normal)).
PH_FN float3 cloth_along(float3 normal) {
    return normalize(abs(normal.y) < 0.9f ? float3(normal.z, 0.f, -normal.x) : float3(0.f, -normal.z, normal.y));
}

// The normal of cloth that leans. `along` and `across` lie in the cloth, and `lean_along` and `lean_across` are its lean
// PH_CLOTH_STEP that way. What hangs straight down turns as it leans, and ripples turn it as well.
PH_FN float3 cloth_normal(float3 normal, float3 along, float3 across, float slack, float lean, float lean_along, float lean_across) {
    float3 down = normal * normal.y - float3(0.f, 1.f, 0.f);
    float bend = abs(slack) / PH_CLOTH_STEP;
    return normalize(normal - down * lean - along * ((lean_along - lean) * bend) - across * ((lean_across - lean) * bend));
}

PH_SHARED_END
