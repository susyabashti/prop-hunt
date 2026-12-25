// How grass sways, and how it parts around whatever stands or moves in it. Like sprites.h, this is compiled into
// the shaders, the C++ tests and the page where effects are approved.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

// Moves a point of a blade sideways and keeps the blade's length, by letting it dip as it leans.
PH_FN float3 grass_lean(float height, float x, float z) {
    float far = sqrt(x * x + z * z), most = height * 0.94f;
    float k = far > most ? most / far : 1.f;
    far = far * k;
    return float3(x * k, sqrt(max(height * height - far * far, 0.f)) - height, z * k);
}

// How far a gentle breeze moves a point. `height` is how high it is above the root.
PH_FN float2 grass_breeze(float3 at, float height, float seconds) {
    float gust = 0.6f + 0.4f * sin(at.x * 0.35f + at.z * 0.22f - seconds * 0.9f);
    float bend = height * height * 0.55f * gust;
    return float2(bend * (0.7f * sin(seconds * 1.7f + at.x * 1.3f + at.z * 0.7f) + 0.3f * sin(seconds * 4.3f + at.x * 5.1f)),
                  bend * (0.6f * cos(seconds * 1.4f + at.z * 1.5f) + 0.3f * sin(seconds * 3.7f + at.z * 4.7f)));
}

// How far one thing pushes it. `push` is the middle of its foot, and how wide it is from there. Everything parts
// grass in the same way: a Hunter, a living Prop, a decoy and an ordinary object.
PH_FN float2 grass_push(float3 at, float height, float4 push) {
    float dx = at.x - push.x, dz = at.z - push.z, far = sqrt(dx * dx + dz * dz) + 1e-4f;
    float over = saturate(1.f - (push.y - (at.y - height)) / 0.4f);  // Not while it is up in the air.
    float amount = over * (1.f - smoothstep(push.w * 0.75f, push.w * 1.15f + 0.16f, far)) * (push.w > 0.f ? 1.f : 0.f);
    float bend = amount * height * 1.1f * saturate(height * 9.f);
    return float2(dx / far * bend, dz / far * bend);
}

PH_SHARED_END
