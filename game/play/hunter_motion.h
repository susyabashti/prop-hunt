// How a Hunter moves, as everyone else sees them. It turns what the match says about a Hunter (where they are,
// how fast they go, where they look, what they just did) into the pose of their model.
//
// The clips come from content/characters/<id>-moves.glb, which art/characters/moves makes. This class picks them,
// blends them and keeps the feet on the ground.
#pragma once
#include <array>
#include <functional>
#include <memory>
#include <string>

#include "anim/clip.h"
#include "assets/model.h"
#include "core/quat.h"
#include "net/client.h"
#include "play/let_go.h"
#include "play/sprints.h"

namespace ph {

// Every movement of one Hunter, laid out to be looked up quickly. All who play this Hunter share it.
struct HunterMoves;

// `model` is the Hunter and `moves` the file with the clips. Null if something is missing, and `error` says what.
std::shared_ptr<const HunterMoves> read_hunter_moves(const Model& model, const Model& moves, std::string& error);

// The turns of all bones, each seen from its parent, and what else a clip says about the moment.
struct HunterPose {
    static constexpr int kBones = 55;
    // After the bones: how far the chest and the head are turned away from the quiet stand, and the left hand seen from the weapon.
    static constexpr int kChest = 55, kHead = 56, kLeftHand = 57, kParts = 58;

    std::array<Quat, kParts> turn;
    float3 hips, weapon, left_hand;
    float both = 0;  // 1 when the left hand holds the weapon too.
};

class HunterMotion {
public:
    // The height of the ground under a point in the world, for feet on stairs. Leave it out for flat ground.
    using Ground = std::function<float(float3)>;

    explicit HunterMotion(std::shared_ptr<const HunterMoves> moves);

    // Something this Hunter did. Call it before the update of the frame that shows it.
    void act(const Event& event);
    // Always sprint in this way with a long weapon.
    void sprint_like(Sprint way) { sprints_.like = way; }
    // Once a frame while they can be seen.
    void update(const Client::Figure& figure, float seconds, const Ground& ground = {});
    // They went out of sight. The next update shows them as they are by then, without blending.
    void forget() { now_ = State(); }

    // The pose for the Hunter's model, and where that model goes.
    const Stance& stance() const { return stance_; }
    float4x4 place() const { return to_matrix(turned_by(now_.facing), now_.at); }
    // Where the weapon goes, seen from the model. It is for the origin and axes of the weapon's own file.
    const float4x4& weapon() const { return weapon_place_; }
    // The parts of it that move, seen from there: `feed`, the magazine or shell, and `action`, what goes back and forth.
    const std::array<Joint, 3>& gear() const { return gear_; }
    // Whether they let go of the old magazine in the last update. A clip says so with `magazine-drop`. Its place is seen from
    // the weapon, and its speed is what the hands do. That of the weapon itself comes on top.
    bool let_go(LetGo& magazine) const;
    // Between that and `pouch` or `swap`, when the next one is in the hand or in the weapon, there is none to be seen.
    bool has_magazine() const { return !without_; }
    // In a fast reload the next one can be in the hand while the old one is still in the weapon. Until `swap` that is `spare`.
    bool has_spare() const { return spare_; }

private:
    struct Foot {
        float3 at, from;           // In the world.
        Quat turn, from_turn;
        float3 slip;               // What is left of a sudden change, fading.
        Quat slip_turn;
        float stepping = -1;       // Seconds into a step, or negative while it stands.
        float lift = 0;            // Of the ground under it, above where the Hunter is.
        bool led = false;          // It goes where the clip takes it, down to one knee or up again.
    };
    enum class Doing : uint8_t { kNothing, kDraw, kSwing, kReload, kShellsStart, kShell, kShellsEnd };
    struct State {
        bool fresh = true;
        float3 at;
        float facing = 0, pitch = 0;
        float3 going;              // Their speed, smoothed. In the world.
        float hips_behind = 0;     // How far the hips still have to turn to face the front, when standing.
        bool turning = false;
        float still_facing = 0;    // Seconds since they last looked somewhere else.

        float clock = 0;           // For the living loop.
        float calm = 0, relaxed = 0;
        float stride = 0;          // Where in the stride they are, from 0 to 1.
        bool backwards = false;
        float back = 0;
        float moving = 0, sprinting = 0;
        float raised = 0;          // How far the weapon is up beside the head.
        bool raise = false;        // That is where it goes in this sprint.
        bool reaching = false;     // The left hand is on its way to the weapon or from it,
        std::array<Quat, 3> left_arm;  // and this is how the arm was bent a frame ago.
        float swinging = 0;        // How far the arms have given up the stance for the stride.

        bool sliding = false;
        float slide = 0;           // How much of them is in the slide,
        float slide_arms = 0;      // and of their arms, which are slower.
        float slide_for = 0;       // Seconds since they went down.
        float slid = 0;            // Metres on the ground so far.
        float risen = -1;          // Metres since they began to get up, or negative,
        float rising_for = 0;      // and seconds.
        int pushed = 0;            // The side of the foot that pushed off.
        float both_hands = 0;      // How far they need both hands for a reload, or to draw.
        float slide_way = 0;       // Where the hips point, to the left of where they look.
        float slope = 0;           // Of the ground they slide on, along the way. Up is positive.
        bool to_a_knee = false;    // Out of this slide they come up only as far as the crouch.

        float crouch = 0;          // How far they are down, from standing to one knee,
        float crouch_speed = 0;    // and how fast that changes.
        int knee = 0;              // The side of the foot ahead while they kneel. The other knee is on the ground.
        float other_way = 0;       // After kneeling with the right foot ahead: how much of them still stands like that.
        float shuffle = 0;         // The knee is off the ground, for as long as the feet need to turn.

        float swim = 0;            // How much of them the water carries.
        float kick = 0;            // Where in the kick of the legs they are, from 0 to 1,
        float stroke = 0;          // and in that of the free arm.
        float2 lean;               // How far they lie on the water, in radians: to the left and ahead.
        float flat = 0;            // How far the legs kick behind them and no longer tread water.
        float free_arm = 0;        // How far the left hand has let go of the weapon to swim.

        float air = 0, air_for = 0, landed_for = 10, landed_hard = 0, falling = 0;
        bool jumped = false;
        bool standing = false;     // The feet are planted.
        std::array<Foot, 2> feet;

        float tired = 0, panting = 0;  // Out of breath, and how many breaths they took like that.

        float aim = 0, dazzled = 0, dazzled_for = 0;
        std::array<float, 3> shots = {10, 10, 10};  // Seconds since the last ones, newest first.
        uint8_t weapon = 0;
        Doing doing = Doing::kNothing;
        float doing_for = 0;
        bool emptied = false, other_swing = false, last_shell_in = false;
        bool dropped = false;      // The old magazine, in this reload.
        int shells_waiting = 0;
        int style = 0;             // How they reload, as Actor::reload_style.

        HunterPose arms, arms_before;  // What the upper body did last, and what it blends out of.
        float change = 0, change_takes = 0;

        float blink = 0, next_blink = 1;
        uint32_t dice = 1;
    };

    void start(Doing what, float blend_seconds, float from = 0);
    void follow(const Client::Figure& f, float seconds);
    HunterPose legs_and_body(const Client::Figure& f, float seconds);
    void slide(const Client::Figure& f, float seconds);
    void crouch(const Client::Figure& f, float seconds);
    void lie_down(HunterPose& body) const;
    void swim(HunterPose& body, const Client::Figure& f, float seconds);
    void stroke(HunterPose& arms, float seconds, bool busy);
    void kneel(HunterPose& body) const;
    HunterPose hold(const Client::Figure& f, const HunterPose& body, float seconds);
    void put_together(const Client::Figure& f, HunterPose body, const HunterPose& arms, float seconds, const Ground& ground);
    void face(float seconds);
    float roll();

    std::shared_ptr<const HunterMoves> moves_;
    Sprints sprints_;
    State now_;
    Stance stance_;
    float4x4 weapon_place_;
    std::array<Joint, 3> gear_;
    bool without_ = false, spare_ = false, lets_go_ = false;
    LetGo magazine_;
};

}  // namespace ph
