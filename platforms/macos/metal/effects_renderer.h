// Draws everything in Scene::sprites: smoke, flames, sparkles, splashes, bullet marks.
#pragma once
#import <Metal/Metal.h>

#include "render/billow.h"
#include "scene/scene.h"

namespace ph {

class EffectsRenderer {
public:
    // The formats and sample count are those of the main pass. `slots` is how many frames can be in flight.
    bool start(id<MTLDevice> device, id<MTLLibrary> library, id<MTLCommandQueue> queue, MTLPixelFormat colour, MTLPixelFormat depth,
               NSUInteger samples, int slots, NSError** e);
    void resize(uint32_t width, uint32_t height);
    // Each frame, before anything is drawn.
    void update(const Scene& scene, const GpuFrame& frame, uint32_t slot);

    // What the light on a sprite is worked out from.
    struct Light {
        id<MTLBuffer> frame, lamps;
        id<MTLTexture> shadow, air, bounce[3];
        id<MTLTexture> half_depth;
    };
    // Smoke, in a pass of its own. After the depth and air passes, and before the main one.
    void draw_smoke(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light);
    // Everything else, and the smoke over it. In the main pass, after everything solid. Leaves its own things bound.
    void draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light);

private:
    static constexpr int kMostSlots = 4;
    void bind(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light);
    void draw_layer(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, int first, int count);

    id<MTLDevice> device_;
    id<MTLRenderPipelineState> flat_, smoke_, sharp_, over_;
    id<MTLTexture> billow_, smoke_picture_;
    id<MTLBuffer> sprites_[kMostSlots];
    SpriteLayers layers_[kMostSlots], last_;
    uint32_t width_ = 0, height_ = 0;
};

}  // namespace ph
