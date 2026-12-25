// Draws everything in Scene::sprites, inside the main pass: smoke, flames, sparkles, splashes, bullet marks.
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
    // Each frame, before the main pass.
    void update(const Scene& scene, const GpuFrame& frame, uint32_t slot);
    // After everything solid. The pass still has the frame, the shadow map and the stored light bound for its
    // fragments. This binds what the vertices need, and leaves its own things bound.
    void draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, id<MTLBuffer> frame, id<MTLBuffer> lamps, id<MTLTexture> shadow, id<MTLTexture> air,
              id<MTLTexture> const __strong* bounce, id<MTLTexture> half_depth);

private:
    static constexpr int kMostSlots = 4;
    id<MTLRenderPipelineState> pipeline_;
    id<MTLTexture> billow_;
    id<MTLBuffer> sprites_[kMostSlots];
    int count_[kMostSlots] = {};
};

}  // namespace ph
