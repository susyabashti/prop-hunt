// Small loose things that lie about on a map, such as apples, coins and leaves. They scatter when somebody runs past
// or shoots. They are only for the eye: every player's machine moves its own, the server knows nothing about them, and
// they never stop a step or a shot. docs/architecture/content-pipeline.md describes the files.
#pragma once
#include <memory>
#include <span>
#include <string>
#include <vector>

#include "sim/forms.h"

namespace ph {

struct ClutterKind {
    enum class Shape : uint8_t { kBall, kBox, kCylinder };
    std::string id, model;            // `model` is a file.
    Shape shape = Shape::kBox;
    float3 size;
    float grams = 100;
    Material material = Material::kWood;
    bool flutters = false;            // Leaves and paper: slow to fall, and a rush of air lifts them.
};

struct ClutterThing {
    int kind = 0;
    Pose pose;                        // At rest, from the centre of its base.
};

struct ClutterPlan {
    std::vector<ClutterKind> kinds;
    std::vector<ClutterThing> things;
};

// The things of one map. A map may have none. On failure returns false, and `error` says which part is wrong.
bool load_clutter(const std::string& content, MapId map, ClutterPlan& out, std::string& error);

class Clutter {
public:
    // Something that shoves the things aside: a Hunter, or anything that looks like a prop.
    struct Mover {
        uint32_t id = 0;              // Stays the same for as long as it is on show.
        SolidShape shape;
        Pose pose;
        bool walks = false;           // A Hunter. Everything else also stops what rolls against it, once it stands still.
    };
    // One of the things hit something, hard enough to hear.
    struct Knock {
        float3 at;
        Material material = Material::kWood;
        float speed = 0, grams = 0;
    };

    // `map` holds the solid parts that they lie on and bounce off.
    Clutter(const std::vector<StaticSolid>& map, ClutterPlan plan);
    ~Clutter();

    // Puts everything back where it began.
    void reset();
    // Once a frame, with everything that is on show. Something that was not there a frame ago makes no stir: what lies in
    // its place is beside it from the start, in the same way for a Prop, a decoy and an ordinary object.
    void update(float seconds, std::span<const Mover> movers);
    // A bullet, up to where the map stops it, and what flies away from a hit or a bang.
    void shot(float3 from, float3 direction, float length, float force);
    void burst(float3 at, float reach, float speed);

    int size() const { return int(plan_.things.size()); }
    const ClutterKind& kind(int thing) const { return plan_.kinds[size_t(plan_.things[size_t(thing)].kind)]; }
    const std::vector<ClutterKind>& kinds() const { return plan_.kinds; }
    // Where it is on screen, and whether that is new since the last update.
    const Pose& pose(int thing) const { return shown_[size_t(thing)]; }
    bool moved(int thing) const { return moved_[size_t(thing)]; }
    // How many are on the move.
    int stirring() const;
    std::vector<Knock> take_knocks();

private:
    struct World;
    ClutterPlan plan_;
    std::vector<Pose> shown_;
    std::vector<bool> moved_;
    std::unique_ptr<World> world_;    // Null when there is nothing to move.
};

}  // namespace ph
