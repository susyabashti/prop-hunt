// The last seconds before a Prop was caught, as the Hunter who caught it saw them.
//
// The server keeps the last few seconds of a hunt and makes a replay of them whenever a Prop pops. Every object is in it,
// living Props too, although nothing marks them. So Server gives it only to those who may know that much: at once to the
// Prop that popped, whose team knows where everyone is, and to all the others once the round is over.
#pragma once
#include <array>
#include <deque>
#include <memory>
#include <utility>
#include <vector>

#include "net/view.h"

namespace ph {

constexpr float kReplayBefore = 5, kReplayAfter = 1.2f;  // Seconds, before and after the Prop pops.
constexpr Tick kReplayEvery = 2;                         // Steps from one picture to the next.

struct Replay {
    uint8_t hunter = kNobody, prop = kNobody;
    int16_t form = -1;                                   // What the Prop looked like.
    uint8_t weapon = 0;
    bool frenzy = false;                                 // It was the last part of the hunt, when Hunters are quicker.
    Tick from = 0, popped = 0, to = 0;
    std::vector<View> views;                             // `me` is the Hunter, and `hunters` are the other ones.
    std::vector<std::pair<Tick, Event>> events;          // What that Hunter could see and hear.
    bool whole = false;                                  // The end has arrived too.
};

// It travels in two parts, because the second has not happened yet when the first is sent.
constexpr int kReplayParts = 2;
constexpr size_t kReplayPiece = 1000;                    // Bytes. A message has to fit in one network packet.
constexpr size_t kLargestReplayPart = 120000;

class Recorder {
public:
    struct Take {
        uint8_t number = 0;                              // Tells two of them apart on their way.
        int round = 0;
        Replay replay;                                   // Without its views, which are only in the parts.
        View latest;                                     // The one that the next part goes on from.
        float behind = 0;                                // How many steps the Hunter saw everything late, because of the network.
        uint16_t object = 0;                             // What the Prop was.
        std::array<Bytes, kReplayParts> parts;
        int ready = 0;                                   // How many of them are finished.
    };

    // After every step, with the inputs that went into it.
    void watch(const Match& match, const std::array<Input, kMaxPlayers>& inputs);
    // Those that began in the last step.
    const std::vector<std::shared_ptr<const Take>>& fresh() const { return fresh_; }
    // The last one of this round. Null if nobody was caught.
    std::shared_ptr<const Take> last() const { return last_; }

private:
    struct Moment {
        Tick tick = 0;
        std::array<Actor, kMaxPlayers> hunters;          // Those that are not alive and hunting are left out.
        std::vector<SeenObject> objects;                 // By id.
    };
    struct Happened {
        Tick tick = 0;
        Event event;
        bool from_prop = false;
    };
    const Moment* moment(Tick tick) const;
    void remember(const Match& match);
    void begin(const Match& match, const Event& popped, const Input& input);
    // Writes everything from one step to another. False if there was nothing.
    bool write(Take& take, Tick from, Tick to);
    bool picture(const Take& take, Tick tick, View& out) const;

    std::deque<Moment> moments_;
    std::deque<Happened> happened_;
    std::vector<std::shared_ptr<Take>> unfinished_;
    std::vector<std::shared_ptr<const Take>> fresh_;
    std::shared_ptr<const Take> last_;
    uint8_t number_ = 0;
};

// What a Hunter's own eyes and ears make of something that happened. False if nothing.
bool noticed(Event& event, bool from_prop, const Replay& replay, const Actor& hunter);

// Puts the pieces together again at the other end.
class ReplayPieces {
public:
    struct Piece {
        uint8_t number = 0;
        uint8_t part = 0;
        bool last_catch = false;                         // The last one of the round, for everybody.
        bool ends = false;                               // Of its part.
        Bytes bytes;
    };
    void add(const Piece& piece);
    // What has arrived so far. Null before the whole first part is there.
    const std::shared_ptr<const Replay>& replay() const { return shown_; }
    void forget() { *this = {}; }

private:
    int number_ = -1, part_ = 0;
    Bytes so_far_;
    std::shared_ptr<Replay> replay_;
    std::shared_ptr<const Replay> shown_;
};

}  // namespace ph
