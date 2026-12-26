// Players run by the computer. They fill empty places, so one person can play a full match, and they
// let tests play thousands of rounds. A bot only acts on what a person in its place could see or hear.
#pragma once
#include <array>
#include <map>
#include <memory>

#include "sim/match.h"
#include "sim/paths.h"

namespace ph {

class Bot {
public:
    Bot(std::shared_ptr<const Paths> paths, uint32_t seed, float skill = 0.5f) : paths_(std::move(paths)), random_(seed | 1), skill_(skill) {}
    Input think(const Match& match, int player);
    bool walking() const { return !path_.empty(); }  // Wants to be somewhere else.

private:
    void start_round(const Match& match, const Actor& me);
    void hunt(const Match& match, const Actor& me, Input& in);
    void hide(const Match& match, const Player& player, Input& in);
    // Walks along the path. Returns true once there.
    bool follow(const Match& match, const Actor& me, Input& in, bool sprint);
    // Metres of open way ahead without a bend or a stair.
    float straight_ahead(const Actor& me) const;
    // How far to turn from `way` to get past the objects in front, in radians. Paths only know the map.
    float way_round(const Match& match, const Actor& me, float3 way, float left) const;
    void go_to(const Match& match, const Actor& me, float3 where);
    // `kick` is how far the weapon has thrown the view, in degrees up and to the right. It pulls against that much.
    void look_at(float3 eye, float3 target, float quickness, float2 kick = {});
    float random() {
        random_ ^= random_ << 13;
        random_ ^= random_ >> 17;
        random_ ^= random_ << 5;
        return float(random_ >> 8) / 16777216.f;
    }

    std::shared_ptr<const Paths> paths_;
    uint32_t random_;
    float skill_;
    int round_ = -1, player_ = 0;
    float yaw_ = 0, pitch_ = 0;

    std::vector<float3> path_;
    size_t step_ = 0;
    float3 goal_;
    float3 last_at_;
    float3 stood_;                 // Where it last had its feet on something.
    float stuck_ = 0;
    float steer_ = 0, side_ = 1;   // Which side it goes round things on.
    size_t nearing_ = 0;           // The step it is getting nearer to,
    float nearest_ = 0;            // how near it has been,
    Tick nearer_ = 0;              // and when it last got nearer.
    Tick looked_ = 0, planned_ = 0;
    Tick next_slide_ = 0;
    float3 blocked_;               // Where it last could not get on,
    Tick blocked_at_ = 0;          // and when.

    // As a Hunter.
    struct Memory {
        float3 at;
        bool cleared = false;      // Shot it, and it was only scenery.
        float suspicion = 0;
        Tick when = 0;             // Last seen.
    };
    std::map<uint16_t, Memory> seen_;
    struct Heard {
        float3 at;
        float blur = 0;            // How far off that may be. 0 for none.
        Tick when = 0;
    };
    std::array<Heard, 6> heard_;   // The latest whistles.
    int whistles_heard_ = 0;
    float near_whistle(const Heard& whistle, float3 at) const;
    std::vector<float3> trail_;    // Where it has been, every few seconds.
    float3 somewhere_new(const Actor& me);
    uint16_t target_ = 0;
    Tick target_since_ = 0;
    Tick facing_since_ = 0;        // When it got to where it can see the target.
    Tick next_check_ = 0;
    int shots_at_target_ = 0;
    bool sure_ = false;            // The target has squeaked.
    float2 wobble_;
    bool kneels_ = false;          // Shoots at this target from one knee.
    bool resting_ = false;         // Lets the weapon come down before it goes on shooting.
    Tick glance_ = 0;              // When it next looks up at the ceilings and roofs, or since when it has.
    float3 last_known_;

    // As a Prop.
    enum class Plan { kChoose, kGo, kHold, kFlee } plan_ = Plan::kChoose;
    Tick plan_since_ = 0;
    float patience_ = 0;
    int health_ = 0;
    Tick whistled_ = 0;
    bool airy_ = false;            // Will freeze in the middle of a jump.
    bool pressed_ = false;         // Keys must come up between presses.
};

}  // namespace ph
