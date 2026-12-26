// The Hunters you see. Each has their own model, moved by HunterMotion, and carries a finished weapon. Where a model or
// a weapon is missing, stand-in shapes take its place, moved by the simpler motion in this file.
#pragma once
#include <array>
#include <memory>
#include <vector>

#include "net/client.h"
#include "play/hunter_motion.h"
#include "play/magazines.h"
#include "play/painted_weapons.h"
#include "play/stand_ins.h"

namespace ph {

// How one of the Hunters to choose from looks and moves. Without both, stand-in shapes are used.
struct HunterLook {
    std::shared_ptr<const Model> model;
    std::shared_ptr<const HunterMoves> moves;
};

class HunterFigures {
public:
    // `shapes` must outlive this. `most` can be seen at once. `carried` holds a model for each in weapon_table(), and
    // any of them, or all, may be missing. `mix` reads their finishes. Without it they stay plain.
    HunterFigures(Scene& scene, const StandIns& shapes, int most, const std::vector<HunterLook>& looks = {}, const std::vector<std::shared_ptr<const Model>>& carried = {}, PaintedWeapons::Mix mix = {});

    // Which of the looks a player has, and what is on their weapons. It may change at any time. `expected` says that they
    // may come into sight soon. Only the pictures of those, and of whoever is in sight, are kept in full.
    void wear(int player, size_t look, const Kit& kit = {}, bool expected = true);
    // Forgets how everyone was moving, because the picture jumps to another time.
    void start_afresh(Scene& scene);
    void leave_out(int player) { guises_[size_t(player)].expected = false; }
    // Something a Hunter did, to be seen on their figure.
    void act(const Event& event);
    // Each frame: everyone who can be seen. `ground` gives the height of the map under a point. Players walk through
    // each other, so a finished model fades where it comes too close to `eye`.
    void update(Scene& scene, const std::vector<Client::Figure>& figures, float seconds, const HunterMotion::Ground& ground = {}, const ShownInFull& in_full = {}, float3 eye = {0, 1e6f, 0});
    // Where this player's shots leave from. False if the figure is not showing.
    bool muzzle(int player, float3& at, float3& direction) const;
    // Where empty cases come out, and how fast.
    bool port(int player, float3& at, float3& velocity) const;
    // The old magazines that they let go of in the last update.
    const std::vector<Magazines::Falling>& let_go() const { return let_go_; }
    // For films: everyone sprints in this way.
    Sprint sprint = Sprint::kEither;

private:
    static constexpr uint32_t kNone = ~0u;
    struct Motion {
        bool showing = false;
        size_t seat = 0;        // Which set of puppets they use.
        uint32_t body = kNone, held = kNone;  // The puppets on show.
        std::unique_ptr<HunterMotion> own;    // How their model moves. The numbers from here to the shots are for stand-ins.
        size_t look = 0;
        float stride = 0;       // Where in the step they are, in radians.
        float moving = 0;       // 0 standing to 1 running.
        float air = 0, aim = 0, reload = 0, dazzled = 0, slide = 0;
        float reloading_for = 0;
        float since_shot = 10, since_swing = 10;
        float4x4 gun;           // The weapon, from where it is held.
        float4x4 gun_before;    // The same a frame ago.
        uint8_t weapon = 0;
    };
    // Both move the body and say where the weapon goes.
    void move_model(Scene& scene, const Client::Figure& f, Motion& m, float seconds, const HunterMotion::Ground& ground);
    void move_stand_in(Scene& scene, const Client::Figure& f, Motion& m, float seconds);
    void hold(Scene& scene, const Client::Figure& f, Motion& m, float seconds, const SkinChoice& finish);
    // `at` is where the weapon's model is.
    void drop_magazine(const Scene& scene, const Client::Figure& f, const Motion& m, float seconds, const float4x4& at);
    void keep_pictures(Scene& scene, const std::vector<Client::Figure>& figures, const ShownInFull& in_full);
    void leave(Scene& scene, Motion& m);
    // Puts one puppet on show in place of another.
    static void swap(Scene& scene, uint32_t& now, uint32_t wanted);

    const StandIns& shapes_;
    std::vector<StandInWeapon> weapons_;       // The sizes are those of the finished model where there is one.
    struct Finished {
        float3 grip;                           // Where it is held.
        std::array<int, 3> gear = {-1, -1, -1};  // Its nodes that move: `feed`, `action` and, for two magazines at once, `spare`.
        std::vector<uint32_t> puppets;         // One for each seat. Empty without a model.
    };
    std::vector<Finished> finished_;
    struct Body {
        std::shared_ptr<const HunterMoves> moves;
        uint32_t model = kNone;
        std::vector<uint32_t> puppets;         // The same.
    };
    std::vector<Body> bodies_;                 // By look.
    struct Guise {
        size_t look = 0;
        Kit kit;
        bool expected = false;
    };
    std::array<Guise, kMaxPlayers> guises_;
    PaintedWeapons painted_;
    std::vector<PaintedWeapons::Wanted> wanted_;
    std::vector<bool> taken_;                  // By seat.
    Slots slots_;
    std::array<Motion, kMaxPlayers> motion_;
    std::vector<Magazines::Falling> let_go_;
};

}  // namespace ph
