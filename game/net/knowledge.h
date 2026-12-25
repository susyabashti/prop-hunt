// Decides what each player may know. In most shooters a cheat that reads the game's memory shows
// enemies through walls. Here it would end the game, because it could show which barrel is a person.
// So everything a Hunter's machine receives comes through here, and:
//   - a loose object, a decoy and a living Prop are described in exactly the same way;
//   - an object is only sent once the Hunter could possibly see it, whichever of the three it is;
//   - object numbers are made up for each Hunter, and an object that moved while out of sight comes
//     back under a new number, while the old one stays where it was last seen until the Hunter looks;
//   - sounds have a place, slightly blurred, and never say which object or player made them.
#pragma once
#include <memory>

#include "net/view.h"

namespace ph {

struct Region {
    float3 lo, hi;
};

// Tells what cannot possibly be seen because walls are in the way.
class Sight {
public:
    explicit Sight(const Map& map);
    // False only if no line from anywhere in `eyes` to anywhere in `thing` gets past the walls. Openings
    // narrower than half a metre may be missed, so a map must not rely on seeing through those.
    bool may_see(const Region& eyes, const Region& thing) const;

private:
    struct Wall {
        float3 middle, half;
        Quat back;
        bool straight;
        Region around;
    };
    static bool blocks(const Wall& wall, float3 from, float3 to);
    std::vector<Wall> walls_;
};

class Knowledge {
public:
    Knowledge(std::shared_ptr<const Sight> sight, uint32_t seed) : sight_(std::move(sight)), random_(seed | 1) {}

    // Fills in what `viewer` is shown now. `base` is what their machine is known to have, and `most`
    // is how many objects may differ from it, which keeps every message small.
    void look(const Match& match, int viewer, const View& base, int most, View& out);
    // The events of the last step that `viewer` may learn about, trimmed to what they may know.
    void listen(const Match& match, int viewer, std::vector<Event>& out);

private:
    struct Known {
        SeenObject seen;       // As sent. Its id is the made up one.
        uint16_t real = 0;     // 0 once it has moved away unseen.
        bool still_there = false;
    };
    // Things that were out of sight from one small part of the map. They need no second look until
    // the Hunter or the thing has moved.
    struct Unseen {
        uint16_t real = 0;
        GridPose pose;
        Tick when = 0;
        uint32_t stand = 0;    // Where the Hunter was, as counted by stand_.
    };
    void look_as_hunter(const Match& match, int viewer, const View& base, int most, View& out);
    uint16_t new_alias();
    uint32_t random_bits();

    std::vector<Known> known_;
    std::shared_ptr<const Sight> sight_;
    std::vector<Unseen> unseen_;
    Region eyes_;
    uint32_t stand_ = 0;       // Goes up when the Hunter gets to another small part of the map.
    uint32_t random_;
    uint32_t blur_ = 1;        // Changes each round.
    int round_ = -1;
};

}  // namespace ph
