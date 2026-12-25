// Tracers, impact marks, dust, debris and confetti, made of simple solid shapes. They are for show
// only: nothing here changes the match.
#pragma once
#include <vector>

#include "core/quat.h"
#include "scene/slots.h"
#include "sim/solids.h"

namespace ph {

class Effects {
public:
    explicit Effects(Scene& scene);

    void tracer(float3 from, float3 to);
    void flash(float3 at, float3 direction);                      // At the muzzle of someone else's gun.
    void impact(float3 at, float3 normal, Material material, bool mark);
    void hit(float3 at, float3 normal, Material material);        // A Prop was hurt.
    void smoke(float3 at, float size);                            // A change of form.
    void burst(float3 at, float size, float floor, Material material);  // A Prop popped.
    void confetti(float3 at, float size, float floor);            // A decoy popped.
    void glare(float3 at);                                        // A flash went off.
    void clear();

    void update(Scene& scene, float seconds);

private:
    enum Kind { kPuff, kSmoke, kSpark, kFlash, kGlare, kTracer, kMark, kWood, kStone, kClay, kMetal, kGlass, kCloth, kPink, kTeal, kYellow, kKinds };
    struct Bit {
        Kind kind = kPuff;
        float3 at, velocity, axis = {0, 1, 0};
        float size = 1, age = 0, life = 1, spin = 0, angle = 0, floor = -1000;
        Quat turn;
    };
    static Kind debris_of(Material material);
    void add(const Bit& bit);
    float random(float from, float to);
    float3 random_direction();

    struct Style {
        uint32_t mesh = 0, material = 0;
        int most = 0;         // At once.
    };
    Style styles_[kKinds];
    Slots slots_;
    std::vector<Bit> bits_;   // Oldest first.
    uint32_t state_ = 0x2545F491u;
};

}  // namespace ph
