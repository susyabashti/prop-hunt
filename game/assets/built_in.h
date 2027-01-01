// Lists out of content/ that are built into the program, because tables all over the game are made of them. So they are there
// from the first moment, and can never be missing or belong to another version. game/CMakeLists.txt puts them in.
#pragma once
#include <string_view>

namespace ph::built_in {

std::string_view skins();        // content/rewards/skins.json
std::string_view barrels();      // content/rewards/barrels.json
std::string_view skin_sheets();  // content/ui/pictures/skin-sheets.json

}  // namespace ph::built_in
