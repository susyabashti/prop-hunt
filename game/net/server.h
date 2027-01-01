// Runs one match for people who play over a link. The same code runs on a machine of its own, inside
// the app of someone who hosts, and behind practice against bots.
#pragma once
#include <functional>
#include <memory>
#include <optional>
#include <utility>

#include "net/knowledge.h"
#include "net/link.h"
#include "net/protocol.h"
#include "sim/bots.h"
#include "sim/deeds.h"

namespace ph {

struct ServerOptions {
    Map map = make_plaza();
    Rules rules;
    uint64_t seed = 1;             // Must be hard to guess for a public match.
    bool bots = true;              // Fill empty places.
    float bot_skill = 0.5f;
    float keep_place_seconds = 60;
};

class Server {
public:
    Server(ServerLink& link, const ServerOptions& options);

    // Call 60 times a second.
    void step();
    // Tells everyone that the match is over for good. Nothing works after this.
    void close();

    Match& match() { return match_; }
    const Match& match() const { return match_; }
    int people() const;            // Connected right now.
    bool person(int player) const { return seats_[size_t(player)].person; }

    // What people with an account did in each round that ended since the last call, for the service that pays them.
    struct Earned {
        uint64_t account = 0;
        int match = 0;             // Counts the matches that this server has played, from 1.
        RoundDeeds deeds;
    };
    std::vector<Earned> take_earned() { return std::exchange(earned_, {}); }

    // For films and tests: decides for the players run by the computer. Returns false to leave one to its Bot.
    using Director = std::function<bool(const Match& match, int player, Input& input)>;
    void direct(Director director) { director_ = std::move(director); }
    // And how such a player looks.
    void dress(int player, const Outfit& outfit) { outfits_[size_t(player)] = outfit; }

private:
    struct Seat {
        bool person = false;
        bool here = false;         // Connected.
        PeerId peer = 0;
        uint64_t token = 0;
        uint64_t account = 0;      // 0 for none.
        Tick left_at = 0;
        // Inputs wait here for the step they were made for.
        std::array<Input, 64> inputs;
        std::array<Tick, 64> input_tick = {};
        Tick newest_input = 0;
        Input last;
        // What this player's machine is known to have.
        Tick has_view = 0;
        std::array<View, kViewsKept> views;
        std::unique_ptr<Knowledge> knowledge;
        Bytes last_roster;
        std::array<Kit, kMaxPlayers> told_kits;  // Empty ones are what everyone starts from.
        float talk_left = 0;       // How many messages of talk are still welcome. Fills up at the pace of speech.
        Tick talked_at = 0;
        // A replay on its way to them, piece by piece.
        struct Parcel {
            std::shared_ptr<const Recorder::Take> take;
            bool last_catch = false;
            int part = 0;
            size_t sent = 0;       // Bytes of that part.
        };
        std::optional<Parcel> parcel;
        bool had_last_catch = false;  // Of this round.
        std::vector<RoundDeeds> deeds;  // Not told yet, because they were away.
        Honours honours;              // As they say themselves.
    };

    void welcome(PeerId peer, const Hello& hello);
    void read(PeerId peer, const Bytes& bytes);
    void pass_on(int player, Talk& talk);
    void leave(int player);
    void keep_bots();
    void send_to(int player);
    void give_out_replays();
    void give_out_deeds();
    void send_piece(int player);
    Input input_for(int player);
    Roster roster_for(int viewer) const;
    int seat_of(PeerId peer) const;
    uint64_t random_bits();

    ServerLink& link_;
    ServerOptions options_;
    Match match_;
    std::shared_ptr<const Paths> paths_;
    std::shared_ptr<const Sight> sight_;
    std::array<std::unique_ptr<Bot>, kMaxPlayers> bots_;
    std::array<Seat, kMaxPlayers> seats_;
    std::array<Outfit, kMaxPlayers> outfits_;
    Recorder recorder_;
    DeedWatcher deeds_;
    std::vector<Earned> earned_;
    int match_count_ = 1, last_round_ = 0;
    std::vector<ServerLink::Happening> happenings_;
    uint64_t random_state_;
    int bots_made_ = 0;
    Director director_;
};

}  // namespace ph
