// The opening: a stick ninja in a kasa storms across a misty lake, and their red sash writes the logo of the studio, Gokui, on
// the water. Then the film opens onto the menus. It takes the place of a loading screen, so it can start before anything else is
// there, and it holds still on the logo while the game is not ready.
//
//   Opening opening({.whole = first_launch});
//   opening.ready(now);                          // The game behind it can be seen.
//   if (key_pressed) opening.skip(now);
//   OpeningPicture p = opening_picture(opening.look(now), {width, height});
//
// The page on which the film was approved, and how its pictures and sounds are made: art/opening.
#pragma once
#include <vector>

#include "render/opening.h"

namespace ph {

// When things happen in the film, in seconds.
struct FilmTimes {
    static constexpr float kDrop = 0.45f, kRun = 0.65f, kEyes = 2.02f, kClose = 2.6f, kCrouch = 3.45f, kLeap = 3.55f, kAbove = 3.69f, kLands = 5.0f, kFlood = 5.075f;
    static constexpr float kStands = 6.0f;        // The logo stands still. Here the film waits.
    static constexpr float kOpens = 6.1f, kOver = 6.6f;  // The hole onto the game, and when nothing of the film is left.
};

// What to show at one moment.
struct OpeningLook {
    float time = 0;                 // In the film.
    float waited = 0;               // How long it has stood still on the logo. The rings on the water go on meanwhile.
    bool from_above = false;        // It began at FilmTimes::kAbove, so the dark still opens there.
    bool still = false;             // For players who want less motion: only the logo.
    float logo = 1, opacity = 1;    // Then: how far it has come out of the dark, and how much of everything is left.
    bool soft = false;              // Without the two moments in which all colours turn round, for players sensitive to flashes.
};

struct OpeningPicture {
    GpuOpening frame;
    std::vector<GpuFilmCorner> ninja, effects;  // Triangles. The water mirrors the first, and the second lie on top of everything.
};
// `size` is that of the screen, in any unit. Only its shape matters.
OpeningPicture opening_picture(const OpeningLook& look, float2 size);

// Which part of the screen's drawing of 1440 x 900 points a screen of this shape shows, as in GpuOpening::seen.
float4 film_seen(float2 size);

// Runs the film. All times are in seconds by one steady clock, whichever.
class Opening {
public:
    struct Choices {
        bool whole = true;          // The first launch shows all of it, later ones only the end.
        bool still = false, soft = false;  // As in OpeningLook. From Settings, Accessibility.
    };
    Opening(const Choices& choices, double now);

    void ready(double now);         // From now on the film may open onto the game.
    void skip(double now);          // The player pressed something. It then opens as soon as it may.
    OpeningLook look(double now) const;

    bool opened(double now) const;  // The game begins to show.
    bool over(double now) const;    // The film is gone.
    bool skipped() const { return skipped_; }
    double opens_at() const { return opens_; }  // Far in the future until it is known.
    double sound_from() const { return choices_.still ? -1 : first_; }  // Where in its sound the film begins. -1 for none.

private:
    double stands() const;          // When the logo stands still, or would have.
    Choices choices_;
    double began_, first_;
    double opens_ = 1e18, skipped_at_ = 1e18;
    bool ready_ = false, skipped_ = false;
};

}  // namespace ph
