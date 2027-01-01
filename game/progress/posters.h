// Wanted posters: small things to do, for more XP and now and then a barrel. A small one comes each day and up to three wait.
// A big one comes each week and stays until it is done. None of them runs out, so a few days away cost nothing.
// The numbers are explained in docs/architecture/levels-and-barrels.md.
#pragma once
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include "sim/deeds.h"

namespace ph {

constexpr int week_of(int day) { return (day + 3) / 7; }  // 1 January 1970 was a Thursday.

struct PosterKind {
    const char* id;                  // As it is saved.
    const char* task;                // "Catch 3 Props with a pistol"
    int of;                          // How many of them it takes.
    bool big = false;
    int unit = 1;                    // What counts as one of them. Hiding is counted in seconds and told in minutes.
};
std::span<const PosterKind> poster_table();  // Add new ones at the end of the small or of the big: posters.webp has a picture for each.
constexpr int kSmallPosters = 10;            // They come first in it.
int find_poster(std::string_view id);        // -1 when there is none.

struct Poster {
    int kind = -1;                   // Into poster_table().
    int at = 0;                      // In units.
    bool stamped = false;            // The player has seen that it is done.
    int reached() const;             // Of what it takes.
    bool done() const;
    bool operator==(const Poster&) const = default;
};

class Posters {
public:
    static constexpr int kMost = 3, kForBarrel = 4;
    static constexpr int kPay = 400;                   // XP for a small one. They are not doubled or cut.

    std::vector<Poster> small;                         // A done one hangs there until the next day.
    Poster big;                                        // And this one until the next week.
    int day = 0, week = 0;                             // When the last ones came.
    int big_done = 0;                                  // Since the last barrel.
    int swapped = 0;                                   // The day on which the player last swapped one.

    // Hangs up what has come since. True when that changed something.
    bool hang(int today);
    bool can_swap(int which, int today) const;         // Once a day, for one that is not done.
    void swap(int which, int today);                   // For one of another sort. What was done for the old one is lost.
    // Counts what somebody did in a round. Tells how far those had been that moved.
    std::vector<Poster> count(const RoundDeeds& deeds);

private:
    int free_kind(int from) const;                     // The first from there on that does not hang yet.
};

}  // namespace ph
