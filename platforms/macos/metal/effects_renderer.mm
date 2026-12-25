#import "metal/effects_renderer.h"

#include <algorithm>

namespace ph {

bool EffectsRenderer::start(id<MTLDevice> device, id<MTLLibrary> library, id<MTLCommandQueue> queue, MTLPixelFormat colour, MTLPixelFormat depth,
                            NSUInteger samples, int slots, NSError** e) {
    MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
    d.label = @"Effects";
    d.vertexFunction = [library newFunctionWithName:@"sprite_vertex"];
    d.fragmentFunction = [library newFunctionWithName:@"sprite_fragment"];
    d.depthAttachmentPixelFormat = depth;
    d.rasterSampleCount = samples;
    // The colour already counts its opacity. So the same draw can cover, as smoke does, or only add, as light does.
    MTLRenderPipelineColorAttachmentDescriptor* c = d.colorAttachments[0];
    c.pixelFormat = colour;
    c.blendingEnabled = YES;
    c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
    c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    pipeline_ = [device newRenderPipelineStateWithDescriptor:d error:e];
    if (!pipeline_) return false;

    const std::vector<uint8_t> picture = make_billow_picture();
    MTLTextureDescriptor* t = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:kBillowSize height:kBillowSize mipmapped:YES];
    t.usage = MTLTextureUsageShaderRead;
    t.storageMode = MTLStorageModeShared;
    billow_ = [device newTextureWithDescriptor:t];
    billow_.label = @"Billows";
    [billow_ replaceRegion:MTLRegionMake2D(0, 0, kBillowSize, kBillowSize) mipmapLevel:0 withBytes:picture.data() bytesPerRow:kBillowSize * 4];
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    [blit generateMipmapsForTexture:billow_];
    [blit endEncoding];
    [commands commit];

    for (int i = 0; i < std::min(slots, kMostSlots); ++i) sprites_[i] = [device newBufferWithLength:kMostSprites * sizeof(GpuSprite) options:MTLResourceStorageModeShared];
    return true;
}

void EffectsRenderer::update(const Scene& scene, const GpuFrame& frame, uint32_t slot) {
    count_[slot] = scene.sprites.empty() ? 0 : order_sprites(scene.sprites, frame, static_cast<GpuSprite*>(sprites_[slot].contents), kMostSprites);
}

void EffectsRenderer::draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, id<MTLBuffer> frame, id<MTLBuffer> lamps, id<MTLTexture> shadow, id<MTLTexture> air,
                           id<MTLTexture> const __strong* bounce, id<MTLTexture> half_depth) {
    if (count_[slot] == 0) return;
    [pass setRenderPipelineState:pipeline_];
    [pass setCullMode:MTLCullModeNone];
    [pass setVertexBuffer:sprites_[slot] offset:0 atIndex:0];
    [pass setVertexBuffer:lamps offset:0 atIndex:1];
    [pass setVertexBuffer:frame offset:0 atIndex:3];
    [pass setVertexTexture:shadow atIndex:0];
    [pass setVertexTexture:air atIndex:2];
    for (NSUInteger i = 0; i < 3; ++i) [pass setVertexTexture:bounce[i] atIndex:3 + i];
    [pass setFragmentBuffer:sprites_[slot] offset:0 atIndex:4];
    [pass setFragmentTexture:half_depth atIndex:7];
    [pass setFragmentTexture:billow_ atIndex:8];
    [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:NSUInteger(count_[slot])];
}

}  // namespace ph
