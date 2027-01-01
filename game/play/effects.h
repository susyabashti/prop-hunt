// Everything that is only for show: muzzle flashes, smoke, dust, splashes, sparkles, confetti, and the pieces a
// popped Prop leaves. Nothing here changes the match.
//
// Whatever happens to a living Prop must look the same on a decoy and on an ordinary object. So nothing here
// asks which of the three it is, and a caller must not tell.
#pragma once
#include <functional>
#include <vector>

#include "core/quat.h"
#include "play/pieces.h"
#include "play/smoke.h"
#include "render/sprites.h"
#include "scene/slots.h"
#include "sim/solids.h"

namespace ph {

// The squash and stretch of anything a Prop looks like, about its usual height.
struct Bounce {
    float stretch = 0, speed = 0;

    // A change of form: squashed to 0.85 of its height, then stretched to 1.12, then back to 1.
    void change_form() { stretch = -0.15f, speed = 4.9f; }
    // Each frame, with how fast it rises or falls in metres each second.
    void update(float rise, float seconds);
    float height() const { return 1 + stretch; }
};

class Effects {
public:
    // Finds what a small piece runs into on its way. Without it, pieces only know the floor they were given.
    using Ground = std::function<bool(float3 from, float3 to, float3& at, float3& normal)>;
    // How far light gets in a direction before a wall, up to `length`, and which way that wall faces. Without it,
    // flashes shine through everything.
    using Walls = std::function<float(float3 from, float3 direction, float length, float3& normal)>;

    explicit Effects(Scene& scene);
    // What bursts out of a decoy instead of confetti. The shape stands on the middle of its base, `size` large.
    struct Burst {
        uint32_t mesh = 0, material = 0;
        float3 size;
        enum Kind : uint8_t { kRound, kFlat, kLong, kLight } kind = kRound;  // How it comes to rest. A light one flutters down.
    };
    void learn(int burst, const Burst& what);

    // --- Weapons. `who` tells apart the barrels that get hot, and `weapon` is a place in weapon_table().
    void fire(int who, float3 muzzle, float3 along, int weapon);
    // Each frame for every gun on screen, so that smoke goes on rising from a hot barrel.
    void hold(int who, float3 muzzle, float3 along, float seconds);
    void eject(float3 port, float3 velocity, int weapon, float floor);
    void tracer(float3 from, float3 to);
    // A shot or a blow hits the map or an ordinary object. `mark` leaves a mark as large as that weapon makes in that material.
    void impact(float3 at, float3 normal, Material material, int weapon, bool mark);
    // A shot hits a Prop or a decoy. `form` is what it looks like, or -1 if that is not known.
    void hit(float3 at, float3 normal, Material material, int form = -1);

    // --- Props. `size` is the width, height and depth of the shape, and `base` the middle of its foot.
    // `smoke` is the colour of its cloud on the screen.
    void change_form(float3 base, float3 size, uint32_t smoke = 0xEFE3D2);
    // `push` is the way the last shot was going.
    void pop(float3 middle, int form, float3 push, float floor);
    // `burst` is a place among the PropPart::kBurst. One that was never learnt bursts into confetti, like the first.
    void pop_decoy(float3 middle, int form, float floor, int burst = 0);
    // `softened` is for players who chose "Soften flashes": it lights walls no more than a shot does.
    void bang(float3 at, float floor, bool softened = false);

    // --- The ground. `strength` runs from 0 to 1.
    // `room` is how far the water reaches from there. Rings end at its edge.
    void land(float3 at, float radius, float strength, Material ground, float room = 10);
    void splash(float3 at, float radius, float strength, float room = 10);
    // A little of the dust that a sliding body tears loose. Call it over and over on the way.
    void scrape(float3 at, float3 velocity, Material ground);

    // Someone walks through smoke and stirs it. Only for Hunters: for a Prop it would show where it runs.
    void stir(float3 at, float radius, float3 velocity) { smoke_.stir(at, radius, velocity); }

    void clear();
    // The picture jumps to another time. Only the marks on the map stay.
    void clear_air();
    void update(Scene& scene, float seconds, const Ground& ground = {}, const Walls& walls = {});

    int sprites() const { return int(motes_.size()); }
    int pieces() const { return int(bits_.size()); }

private:
    // One see-through square on its way through its life.
    struct Mote {
        int kind = PH_SPRITE_PUFF;
        float3 at, velocity, along = {0, 1, 0};
        float3 colour = {1, 1, 1}, glow;
        float opacity = 1, softness = 0.2f;
        float from = 0.1f, to = 0.1f;   // Half its width, at birth and once grown.
        float grown = 0.3f;             // The part of its life it grows for.
        float length = 0;               // Half its length, for those that follow a direction. 0 follows its speed.
        float drag = 0, fall = 0;       // Air resistance, and metres per second squared downwards.
        float curl = 0;                 // How much the air carries it about.
        float wears_from = 0.3f;        // The part of its life when it starts to wear away.
        float twinkle = 0;              // Flickers this many times a second.
        float age = 0, life = 1, seed = 0, turn = 0, spin = 0, floor = -1000;
        enum Lands : uint8_t { kInASpot, kInARing, kInNothing } lands = kInASpot;  // What a drop leaves where it falls.
    };
    // One solid piece.
    struct Bit {
        uint32_t mesh = 0, material = 0;
        float3 at, velocity, axis = {0, 1, 0};
        Quat turn;
        float spin = 0, size = 1, age = 0, life = 1, bounce = 0.35f, drag = 0, floor = -1000, pops_in = 0;
        enum Rest : uint8_t { kTumbles, kOnItsFace, kOnItsSide, kOnItsFoot } rest = kTumbles;
        float thick = 0.012f;           // How far its middle is from what it lies on, before it is scaled.
        float middle = 0;               // How high the middle is above the point that the shape is drawn around.
        bool paper = false, still = false, ends_in_glint = false;
        int with = -1;                  // A second shape in the same place, such as the brass foot of a shell.
        uint32_t with_material = 0;
    };
    struct Light {
        float3 at, from, colour;
        float reach = 5, age = 0, life = 0.05f, most = 1;
        GpuFlash flash = {};  // What the shaders get.
    };
    struct Barrel {
        int who = 0;
        float heat = 0, since = 10, owed = 0, clock = 0;
        float3 at;
        float speed = 0;
    };

    float random(float from, float to);
    float3 random_direction();
    float3 random_colour_near(float3 colour, float by);
    void add(Mote m);
    void add(const Bit& b);
    // `from` is a place that is surely not inside a wall. The light stops where one is in between. `most` is what it may
    // give a surface right in front of it, see GpuFlash.
    void light(float3 at, float3 from, float3 colour, float reach, float life, float most = 1);
    void find_walls(Light& l, const Walls& walls);
    void begin(const SmokeBurst& b, const Walls& walls);
    void glints(float3 middle, float3 reach, int count, float size, float speed, float life);
    void drops(float3 at, float3 way, float spread, int count, float size, float speed, float3 colour, float floor);
    void spill(float3 at, float size, float3 colour, float life);
    void confetti(float3 middle, float3 half, float mean, float floor);
    void burst_of(const Burst& what, float3 middle, float3 half, float mean, float floor);
    void pieces_of(int form, float3 middle, float3 reach, int count, float size, float3 push, float speed, float floor, float life);
    Barrel& barrel(int who);
    void move(Mote& m, float seconds);
    void move(Bit& b, float seconds, const Ground& ground);

    PieceShapes shapes_;
    Slots slots_;
    std::vector<Mote> motes_, born_;
    std::vector<Bit> bits_;
    std::vector<Light> lights_;
    std::vector<SmokeBurst> bursts_;  // They begin with the next update.
    Smoke smoke_;
    std::vector<Barrel> barrels_;
    std::vector<Burst> fillings_;     // By their place among the PropPart::kBurst. Those never learnt have no size.
    float clock_ = 0;
    uint32_t state_ = 0x2545F491u;
};

}  // namespace ph
