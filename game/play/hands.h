// What the player holds in first person: the weapon, the gloved hands, and what they are doing.
// Which clip plays when is decided here, so it feels the same on every platform. How a weapon shoots,
// how much ammunition it has and what it hits live with the rules of the match, in sim/.
#pragma once
#include <memory>
#include <string_view>
#include <vector>

#include "anim/clip.h"
#include "core/quat.h"
#include "play/carry.h"
#include "play/let_go.h"
#include "play/recoil.h"
#include "render/view.h"
#include "scene/puppet.h"

namespace ph {

struct Actor;
struct Event;
struct Weapon;

class Hands {
public:
    // `model` is a place in Scene::models. Its clips are named `draw`, `fire`, `reload` and `inspect`, and may also be
    // `reload-empty` and `fire-last`. A gun that loads shell by shell has `reload-start`, `reload` for one shell and
    // `reload-end`, and its `reload-empty` is for the first shell, which goes straight into the chamber. In a fight the same clips are called
    // `reload-fast`, `reload-rush` and `reload-race`, as in `reload-rush-empty`. A gun with a selector has `to-auto` and `to-single`, which turn the node
    // `selector` from single shots to full auto and back, and `fire-auto`, a shorter `fire`. `room` is shared with other weapons that are never on show together with this.
    Hands(Scene& scene, uint32_t model, const BendRoom* room = nullptr);

    // In a match: something the player holding this did. The rules have already decided, so nothing is refused.
    void act(const Event& event, const Actor& me);

    // Without a match, for trying a weapon out. Each returns false if the hands are busy, or the weapon has no such
    // clip. use() gives the weapon its rate of fire and ammunition. Without it a gun is never empty.
    void use(const Weapon& weapon);
    bool draw();
    bool fire();  // Starts the clip again on every shot, because automatic weapons fire faster than it lasts.
    bool reload(int style = 0);  // As Actor::reload_style.
    bool inspect();
    // Looks the weapon over, whatever the hands were doing: the usual inspection, or the show inspection if it has one.
    void look_over(bool show);
    // Begins somewhere in the middle of a clip and forgets everything before that. done: 0 to 1, where 1 is the moment the
    // weapon can be used again. Without a name the hands rest.
    void join_in(std::string_view clip, float done);
    // The same for a reload that is going on.
    void join_reload(const Actor& me);
    // Reloads the way the rules say, if an event that came early said otherwise, and holds the selector where it belongs.
    void agree(const Actor& me);
    // Shows one moment of a clip, for pictures.
    bool show(std::string_view clip, float seconds);
    // Takes over what other hands with the same weapon are in the middle of.
    void go_on_from(const Hands& other);

    // Moves time on and keeps the hands in front of the camera. Returns what happened on the way, such
    // as `magazine-out`, for sounds and effects. `moved` carries the hands off the place they are posed for, in the
    // camera's own space.
    const std::vector<const ClipEvent*>& update(Scene& scene, const CameraPose& camera, float seconds, const float4x4& moved = float4x4());

    // Running and sliding, before update(). Weapons without clips for it stay where they are.
    void go(const Going& now, float seconds);
    bool carried() const { return carry_.any(); }
    // Whether the last update let go of the old magazine. A clip says so with `magazine-drop`, and until `pouch`, when the
    // next one is in the hand, it is no longer to be seen here. Its place is seen from the camera.
    bool let_go(const Scene& scene, LetGo& magazine) const;

    // Out of the picture, until the next update.
    void put_away(Scene& scene);
    // Stops looking the weapon over.
    void look_up();

    // How far a clip turns the player's head, as a unit quaternion: it follows the weapon and jolts with every blow. Read before
    // update(), it is that of the last frame.
    Quat head() const;

    // Where a node such as `socket-muzzle` is in the camera's own space: at rest, and right now. False if there is none.
    bool rests_at(std::string_view node, float4x4& at) const;
    bool is_at(const Scene& scene, std::string_view node, float4x4& at) const;

    float between_shots = 0.1f;  // Seconds.
    float reload_speed = 1;      // The Final Frenzy makes reloads faster.
    bool bare = false;           // Only the weapon. Somebody else's arms and gloves hold it, see play/guest_hands.h.
    uint32_t puppet() const { return puppet_; }

    // The view this weapon is posed for, for CameraPose::hand_field_of_view. In any other it sits in the wrong place.
    float field_of_view() const;

    const Clip* clip() const { return player_.clip(); }
    // False from the start of a draw or reload until its `ready` event, and after a shot by a weapon that has to be
    // worked by hand. Looking a weapon over can be cut short.
    bool ready() const { return ready_; }

private:
    enum class Load { kRoundLeft, kEmpty, kNextShell };

    void rest(float fade = 0);
    bool start(std::string_view name, float fade, bool can_cut_short, float from = 0);
    bool shoot(bool last);
    bool load(Load how, int style = 0);
    void loaded();
    // The clip for reloading in the style of now, such as `-empty`, or the calm one if there is no other.
    const Clip* reload_clip(std::string_view which = "") const;
    // What the events of a clip say about the magazines.
    void see(const ClipEvent& event);
    // From when on in the running clip the left hand holds this part, if it takes it at `from`.
    float in_hand_from(std::string_view part, float from) const;
    void join(const Clip& clip, float done, float fade);

    const Model* model_;
    std::shared_ptr<const Clip> resting_;  // Holding the weapon and doing nothing, which is how every look at it begins.
    Stance rest_;
    int head_ = -1;  // The node that turns the camera, or -1.
    Quat nod_;
    uint32_t puppet_;
    float4x4 moved_;
    ClipPlayer player_;
    Carry carry_;
    Recoil recoil_;
    float aim_ = 0;
    std::vector<const ClipEvent*> events_;
    bool ready_ = true;
    bool without_ = false, dropped_ = false;  // The old magazine is gone, and it went in the last update.
    bool spare_ = false;                      // The new magazine is on show beside the old one.
    float held_from_ = 0;                     // From here in the clip the hand has the new one. Before that it is not on show.
    bool rounds_left_ = false;
    int style_ = 0;                           // Of the last reload, see Actor::reload_style.
    float since_shot_ = 100;

    // The last shot leaves some guns open. They stay open, whatever the hands do, until the gun is loaded again.
    std::vector<Node> open_nodes_;
    bool empty_ = false, open_ = false;

    // Only the clips that turn the selector move it. Between them it stands where the last one left it. -1 if there is none.
    int selector_ = -1;
    Joint on_single_, on_auto_;
    bool auto_ = false;
    void put_selector(Stance& pose) const;

    // Loading shell by shell.
    bool shells_ = false, last_shell_in_ = false;
    float waited_ = 0;

    const Weapon* weapon_ = nullptr;
    int rounds_ = 0;
};

}  // namespace ph
