// The Hunters you see, built from stand-in shapes and moved by hand-written motion: they walk, aim,
// reload, swing and shield their eyes. They carry finished weapons as soon as there are any. The Hunters' own models
// and animations will take over from this file.
#pragma once
#include <array>
#include <memory>
#include <vector>

#include "net/client.h"
#include "play/stand_ins.h"

namespace ph {

class HunterFigures {
public:
    // `shapes` must outlive this. `most` can be seen at once. `carried` holds a model for each in weapon_table(), and
    // any of them, or all, may be missing.
    HunterFigures(Scene& scene, const StandIns& shapes, int most, const std::vector<std::shared_ptr<const Model>>& carried = {});

    // Something a Hunter did, to be seen on their figure.
    void act(const Event& event);
    // Each frame: everyone who can be seen.
    void update(Scene& scene, const std::vector<Client::Figure>& figures, float seconds);
    // Where this player's shots leave from. False if the figure is not showing.
    bool muzzle(int player, float3& at, float3& direction) const;
    // Where empty cases come out, and how fast.
    bool port(int player, float3& at, float3& velocity) const;

private:
    struct Motion {
        bool showing = false;
        int seat = -1;          // Which set of finished weapons they use.
        float stride = 0;       // Where in the step they are, in radians.
        float moving = 0;       // 0 standing to 1 running.
        float air = 0, aim = 0, reload = 0, dazzled = 0;
        float reloading_for = 0;
        float since_shot = 10, since_swing = 10;
        float4x4 gun;
        uint8_t weapon = 0;
    };
    void draw(Scene& scene, const Client::Figure& f, Motion& m, float seconds);
    void leave(Scene& scene, Motion& m);

    const StandIns& shapes_;
    std::vector<StandInWeapon> weapons_;       // The sizes are those of the finished model where there is one.
    struct Finished {
        float3 grip;                           // Where it is held.
        std::vector<uint32_t> puppets;         // One for each seat. Empty without a model.
    };
    std::vector<Finished> finished_;
    std::vector<bool> taken_;                  // By seat.
    Slots slots_;
    std::array<Motion, kMaxPlayers> motion_;
};

}  // namespace ph
