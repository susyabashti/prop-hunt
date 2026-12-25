// The one picture that all smoke, dust and foam are made from, and the order in which sprites are drawn.
#pragma once
#include <vector>

#include "render/gpu_types.h"
#include "render/sprites.h"

namespace ph {

constexpr int kBillowSize = 256;
constexpr int kMostSprites = 1024;

// Repeats in both directions. Four bytes for each point: slope right, slope up, height, and a slower noise.
// Slopes run from -1 to 1, stored as 0 to 255.
std::vector<uint8_t> make_billow_picture();

// Puts the sprites that can be seen into `out`, the farthest first, because each covers those behind it. With
// more than `most`, the farthest are left out. Returns how many there are.
int order_sprites(const std::vector<GpuSprite>& sprites, const GpuFrame& frame, GpuSprite* out, int most);

}  // namespace ph
