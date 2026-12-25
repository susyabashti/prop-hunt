// Puts models together that were made to fit, such as a weapon, the gloves that hold it and the arms in them.
#pragma once
#include "assets/model.h"

namespace ph {

// Adds everything in `from` to `into`. A node that `into` already has, by name, is used and stays where it is, so
// skeletons with the same bones become one. The clips of `into` then move the added parts too.
void join(Model& into, const Model& from);

}  // namespace ph
