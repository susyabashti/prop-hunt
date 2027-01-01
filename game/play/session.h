// A match, from the app's side. This is the one thing the app talks to: start one, hand it what the
// player did each frame, and read back what to draw, what to hear and what to show on screen.
#pragma once
#include <functional>
#include <map>
#include <memory>

#include "net/client.h"
#include "play/hosted_match.h"
#include "play/hud.h"
#include "play/hud_state.h"
#include "play/playback.h"

namespace ph {

// Who the player is, from the menus.
struct PlayerCard {
    std::string name = "Player";
    Loadout loadout;
    std::array<HudWeapon, kWeaponSlots> skins;  // `finish` and `wear` for `weapon`, or for any when that is -1.
    Outfit outfit;                              // The same for everyone else, with the Hunter and the gloves.
    Honours honours;                            // The badges beside their name.
};

struct MatchSetup {
    std::string content;                        // The folder with the maps. Empty for the stand-in plaza.
    MapId map = MapId::kVillage;
    int team_size = 4;                          // 4 to 6.
    float bot_skill = 0.5f;                     // 0 gentle to 1 sharp.
    uint64_t seed = 0;                          // Something hard to guess.
};

// What the player did since the last frame.
struct FrameInput {
    float2 move;                    // Right and forward, up to length 1.
    float2 turn;                    // Radians since the last frame: left, up.
    uint16_t held = 0;              // Button bits that are down.
    uint16_t pressed = 0;           // Went down since the last frame, even if up again by now.
    int choose = 0;                 // Hunters: weapon slot 1 to 3. Props: starting form 1 to 4.
    int next_weapon = 0;            // 1 for the next weapon, -1 for the one before.
};

class Session {
public:
    enum class State {
        kConnecting,
        kPlaying,                   // Lobby, rounds and results. hud().stage says which.
        kOver,                      // It ended, or never began. problem() says why.
    };

    // On your own against bots. Begins by itself.
    static std::unique_ptr<Session> practice(const PlayerCard& card, const MatchSetup& setup);
    // Your own match, that others can join over `far`. Bots fill the empty places.
    static std::unique_ptr<Session> host(const PlayerCard& card, const MatchSetup& setup, std::unique_ptr<ServerLink> far);
    // Someone else's. `connect` makes a new connection, and is called again if this one drops.
    using Connect = std::function<std::unique_ptr<ClientLink>()>;
    static std::unique_ptr<Session> join(const PlayerCard& card, const std::string& content, Connect connect);
    ~Session();

    // Call once a frame.
    void advance(double seconds, const FrameInput& input);

    State state() const { return state_; }
    const std::string& problem() const { return problem_; }
    const HudState& hud() const { return hud_; }

    // In the lobby and after a match.
    void set_ready(bool ready) { wish_.ready = ready; }
    void ask_for_rematch(bool wanted) { wish_.rematch = wanted; }
    void take_side(int side);       // 0 or 1.
    void change_side();             // To the other one.
    // At any time. New weapons are handed out at the start of the next round.
    void set_card(const PlayerCard& card);
    // Your voice, for your team, and what they said since the last frame. audio/talk.h makes and plays both.
    void talk(const Talk& talk) {
        if (client_) client_->talk(talk);
    }
    const std::vector<Talk>& heard() const { return heard_; }
    // What you did in each round that ended since the last call, for the XP you get for it.
    std::vector<RoundDeeds> take_deeds() { return client_ ? client_->take_deeds() : std::vector<RoundDeeds>(); }
    // Not to hear this player any more, or to hear them again. Only here: nobody is told. It lasts until they leave.
    void mute(int player, bool on);
    // To the people who run our servers, about another player with an account.
    void say(int about, Remark what) {
        if (client_) client_->say({uint8_t(about), what});
    }

    // --- What to draw. Only while playing, once has_picture() is true.
    bool has_picture() const { return client_ && client_->ready(); }
    const Map& map() const { return client_->map(); }
    const Rules& rules() const { return client_->rules(); }
    struct Camera {
        float3 at;
        float yaw = 0, pitch = 0;
        float zoom = 1;             // The usual field of view is multiplied by this.
        bool first_person = false;  // Draw the hands and the weapon, not the body.
        bool behind = false;        // It looks at a Prop from behind: at your own, or at the object of a teammate.
        uint16_t object = 0;        // That teammate's object, or 0 for your own.
        float3 body;                // The middle of that Prop.
    };
    const Camera& camera() const { return camera_; }
    // You: weapon, ammunition, recoil, aim, form, lock and so on, smooth between steps.
    const Actor& me() const { return playback_ ? playback_->me() : me_; }
    // Everything else.
    const std::vector<Client::Thing>& things() const { return playback_ ? playback_->things() : client_->things(); }
    const std::vector<Client::Figure>& hunters() const { return playback_ ? playback_->hunters() : client_->hunters(); }
    // What happened since the last frame, for sounds and effects. `player` is you, another Hunter, or
    // kNobody when you may not know. Your own steps, shots and form changes are in here too.
    const std::vector<Event>& events() const { return playback_ ? playback_->events() : events_; }
    // How a player looks. Yours too, as others see it.
    const Kit& kit(int player) const { return client_->kit(player); }
    const PropLook& my_look() const { return card_.outfit.prop; }
    int my_number() const { return client_->player(); }
    // Whether this player is a Hunter in this round or, once it is over, in the next.
    bool hunts(int player) const;
    const Solids& solids() const { return client_->solids(); }
    double server_now() const { return client_->server_now(); }  // In steps.

    // --- Replays. After you were caught you see how, through that Hunter's eyes, and at the end of a round everyone sees
    // the last catch. While one is on show, all of the above tells about that Hunter at that time, and not about you now.
    bool replaying() const { return playback_ != nullptr; }
    // The one on show or about to be, so that what the Hunter holds can be made ready. Null if there is none.
    const Replay* replay() const { return playback_ ? &playback_->replay() : next_.get(); }
    // The player whose eyes and hands these are: you, the Hunter in a replay, or kNobody while you follow a teammate or
    // look at the lobby.
    int eyes() const { return playback_ ? playback_->replay().hunter : me_.alive ? my_number() : int(kNobody); }
    // Whose deeds are felt and heard as your own: that Hunter's in a replay, and yours at any other time.
    int own_number() const { return playback_ ? playback_->replay().hunter : my_number(); }
    // How fast time goes by. Below 1 in the slow motion of a replay.
    float pace() const { return playback_ ? playback_->pace() : 1; }
    // Hunters are quicker now.
    bool frenzy() const { return playback_ ? playback_->replay().frenzy : hud_.stage == Stage::kFrenzy; }
    // Goes up whenever the picture jumps to another time and place, so that nothing carries over.
    int cuts() const { return cuts_; }

    // For tests and for tuning on a bad connection.
    Client* client() { return client_.get(); }
    HostedMatch* hosted() { return hosted_.get(); }

private:
    Session(const PlayerCard& card, const std::string& content);
    void connect();
    Input next_input();
    void choose_picture(float seconds);
    void place_camera(float seconds);
    void look_past(const Actor& prop, uint16_t object, float seconds);

    PlayerCard card_;
    std::string content_;
    std::unique_ptr<HostedMatch> hosted_;       // Outlives the client.
    Connect connect_;
    std::unique_ptr<Client> client_;
    State state_ = State::kConnecting;
    std::string problem_;
    uint64_t token_ = 0;
    double waited_ = 0, away_ = 0;

    Wish wish_, last_wish_;
    float yaw_ = 0, pitch_ = 0;
    int lives_ = 0;
    FrameInput now_;
    uint16_t pressed_ = 0;          // Not yet used by a step.
    int choose_ = 0;
    int watching_ = -1;             // The teammate you follow after popping.
    int browse_ = 0;                // 1 to follow the next one in this frame, -1 for the one before.

    std::unique_ptr<Playback> playback_;           // Null while the picture is live.
    std::shared_ptr<const Replay> next_, had_;  // The one that is about to begin, and the last one that did.
    bool had_last_catch_ = false;                  // Shown, or no longer worth waiting for.
    float results_age_ = 0;
    float dark_ = 0, since_cut_ = 10;              // How far the picture is faded out, and seconds since it last jumped.
    int cuts_ = 0;

    Actor me_;
    Camera camera_;
    float camera_up_ = 0, camera_room_ = 0;  // How far above and behind the Prop it is now.
    std::vector<Event> events_;
    std::vector<Talk> heard_;
    std::map<int, std::string> muted_;       // By number, with the name they had. The next one in that place is somebody else.
    HudState hud_;
    HudKeeper keeper_;
};

}  // namespace ph
