// What an official match pays, kept by a service of ours instead of the player's own computer. The service holds a text for
// each account and hands it in here with one order at a time. So the rules are the same everywhere, and only here are they
// written down. See docs/architecture/accounts.md.
//
//   pay 20819 7731 c0ffee-1 19 0a1b...            A round is over: the match, the version of its messages and the deeds.
//   open 20819 90210 ak-47 glock-18 karambit      Opens a barrel, for somebody who carries these.
//   keep 20819 90210 1                            Keeps the second of its three.
//
// Every order has the day, in days since 1970, and something that is hard to guess. The player never chooses either.
#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "progress/progress.h"

namespace ph {

// The text after the order. Empty when it is refused, and `why` says what was wrong.
//   new                      For a new account. Does not look at `kept`.
//   pay MATCH VERSION DEEDS  `DEEDS` is what write_deeds made, as hexadecimal digits.
//   stranger                 Decides which Hunter is in the next barrel, unless that is decided already.
//   meet                     Opens that barrel.
//   open WEAPON...           Nothing happens while there is still a choice to make.
//   keep WHICH               0, 1 or 2.
//   wear BADGE
//   again                    Takes the badge of the year and starts at level 1.
//   posters                  Hangs up what has come, and stamps what is done.
//   swap POSTER
std::string obey(std::string_view order, std::string_view kept, const std::vector<Stranger>& strangers, std::string& why);

// Like to_text and read_text, and with the match being played. Its sums would be lost otherwise, because every round is paid
// by itself.
std::string to_ledger(const Progress& p);
void read_ledger(std::string_view text, Progress& p);

}  // namespace ph
