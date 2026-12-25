// Plain shapes that stand in for the Hunters and the weapons until their models are finished. They have
// the right size and proportions, so that how the game plays does not change when the models arrive.
#pragma once
#include <vector>

#include "core/quat.h"
#include "scene/slots.h"

namespace ph {

// A weapon with its grip at the origin, pointing along +Z.
struct StandInWeapon {
    std::vector<Piece> pieces;
    int magazine = -1;    // The piece that comes out when reloading.
    int pump = -1;        // The piece that is worked back and forth after each shot.
    float3 muzzle;        // Where shots leave.
    float3 port;          // Where empty cases come out, on the right side.
    float3 support;       // Where the left hand holds. The right hand holds the grip.
    float sight = 0;      // How far above the grip the eye looks along it.
    bool two_handed = false;
};

struct StandIns {
    explicit StandIns(Scene& scene);

    std::vector<StandInWeapon> weapons;  // One for each in weapon_table().

    // Body parts. Each starts at its joint and points along +Y, except those that say otherwise.
    struct Body {
        uint32_t pelvis, chest, neck, head, hat, upper_arm, forearm, hand, thigh, shin, boot;  // The boot points along +Z.
    } body;
    uint32_t cloth, vest, skin, leather, trousers;  // Materials.
    uint32_t sleeve;                                         // First person: a forearm that runs off the screen.
};

// How long the bones are, in metres. Together they make someone 1.8 m tall.
struct Bones {
    float hip = 0.94f, hip_apart = 0.10f, thigh = 0.45f, shin = 0.44f, ankle = 0.09f;
    float shoulder = 1.47f, shoulder_apart = 0.20f, upper_arm = 0.29f, forearm = 0.27f;
};

// Where the middle joint of an arm or a leg goes when its end reaches for `end`. It bends towards `way`.
// `end` is brought closer if it is out of reach.
float3 bend_to(float3 start, float3& end, float upper, float lower, float3 way);

// A shape that starts at `from` and points along +Y, turned to point at `to`.
inline float4x4 pointing(float3 from, float3 to) { return to_matrix(between({0, 1, 0}, normalize(to - from)), from); }

}  // namespace ph
