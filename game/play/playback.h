// Shows a replay, a moment at a time. It answers the same questions about that Hunter's last seconds as Client does about
// the match itself, so whatever draws the match or plays its sounds can go on as usual.
#pragma once
#include <memory>
#include <vector>

#include "net/client.h"

namespace ph {

class Playback {
public:
    // The last catch of a round slows down for a moment as the Prop is caught.
    Playback(std::shared_ptr<const Replay> replay, bool last_catch);

    // Moves on by this much time on your own clock.
    void advance(float seconds);
    bool over() const;
    // How fast it goes right now. 1 is as it was.
    float pace() const { return pace_at(at_); }
    // Seconds since it began, and until it is over, on your own clock.
    float age() const { return age_; }
    float left() const;

    const Replay& replay() const { return *replay_; }
    const std::shared_ptr<const Replay>& shared() const { return replay_; }
    bool last_catch() const { return last_catch_; }
    // The part of it that has been shown, and the part before the catch, 0 to 1.
    float shown() const { return share(at_); }
    float caught_at() const { return share(double(replay_->popped)); }
    bool caught() const { return at_ >= double(replay_->popped); }

    // The Hunter, where they look, and everyone and everything else.
    const Actor& me() const { return me_; }
    const Eye& eye() const { return eye_; }
    const std::vector<Client::Thing>& things() const { return things_; }
    const std::vector<Client::Figure>& hunters() const { return hunters_; }
    // What happened since the last call of advance().
    const std::vector<Event>& events() const { return events_; }

private:
    double end() const;
    float share(double at) const;
    float pace_at(double at) const;
    void draw_up();

    std::shared_ptr<const Replay> replay_;
    bool last_catch_ = false;
    double at_ = 0;                // In steps of the server's clock.
    float age_ = 0, stuck_ = 0;    // Seconds. The second counts while the rest is still on its way.
    size_t view_ = 0, event_ = 0;  // The view before this moment, and the next event.

    Actor me_;
    Eye eye_;
    std::vector<Client::Thing> things_;
    std::vector<Client::Figure> hunters_;
    std::vector<Event> events_;
};

}  // namespace ph
