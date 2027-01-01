// What of an outfit belongs to the player. An official match asks this about everybody, because a player's own computer
// can claim anything.
#pragma once
#include <vector>

#include "net/outfit.h"
#include "play/hunters.h"
#include "progress/progress.h"

namespace ph {

// Takes off the rest: bare weapons and hands, the smoke that everybody has, and the first Hunter.
void take_off_unowned(Outfit& outfit, const Progress& progress, const std::vector<HunterKind>& hunters);

}  // namespace ph
