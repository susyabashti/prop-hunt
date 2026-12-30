// Keeps a scene in step with a match: the map, every object, the Hunters, your weapon, shots and
// everything that flies about, the light of each stage, and the camera. The only thing it reads is
// what the session says this player may know.
#pragma once
#include <array>
#include <future>
#include <memory>
#include <optional>
#include <unordered_map>

#include "play/cloth_brushes.h"
#include "play/clutter.h"
#include "play/effects.h"
#include "play/guest_hands.h"
#include "play/hunter_figures.h"
#include "play/hunters.h"
#include "play/jolts.h"
#include "play/magazines.h"
#include "play/seen_surface.h"
#include "play/session.h"
#include "play/stand_ins.h"
#include "play/weapon_view.h"
#include "scene/map_scene.h"

namespace ph {

// How much of an object may be seen: nothing when the camera is in it, a little when it hides the Prop that the camera
// follows, and otherwise all of it. Props, decoys and ordinary objects are all judged alike. `object` is the number
// of the thing on show.
float share_on_show(const Session::Camera& camera, uint16_t object, int form, const Pose& pose);
// Loads the small things that can burst out of a decoy.
bool learn_bursts(const std::string& content, Effects& effects, Scene& scene, std::string& error);

class MatchScene {
public:
    // Fills an empty scene with a map and everything a match on it can need. The renderer is made from the
    // scene after this. `you` is for the weapons and gloves in your own hands. Without it, stand-in shapes take the
    // place of every weapon and Hunter. Null on failure, and `error` says why.
    static std::unique_ptr<MatchScene> create(const std::string& content, MapId map, const Kit* you, Scene& scene, std::string& error);

    // You look different now. False if that takes a new scene, because of other gloves or another Hunter. The finishes of
    // weapons change in this one, in the background.
    bool wear(const Kit& you);

    // Once a frame, after Session::advance() and only while session.has_picture(). The session has to be
    // playing on this map.
    void update(Scene& scene, const Session& session, float seconds, const ShownInFull& in_full = {});
    // Where the player looks from. Valid after update().
    const CameraPose& camera() const { return camera_; }
    MapId map() const { return map_.rules.id; }
    // The small loose things that hit something since the last call, to be heard.
    std::vector<Clutter::Knock> take_knocks() { return clutter_->take_knocks(); }
    const Clutter& clutter() const { return *clutter_; }

    // How many Props you caught with each weapon in all rounds before this one, for the counters on them. Less than 0
    // for a weapon without one.
    using Counts = std::array<int, kMostWeapons>;
    Counts caught = no_counts();
    static Counts no_counts() {
        Counts c;
        c.fill(-1);
        return c;
    }

    // From the settings.
    float field_of_view = 80;      // In degrees from left to right.
    float shake = 0;               // How hard the camera shakes, 0 to 1.
    bool soften_flashes = false;
    bool reduce_motion = false;    // The view does not tip over in a slide.
    // For films.
    std::optional<CameraPose> look_from;  // The picture is taken from here, whoever you are.
    void sprint_like(Sprint way);  // How everyone runs with a long weapon.

private:
    // How something meets the ground, judged only from where it is on screen.
    struct Footing {
        float3 last;
        float falling = 0;                     // Metres per second. Remembered until it lands.
        float next_ring = 0;                   // Seconds until the next splash while it moves through water.
        bool known = false;
        bool under = false;                    // All of it is under water.
    };
    // One object on show, with the little motions that are only for the eye.
    struct Body {
        int slot = 0, form = -1;
        bool here = false;
        float3 last;
        Bounce bounce;
        float shaken = 0;                      // Seconds of rattling left.
        float struck = 0;                      // Glows from 1 down to 0 after a hit.
        int laugh = -1;                        // Which one, see PropPart::kLaugh.
        float laughed = 0;                     // Seconds of it so far.
        float there = 1;                       // Below 1 it is see-through, and at 0 it is gone.
        Footing footing;
        ClothBrushes::Trail trail;
    };

    explicit MatchScene(MapFile map) : map_(std::move(map)) {}
    void show_objects(Scene& scene, const Session& session, float seconds);
    void show(Scene& scene, const Session& session, uint16_t id, int form, int smoke, const Pose& pose, float seconds);
    Body* body_at(float3 at, float close);
    void show_barrels(const Session& session, float seconds);
    bool touch_water(const Session& session, Footing& f, float3 foot, float3 before, float radius, float weight, float tall, float seconds);
    void touch_ground(const Session& session, Footing& f, float3 foot, float radius, float weight, float tall, float seconds, bool slides = false);
    void act_out(const Session& session);
    void shot(const Session& session, const Event& e);
    void dress(Scene& scene, const Session& session, const ShownInFull& in_full);
    void start_afresh(Scene& scene);
    void show_clutter(Scene& scene, const Session& session, float seconds);

    MapFile map_;
    std::string content_;
    Kit you_;
    Counts counted_ = no_counts(), since_ = {};            // `caught` as it was in the last picture, and what came on top of it.
    std::array<SkinChoice, kMostWeapons> painted_;         // The finishes that your own weapons have, or are getting.
    std::array<std::future<Paint>, kMostWeapons> mixing_;  // Reads what those need.
    PropsOnShow props_;
    std::unique_ptr<StandIns> shapes_;
    std::vector<HunterKind> hunters_;
    std::unique_ptr<HunterFigures> figures_;
    std::unique_ptr<WeaponView> weapon_;
    std::unique_ptr<GuestHands> guest_;        // For replays. Null without finished weapons.
    std::unique_ptr<Effects> effects_;
    std::unique_ptr<Clutter> clutter_;
    ThingsOnShow clutter_on_show_;
    std::unique_ptr<Magazines> magazines_;
    std::vector<Clutter::Mover> movers_;       // Everything on show that can shove it aside.

    std::shared_ptr<const SeenSurface> surface_;  // Of the map.
    std::array<float3, kMaxPlayers> shot_from_;  // Where everyone's last shot or blow began.

    CameraPose camera_;
    CameraShake shaking_;
    std::unordered_map<uint16_t, Body> bodies_;
    std::array<Footing, kMaxPlayers> feet_;  // The Hunters'.
    std::array<ClothBrushes::Trail, kMaxPlayers> trails_;  // Theirs too.
    ClothBrushes brushes_;
    std::vector<int> free_;
    double clock_ = 0;
    int round_ = -1, cuts_ = 0;
    bool lit_ = false;
};

}  // namespace ph
