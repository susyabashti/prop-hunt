// Works out how everything moves across the screen, and blurs the picture by that. See render/motion.h.
#pragma once
#import <Metal/Metal.h>

#include "render/motion.h"

namespace ph {

class MotionRenderer {
public:
    bool start(id<MTLDevice> device, id<MTLLibrary> library, NSError** e);
    // For pictures of this size in `format`. The two uses are what others need of depth() and motion() besides.
    void resize(NSUInteger width, NSUInteger height, bool blurs, MTLPixelFormat format, MTLTextureUsage depth_use, MTLTextureUsage motion_use);
    void drop();  // Until then it takes memory.

    id<MTLTexture> depth() const { return depth_; }    // The main pass leaves the nearest depth of each pixel here.
    id<MTLTexture> motion() const { return motion_; }  // From each pixel to where that was before, in screens.
    float longest_streak() const;                      // For GpuMotion::blur.

    // Both after the main pass. First what stands still. Then a pass that draws whatever moves by itself, with the same
    // things bound for the vertices as in the main pass, and in 4 and 5 where the points and the things were before.
    void find_still(id<MTLCommandBuffer> commands, const GpuMotion& m);
    id<MTLRenderCommandEncoder> begin_moving(id<MTLCommandBuffer> commands, const GpuMotion& m);
    // Returns the blurred copy of `picture`. Needs both of the above.
    id<MTLTexture> blur(id<MTLCommandBuffer> commands, id<MTLTexture> picture, id<MTLBuffer> frame, const GpuMotion& m);

private:
    id<MTLDevice> device_;
    id<MTLComputePipelineState> still_, squares_, around_, blur_;
    id<MTLRenderPipelineState> moving_;
    id<MTLTexture> depth_, motion_, blurred_, longest_, longest_around_;
};

}  // namespace ph
