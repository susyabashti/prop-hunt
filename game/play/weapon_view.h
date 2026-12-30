// Your own weapon and hands in first person. A finished model plays its clips, and how the hands sway, dip, lean and
// come up to the eye goes on top of that here. A weapon without a model is built from stand-in shapes.
#pragma once
#include <memory>
#include <utility>
#include <vector>

#include "play/armory.h"
#include "play/catch_counter.h"
#include "play/hands.h"
#include "play/magazines.h"
#include "play/sprints.h"
#include "play/stand_ins.h"
#include "render/view.h"
#include "sim/actor.h"

namespace ph {

class WeaponView {
public:
    // `shapes` must outlive this. `models` holds a weapon with its hands for each in weapon_table(). Any of them, or all,
    // may be missing.
    WeaponView(Scene& scene, const StandIns& shapes, const std::vector<std::shared_ptr<const Model>>& models = {});

    // The counter for `caught`. Call before the renderer is made from the scene.
    bool load_counter(const std::string& content, Scene& scene, std::string& error);

    // Only the weapons you may hold soon keep their pictures in full.
    void expect(Scene& scene, const std::vector<uint8_t>& weapons);
    // Puts another finish on one of them. The old one stays on screen until the renderer has the new one.
    void repaint(Scene& scene, int weapon, const Paint& paint);

    // Somebody else's hands from now on, or your own at another time. They go on with whatever `me` is in the middle of.
    void start_afresh() { holding_ = false, begins_ = true; }

    // How far the camera goes along when a clip turns the head, such as with the blows of a show inspection. 1 is as it was made.
    float nods = 1;
    // The water carries you, and your eyes are under it as well, so that the weapon is of no use.
    bool afloat = false, under = false;
    // How many Props you caught with the weapon in your hands, for the counter on it. Less than 0 for a weapon without one.
    int caught = -1;
    // Hides the arms and gloves, because a guest's are there.
    bool bare = false;
    // The hands with the weapon that is on show, or null.
    const Hands* in_use() const { return in_use_; }

    // Something you did.
    void act(const Event& event, const Actor& me);
    // Each frame. `me` is null when there is nothing to hold. Changes the camera's view of the hands to the one that
    // the weapon is posed for. While you `wait` for the hunt with nothing to do, you look your weapon over now and then.
    // `player` is your number in the match, so that you run the way others see you run.
    void update(Scene& scene, const Actor* me, CameraPose& camera, float seconds, bool frenzy = false, bool wait = false, int player = 0);
    // For films: always sprint in this way with a long weapon.
    void sprint_like(Sprint way) { sprints_.like = way; }
    // Where your shots seem to leave from, as a place in the world. The weapon is drawn with its own
    // field of view, so this is not where its shape is.
    float3 muzzle() const { return muzzle_; }
    // The old magazine, if the last update let go of it, as it goes on through the world from where it was on the screen.
    // `material` is not filled in.
    bool let_go(Magazines::Falling& magazine) const;
    // One of the finished models in Scene::models, or null.
    const SceneModel* model(const Scene& scene, int weapon) const { return hands_[size_t(weapon)] ? &scene.models[models_[size_t(weapon)]] : nullptr; }
    // How many empty cases came out since the last call, where they seem to come out, and how fast.
    int take_cases() { return std::exchange(cases_, 0); }
    void port(float3& at, float3& velocity) const { at = port_, velocity = out_; }

private:
    // How far the hands are from where they rest, in the camera's own space.
    struct Lean {
        float3 at;
        float yaw = 0, up = 0, roll = 0;
    };
    Lean lean(float aim, float kick, bool by_clip = false) const;  // A weapon with clips for running and sliding needs less of it.
    void carry(Scene& scene, Hands& hands, const Actor& me, const CameraPose& camera, float seconds);
    void catch_up(const Actor& me);
    void draw_stand_in(Scene& scene, const Actor& me, const CameraPose& camera);

    const StandIns& shapes_;
    Slots slots_;
    std::vector<std::unique_ptr<Hands>> hands_;  // One for each weapon. Null for a stand-in.
    std::vector<uint32_t> models_;               // Theirs, in Scene::models.
    Hands* in_use_ = nullptr;
    std::unique_ptr<CatchCounter> counter_;

    Sprints sprints_;
    bool holding_ = false, begins_ = false;
    float last_yaw_ = 0, last_pitch_ = 0, last_fall_ = 0;
    float2 sway_;                      // Lags behind the view.
    float stride_ = 0, moving_ = 0, running_ = 0, inspect_ = 0, reload_ = 0;
    float afloat_ = 0, under_ = 0, wave_ = 0;
    float sliding_ = 0, scraped_ = 0;  // Metres on the hip so far.
    bool slid_ = false, left_ = false;
    float since_slide_ = 10;           // Seconds.
    float going_ = 0, last_step_ = 0;  // Where in a stride the feet are, from 0 to 1, and metres since the last step.
    float back_ = 0, back_speed_ = 0;  // The kick, as a spring.
    float dip_ = 0, dip_speed_ = 0;    // Landing.
    float since_shot_ = 10, since_swing_ = 10;
    float bored_ = 0;                  // Seconds of waiting with idle hands.
    float3 muzzle_, port_, out_;
    int cases_ = 0;
    bool lets_go_ = false;
    Magazines::Falling magazine_;
};

}  // namespace ph
