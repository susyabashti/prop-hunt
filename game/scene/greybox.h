// A placeholder village plaza that exercises every part of the lighting. None of these shapes or
// colours are final art. They stand in until the designs are approved.
#pragma once
#include "scene/scene.h"

namespace ph {

enum class GreyboxLoad {
    kNormal,
    // As many triangles, separate draws and lamps as the performance budget allows for final art.
    kFinalArtBudget,
};

Scene make_greybox(GreyboxLoad load);

}  // namespace ph
