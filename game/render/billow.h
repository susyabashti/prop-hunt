// The one picture that all smoke, dust and foam are made from, and the order in which sprites are drawn.
#pragma once
#include <memory>
#include <vector>

#include "render/cloud.h"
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

// In a dim room the picture is `eye` times brighter, see EyeAdjustment. Fire and sparks are not, or a shot in a cellar
// would be one white glare.
void keep_from_glaring(GpuSprite* sprites, int count, float eye);

// A bang close by covers every pixel five times over and more, which costs far too much at full size. So a renderer
// draws in three steps, each a part of one list:
//  1. what lies flat, such as ripples and bullet marks, the farthest first;
//  2. smoke and wide soft light, into a smaller picture that then goes over the screen. It is soft, so that does not
//     show. The nearest comes first, because whatever is behind thick smoke needs no work at all. A renderer can make this
//     picture before it draws the scene, and leave out whatever the smoke hides;
//  3. sharp things, such as sparkles and flames, the farthest first. How much of each shows through the smoke in front
//     of it is in glow.w.
struct SpriteLayers {
    int flat = 0, smoke = 0, sharp = 0;  // How many there are of each.
    int step = 2;                        // The smaller picture has one point for this many pixels across and down.
    float2 from, to;                     // The part of the screen that has smoke, in pixels from the top left.
    float hidden = 0;                    // Roughly how much of the screen thick smoke hides completely, from 0 to 1.
};

// `most_work` is how much smoke may be drawn, counted in screens covered once, at the size of the smaller picture. The
// thicker the smoke, the smaller that picture. `last` is what the last frame got, so that the size does not flicker.
// A cloud takes its place among the smoke as a PH_SPRITE_CLOUD. Its look.z says which one it is, and `along` holds the part
// of the screen that it covers: from x, y to z, w, in pixels from the top left.
SpriteLayers arrange_sprites(const std::vector<GpuSprite>& sprites, const GpuFrame& frame, const SpriteLayers& last, float most_work, GpuSprite* out, int most,
                             const std::vector<std::shared_ptr<const SmokeCloud>>& clouds = {});

}  // namespace ph
