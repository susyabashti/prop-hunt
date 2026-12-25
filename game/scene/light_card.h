// A few plain shapes in flat colours, set up exactly like the art book's stage. Rendering both and
// comparing them shows whether the game's light matches the approved light.
#pragma once
#include "render/view.h"

namespace ph {

Scene make_light_card();
CameraPose light_card_camera();

// Screen colours read from the art book's own stage, with these shapes in it, for each phase. Only
// places lit by the sky or the sun alone. Where shapes face each other the two differ on purpose,
// because the game works out how light bounces between them and the art book does not.
struct LightCheck {
    const char* name;
    float x, y;                     // Fractions of a 16:10 picture, from the top left.
    uint8_t rgb[kPhaseCount][3];
};
constexpr LightCheck kLightChecks[] = {
    {"plaster ball in sun", 0.21875f, 0.30f, {{226, 216, 204}, {228, 215, 200}, {229, 211, 189}}},
    {"plaster ball in shade", 0.29375f, 0.37f, {{176, 151, 122}, {170, 142, 113}, {157, 126, 96}}},
    {"grey ball in sun", 0.375f, 0.30f, {{164, 156, 157}, {168, 155, 151}, {169, 148, 137}}},
    {"plaster block in sun", 0.215625f, 0.67f, {{222, 207, 190}, {225, 209, 188}, {231, 211, 183}}},
    {"iron block in sun", 0.55625f, 0.72f, {{37, 29, 28}, {42, 32, 29}, {64, 46, 37}}},
    {"ground in sun", 0.1875f, 0.90f, {{208, 194, 177}, {204, 186, 166}, {182, 159, 139}}},
    {"ground in shade", 0.925f, 0.82f, {{145, 142, 141}, {132, 130, 131}, {110, 111, 114}}},
};
constexpr int kLightCheckTolerance = 12;  // Out of 255, in each of red, green and blue.

}  // namespace ph
