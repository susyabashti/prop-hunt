// Puts models together that were made to fit, such as a weapon, the gloves that hold it and the arms in them.
#pragma once
#include <string_view>

#include "assets/model.h"

namespace ph {

// Adds everything in `from` to `into`. A node that `into` already has, by name, is used and stays where it is, so
// skeletons with the same bones become one. The clips of `into` then move the added parts too.
void join(Model& into, const Model& from);

// Makes an expression part of the rest shape, for good, as strongly as `amount` says (0 to 1). The model's parts have no
// expressions after this, so nothing is left to work out each frame. For shapes that differ from one Hunter to the next.
void settle(Model& model, std::string_view expression, float amount);

}  // namespace ph
