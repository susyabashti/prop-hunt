#import "metal/effects_renderer.h"

#include <algorithm>
#include <cmath>

namespace ph {
namespace {

// How much smoke may be drawn in one frame, in screens covered once at the size of the smaller picture.
constexpr float kMostSmoke = 0.30f;

// The same layout as in shaders/effects.metal.
struct SmokeArea {
    float2 from, to;
    float step, unused = 0;
};

}  // namespace

bool EffectsRenderer::start(id<MTLDevice> device, id<MTLLibrary> library, id<MTLCommandQueue> queue, MTLPixelFormat colour, MTLPixelFormat depth,
                            NSUInteger samples, int slots, NSError** e) {
    device_ = device;
    const auto function = [&](NSString* name, int layer) {
        MTLFunctionConstantValues* values = [MTLFunctionConstantValues new];
        [values setConstantValue:&layer type:MTLDataTypeInt atIndex:0];
        return [library newFunctionWithName:name constantValues:values error:e];
    };
    MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
    d.depthAttachmentPixelFormat = depth;
    d.rasterSampleCount = samples;
    // The colour already counts its opacity. So the same draw can cover, as smoke does, or only add, as light does.
    MTLRenderPipelineColorAttachmentDescriptor* c = d.colorAttachments[0];
    c.pixelFormat = colour;
    c.blendingEnabled = YES;
    c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
    c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    const auto pipeline = [&](NSString* label, id<MTLFunction> vertex, id<MTLFunction> fragment) -> id<MTLRenderPipelineState> {
        if (!vertex || !fragment) return nil;
        d.label = label;
        d.vertexFunction = vertex;
        d.fragmentFunction = fragment;
        return [device newRenderPipelineStateWithDescriptor:d error:e];
    };
    flat_ = pipeline(@"Ripples and marks", function(@"sprite_vertex", 0), function(@"sprite_fragment", 0));
    if (flat_) sharp_ = pipeline(@"Sparkles and flames", function(@"sprite_vertex", 2), function(@"sprite_fragment", 2));
    if (sharp_) over_ = pipeline(@"Smoke over the picture", [library newFunctionWithName:@"smoke_over_vertex"], [library newFunctionWithName:@"smoke_over_fragment"]);
    if (!over_) return false;
    d.depthAttachmentPixelFormat = MTLPixelFormatInvalid;
    d.rasterSampleCount = 1;
    c.pixelFormat = MTLPixelFormatRGBA16Float;
    c.blendingEnabled = NO;  // The shader reads what is there and does it.
    smoke_ = pipeline(@"Smoke", function(@"sprite_vertex", 1), function(@"smoke_fragment", 1));
    if (!smoke_) return false;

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

void EffectsRenderer::resize(uint32_t width, uint32_t height) {
    width_ = width, height_ = height;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:(width + 1) / 2 height:(height + 1) / 2 mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModePrivate;
    smoke_picture_ = [device_ newTextureWithDescriptor:d];
    smoke_picture_.label = @"Smoke";
    last_ = {};
}

void EffectsRenderer::update(const Scene& scene, const GpuFrame& frame, uint32_t slot) {
    layers_[slot] = {};
    if (!scene.sprites.empty()) layers_[slot] = arrange_sprites(scene.sprites, frame, last_, kMostSmoke, static_cast<GpuSprite*>(sprites_[slot].contents), kMostSprites);
    last_ = layers_[slot];
}

void EffectsRenderer::bind(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light) {
    const float step = float(layers_[slot].step);
    [pass setCullMode:MTLCullModeNone];
    [pass setVertexBuffer:sprites_[slot] offset:0 atIndex:0];
    [pass setVertexBuffer:light.lamps offset:0 atIndex:1];
    [pass setVertexBuffer:light.frame offset:0 atIndex:3];
    [pass setVertexBytes:&step length:sizeof step atIndex:4];
    [pass setVertexTexture:light.shadow atIndex:0];
    [pass setVertexTexture:light.air atIndex:2];
    for (NSUInteger i = 0; i < 3; ++i) [pass setVertexTexture:light.bounce[i] atIndex:3 + i];
    [pass setFragmentBuffer:light.frame offset:0 atIndex:2];
    [pass setFragmentBuffer:sprites_[slot] offset:0 atIndex:4];
    [pass setFragmentTexture:light.half_depth atIndex:7];
    [pass setFragmentTexture:billow_ atIndex:8];
}

void EffectsRenderer::draw_layer(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, int first, int count) {
    if (count == 0) return;
    [pass setRenderPipelineState:pipeline];
    [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:8 instanceCount:NSUInteger(count) baseInstance:NSUInteger(first)];
}

void EffectsRenderer::draw_smoke(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light) {
    const SpriteLayers& l = layers_[slot];
    if (l.smoke == 0) return;
    const float step = float(l.step), w = float(width_) / step, h = float(height_) / step;
    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    d.colorAttachments[0].texture = smoke_picture_;
    d.colorAttachments[0].loadAction = MTLLoadActionClear;
    d.colorAttachments[0].clearColor = MTLClearColorMake(0, 0, 0, 0);
    d.colorAttachments[0].storeAction = MTLStoreActionStore;
    d.renderTargetWidth = std::min(NSUInteger(std::ceil(w)), smoke_picture_.width);
    d.renderTargetHeight = std::min(NSUInteger(std::ceil(h)), smoke_picture_.height);
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Smoke";
    [pass setViewport:{0, 0, double(w), double(h), 0, 1}];
    bind(pass, slot, light);
    [pass setFragmentBytes:&step length:sizeof step atIndex:5];
    draw_layer(pass, smoke_, l.flat, l.smoke);
    [pass endEncoding];
}

void EffectsRenderer::draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light) {
    const SpriteLayers& l = layers_[slot];
    if (l.flat + l.smoke + l.sharp == 0) return;
    bind(pass, slot, light);
    draw_layer(pass, flat_, 0, l.flat);
    if (l.smoke > 0) {
        const SmokeArea area = {l.from, l.to, float(l.step)};
        [pass setRenderPipelineState:over_];
        [pass setVertexBytes:&area length:sizeof area atIndex:0];
        [pass setFragmentBytes:&area length:sizeof area atIndex:5];
        [pass setFragmentTexture:smoke_picture_ atIndex:9];
        [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4];
        [pass setVertexBuffer:sprites_[slot] offset:0 atIndex:0];
    }
    draw_layer(pass, sharp_, l.flat + l.smoke, l.sharp);
}

}  // namespace ph
