// Draws the large Hunter of the screen for choosing one into a see-through picture that the interface shows.
#pragma once
#import <Metal/Metal.h>

#include <atomic>
#include <memory>
#include <string>

#include "metal/finish_painter.h"
#include "metal/pictures.h"
#include "ui/hunter_show.h"

namespace ph {

class HunterRenderer {
public:
    // `packed` is the folder with compressed pictures, see PictureLoader.
    bool start(id<MTLDevice> device, NSURL* shaders, NSURL* packed, std::string& error);

    // For HunterShow, on its loading thread.
    std::shared_ptr<void> prepare(const HunterStage& stage, const std::atomic<bool>& stop, std::string& error) const;

    // Draws the stage as it is now. `prepared` comes from prepare(), and `slot` counts the frames in flight, up to three.
    // The picture is good for as long as nothing else is drawn, and its colours already count its opacity.
    id<MTLTexture> draw(id<MTLCommandBuffer> commands, const HunterStage& stage, void* prepared, const GpuStage& light, NSUInteger width, NSUInteger height, uint32_t slot);
    void forget_picture() { picture_ = colour4_ = depth4_ = nil; }  // It is as large as the screen.

private:
    struct Prepared;
    id<MTLTexture> texture(MTLPixelFormat format, NSUInteger width, NSUInteger height, MTLTextureUsage usage, NSUInteger samples, bool only_while_drawing) const;
    void draw_parts(id<MTLRenderCommandEncoder> pass, const Scene& scene, const Prepared& p, uint32_t slot, id<MTLRenderPipelineState> solid, id<MTLRenderPipelineState> holes, bool lit) const;

    id<MTLDevice> device_;
    std::unique_ptr<PictureLoader> pictures_;
    FinishPainter painter_;
    id<MTLComputePipelineState> bend_;
    id<MTLRenderPipelineState> shadow_solid_, shadow_holes_, solid_, holes_, ground_;
    id<MTLDepthStencilState> shadow_depth_, solid_depth_, ground_depth_;
    id<MTLTexture> shadow_, blank_, picture_, colour4_, depth4_;
};

}  // namespace ph
