// Draws everything in Scene::sprites and Scene::clouds: smoke, flames, sparkles, splashes, bullet marks.
#pragma once
#import <Metal/Metal.h>

#include "render/billow.h"
#include "render/detail.h"
#include "scene/scene.h"

namespace ph {

class EffectsRenderer {
public:
    // The formats and sample count are those of the main pass. `slots` is how many frames can be in flight.
    bool start(id<MTLDevice> device, id<MTLLibrary> library, id<MTLCommandQueue> queue, MTLPixelFormat colour, MTLPixelFormat depth,
               NSUInteger samples, int slots, NSError** e);
    void resize(uint32_t width, uint32_t height);
    void let_go();  // Of what resize() makes.
    void use_size(uint32_t width, uint32_t height) { width_ = width, height_ = height, last_ = {}; }  // For a picture no larger than that.
    void set_most_smoke(float screens) { most_smoke_ = screens; }  // See Detail in render/detail.h.
    // Each frame, before anything is drawn.
    // `eye` is how much brighter the picture is than out in the open.
    void update(const Scene& scene, const GpuFrame& frame, float eye, uint32_t slot);

    // What the light on a sprite is worked out from.
    struct Light {
        id<MTLBuffer> frame, lamps;
        id<MTLTexture> shadow, air, bounce[3];
        id<MTLTexture> half_depth;
    };
    // Smoke, in a pass of its own. After the depth and air passes, and before the main one.
    void draw_smoke(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light);
    // The smoke that hides everything behind it, so that nothing there is drawn. In the main pass, before anything
    // else, with a depth state that tests and writes. Leaves its own things bound, as does draw().
    void draw_wall(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light);
    // Everything else, and the thinner smoke over it. In the main pass, after everything solid.
    void draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light);

private:
    static constexpr int kMostSlots = 4;
    void bind(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light);
    void lay_smoke(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, uint32_t slot, const Light& light);
    void draw_layer(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, int first, int count);
    void send_clouds(const Scene& scene, uint32_t slot);
    void find_sun(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light);
    void draw_cloud(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light, int sprite);

    id<MTLDevice> device_;
    id<MTLRenderPipelineState> flat_, start_, smoke_, cloud_, smooth_, wall_, over_, sharp_;
    id<MTLComputePipelineState> sun_;
    id<MTLTexture> billow_, cloud_noise_, smoke_pictures_[3], smooth_picture_;
    // The grids of each cloud. They are kept as long as the next cloud has the same size.
    struct Grids {
        id<MTLTexture> air, light;
        GpuCloud cloud = {};
    } grids_[kMostSlots][PH_MAX_CLOUDS];
    id<MTLBuffer> sprites_[kMostSlots], suns_;  // How much sun reaches each cloud.
    SpriteLayers layers_[kMostSlots], last_;
    uint32_t width_ = 0, height_ = 0;
    float most_smoke_ = Detail().most_smoke;
};

}  // namespace ph
