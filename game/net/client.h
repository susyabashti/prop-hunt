// One player's end of a match. It moves the player at once, without waiting for the server, and puts
// things right quietly if the server disagrees. Everyone else is shown a moment in the past, blended
// between two updates, so they move smoothly however unevenly the messages arrive.
#pragma once
#include <functional>
#include <memory>
#include <utility>

#include "net/link.h"
#include "net/protocol.h"

namespace ph {

class Client {
public:
    enum class State { kJoining, kPlaying, kRefused, kLost };

    // `content` is the folder with the maps. Without one there is only the stand-in plaza.
    Client(std::unique_ptr<ClientLink> link, const Hello& hello, std::string content = {});

    // Moves time on. `sample` is asked for the keys and the look for each step this takes.
    void advance(double seconds, const std::function<Input()>& sample);
    void wish(const Wish& wish);
    void say_goodbye();              // Before leaving on purpose.
    void talk(const Talk& talk);     // To your team.
    void say(const Say& say);        // About another player, to the people who run the servers.

    State state() const { return state_; }
    Refusal refusal() const { return refusal_; }
    std::string why_lost() const { return link_->why_closed(); }
    bool gone() const { return link_->gone(); }  // Lost, and trying again is no use.
    uint64_t token() const { return welcome_.token; }
    int ping_ms() const { return link_->ping_ms(); }
    float silent_for() const { return float((clock_ - last_heard_) / kStepsPerSecond); }  // Seconds since anything arrived.

    // The match. Only valid while playing.
    bool ready() const { return newest_ != 0; }  // The first update has arrived.
    int player() const { return welcome_.player; }
    const Map& map() const { return *map_; }
    const Rules& rules() const { return welcome_.rules; }
    const Roster& roster() const { return roster_; }
    const Kit& kit(int player) const { return kits_[size_t(player)]; }
    const RoundFacts& round() const { return newest_view().round; }
    const std::vector<SeenMate>& mates() const { return newest_view().mates; }
    const Solids& solids() const { return *solids_; }
    Stage stage() const { return stage_at(Tick(server_now())); }
    // The server's clock as best known, in steps. Countdowns read this.
    double server_now() const { return clock_ + offset_; }

    // You, as you are right now.
    const Actor& me() const { return me_; }
    uint16_t my_object() const { return newest_view().my_object; }
    // The same, smooth between steps, looking where the mouse points by now.
    Actor me_smooth(float yaw, float pitch) const;
    // Goes up each time you are put somewhere new, facing `spawn_yaw`.
    int lives() const { return lives_; }
    float spawn_yaw() const { return spawn_yaw_; }
    int form_in_sight() const { return ph::form_in_sight(me_, around(my_tick_)); }

    // Everyone and everything else, as shown on screen.
    struct Thing {
        uint16_t id = 0, form = 0;
        Pose pose;
        uint8_t smoke = 0;                       // Of its last change of form.
    };
    struct Figure {
        uint8_t player = 0;
        float3 position, velocity;
        float yaw = 0, pitch = 0;
        uint8_t weapon = 0;
        bool aiming = false, grounded = true, reloading = false, dazzled = false, sliding = false, crouching = false, winded = false;
        float breath = 1;                        // Left for running, from 1 to 0.
        bool empty = false;                      // Shot empty. Some weapons then stand open.
        float wet = 0;                           // Metres of water above the feet. Whoever draws them fills it in.
    };
    const std::vector<Thing>& things() const { return things_; }
    const std::vector<Figure>& hunters() const { return figures_; }
    const Thing* thing(uint16_t id) const;

    // What happened since the last call, in time with what is on screen.
    std::vector<Event> take_events();
    // How you were caught in this round, and the last catch of a round that is over, as far as they have arrived. Null if
    // there is none.
    std::shared_ptr<const Replay> own_catch() const { return own_catch_.replay(); }
    std::shared_ptr<const Replay> last_catch() const { return last_catch_.replay(); }
    // What your team said since the last call. In no particular order, and some of it may be missing.
    std::vector<Talk> take_talk() { return std::exchange(talk_, {}); }
    // What you did in each round that ended since the last call.
    std::vector<RoundDeeds> take_deeds() { return std::exchange(deeds_, {}); }

    struct Health {
        int updates = 0, corrections = 0, jumps = 0;
        float largest_correction = 0;            // Metres.
        float lead = 0, delay = 0, jitter = 0;   // Steps.
    };
    const Health& health() const { return health_; }
    // The moment on screen, in steps of the server's clock.
    double on_screen() const { return screen_; }

private:
    static constexpr int kKept = 256;            // About four seconds of your own steps.
    struct Step {
        Tick tick = 0;
        Input input;
        Actor after;
    };

    const View& newest_view() const { return views_[newest_ % kViewsKept]; }
    Stage stage_at(Tick tick) const;
    StepAround around(Tick tick) const { return {*solids_, welcome_.rules, stage_at(tick), newest_view().my_object}; }
    void read(const Bytes& bytes);
    void read_update(BitReader& in);
    void settle(const View& view);
    void keep_time(double steps);
    void take_step(const std::function<Input()>& sample);
    void send_inputs();
    void draw_up();

    std::unique_ptr<ClientLink> link_;
    Hello hello_;
    std::string content_;
    bool greeted_ = false;
    State state_ = State::kJoining;
    Refusal refusal_ = Refusal::kFull;
    Welcome welcome_;
    std::unique_ptr<Map> map_;
    std::unique_ptr<Solids> solids_;
    Roster roster_;
    std::array<Kit, kMaxPlayers> kits_;
    std::vector<Bytes> inbox_;

    std::array<View, kViewsKept> views_;
    Tick newest_ = 0;

    // Time, in steps.
    double clock_ = 0;                           // Since this began.
    double last_heard_ = 0;
    double offset_ = 0;                          // Server's clock minus ours.
    double jitter_ = 0;
    int timed_ = 0;
    double screen_ = 0;
    double my_time_ = 0;
    Tick my_tick_ = 0;
    double lead_ = 0;
    double jumped_at_ = -1000;

    std::vector<Step> steps_{size_t(kKept)};
    Actor me_;
    int lives_ = 0, last_round_ = -1;
    float spawn_yaw_ = 0;
    float3 slip_;                                // What is left of the last correction, fading away.

    std::vector<Thing> things_;
    std::vector<Figure> figures_;
    std::vector<std::pair<Tick, Event>> to_come_;
    std::vector<Event> fresh_;
    std::vector<Talk> talk_;
    std::vector<RoundDeeds> deeds_;
    ReplayPieces own_catch_, last_catch_;
    Health health_;
};

// Everyone and everything else between two views, at a moment in steps of the server's clock. `without` can leave objects out.
void show_between(const View& a, const View& b, double at, const std::function<bool(uint16_t object)>& without, std::vector<Client::Thing>& things, std::vector<Client::Figure>& hunters);

}  // namespace ph
