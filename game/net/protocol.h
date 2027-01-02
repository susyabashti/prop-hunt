// The messages a server and its players exchange. Everything a player's machine sends is only a wish:
// which keys are down, and what they would like to be called.
#pragma once
#include "net/outfit.h"
#include "net/replay.h"
#include "net/view.h"
#include "sim/deeds.h"

namespace ph {

constexpr uint32_t kProtocol = 21;      // Raise whenever a message changes.
constexpr int kInputsPerMessage = 6;    // Each is sent this often, so a few lost messages do no harm.
constexpr int kViewsKept = 64;
constexpr size_t kLargestTalk = 200;    // Bytes of sound in one message. Usually about 60.
constexpr int kNewObjects = 44;         // The most objects in one update. Keeps it in one network packet.

enum class FromServer : uint8_t { kWelcome, kRefused, kRoster, kEvents, kUpdate, kKit, kTalk, kReplay, kDeeds };
enum class FromPlayer : uint8_t { kHello, kWish, kInputs, kGoodbye, kTalk, kSay };

struct Hello {
    uint32_t protocol = kProtocol;
    std::string name;
    uint64_t token = 0;                 // From an earlier welcome, to come back after a dropped connection.
    Loadout loadout;
    Outfit outfit;
    Honours honours;                    // For the badges beside their name. Nothing depends on it, so nobody checks it.
};

// What the player wants, other than moving.
struct Wish {
    bool ready = false, rematch = false;
    int8_t side = -1;                   // Move to this side in the lobby. -1 to stay.
    Loadout loadout;
    Outfit outfit;
    Honours honours;
    bool operator==(const Wish&) const = default;
};

struct InputPacket {
    Tick has_view = 0;                  // The newest update that arrived. 0 for none.
    Tick newest = 0;                    // The step inputs[0] is for. The others are for the steps before it.
    std::vector<Input> inputs;
};

struct Welcome {
    uint8_t player = 0;
    uint64_t token = 0;
    MapId map = MapId::kVillage;
    uint32_t map_print = 0;  // See fingerprint().
    Rules rules;
};

enum class Refusal : uint8_t { kFull, kOtherVersion, kClosing, kElsewhere, kBanned };  // Elsewhere: their account is in another match now.

// What a player says about another one. Only a server of ours listens, and it passes it on to the people who decide.
// kAvoid is no reproach: quick match keeps the two apart from then on.
enum class Remark : uint8_t { kCheating, kInsults, kName, kSpoiling, kAvoid, kCount };
const char* remark_id(Remark r);        // "cheating"
struct Say {
    uint8_t about = 0;
    Remark what = Remark::kCount;
};

// One line of the score table.
struct RosterRow {
    bool present = false, bot = false, connected = true, alive = false;
    bool ready = false, rematch = false, talking = false;
    bool known = false;                 // They have an account, so remarks about them reach somebody.
    std::string name;
    uint8_t side = 0, colour = 0;
    Honours honours;
    uint16_t ping_ms = 0;
    uint16_t pops = 0, prop_hits = 0, decoys_popped = 0, rounds_survived = 0, seconds_survived = 0, shots_baited = 0;
    bool operator==(const RosterRow&) const = default;
};
using Roster = std::array<RosterRow, kMaxPlayers>;

// 20 milliseconds of somebody's voice, for their own team. What is in `sound` is up to audio/speech_codec.h.
struct Talk {
    uint8_t player = 0;                 // Who. The server fills it in.
    bool first = false;                 // They were silent before this.
    uint16_t number = 0;                // Counts up, so that the other end notices what was lost.
    Bytes sound;
};

Bytes write_hello(const Hello& hello);
Bytes write_wish(const Wish& wish);
Bytes write_goodbye();                  // Leaving for good, so nobody has to keep the place.
Bytes write_inputs(const InputPacket& packet);
Bytes write_say(const Say& say);
Bytes write_talk(const Talk& talk);                      // From a player.
Bytes write_talk_from(const Talk& talk);                 // From the server.
Bytes write_welcome(const Welcome& welcome);
Bytes write_refused(Refusal why);
Bytes write_roster(const Roster& roster);
Bytes write_kit(int player, const Kit& kit);
Bytes write_events(Tick tick, const std::vector<Event>& events);
void write_event(BitWriter& out, const Event& event);
Bytes write_replay_piece(const ReplayPieces::Piece& piece);
Bytes write_deeds(const RoundDeeds& deeds);              // What this player did in the round that is over.

FromPlayer kind_from_player(BitReader& in);
FromServer kind_from_server(BitReader& in);
bool read_hello(BitReader& in, Hello& hello);
bool read_wish(BitReader& in, Wish& wish);
bool read_inputs(BitReader& in, InputPacket& packet);
bool read_say(BitReader& in, Say& say);
bool read_talk(BitReader& in, Talk& talk);
bool read_talk_from(BitReader& in, Talk& talk);
bool read_welcome(BitReader& in, Welcome& welcome);
bool read_refused(BitReader& in, Refusal& why);
bool read_roster(BitReader& in, Roster& roster);
bool read_kit(BitReader& in, int& player, Kit& kit);
bool read_events(BitReader& in, Tick& tick, std::vector<Event>& events);
bool read_event(BitReader& in, Event& event);
bool read_replay_piece(BitReader& in, ReplayPieces::Piece& piece);
bool read_deeds(BitReader& in, RoundDeeds& deeds);

// An update is a view, written as its difference from one the player already has.
struct UpdateHead {
    Tick tick = 0;
    Tick base = 0;                      // 0 means it stands alone.
    int8_t lead = 0;                    // How many steps ahead of need this player's inputs arrive.
};
Bytes write_update(const UpdateHead& head, const View& view, const View& base);
bool read_update_head(BitReader& in, UpdateHead& head);

// A name fit to show to others: no control characters, no broken text, at most 20 letters.
std::string clean_name(const std::string& name);

}  // namespace ph
