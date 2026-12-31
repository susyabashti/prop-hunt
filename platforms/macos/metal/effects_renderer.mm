#import "metal/effects_renderer.h"

#include <algorithm>
#include <cmath>

#include "metal/together.h"

namespace ph {
namespace {

// Drawing smoke like something solid slows the main pass down, so it has to hide at least this much of the screen.
constexpr float kWorthAWall = 0.05f;
bool has_wall(const SpriteLayers& l) { return l.smoke > 0 && l.hidden >= kWorthAWall; }

// Of the smaller picture: the smoke itself, how far away it is, and what is only needed while it is drawn.
constexpr MTLPixelFormat kSmokeFormats[3] = {MTLPixelFormatRGBA16Float, MTLPixelFormatRG16Float, MTLPixelFormatRGBA16Float};

// The same layout as in shaders/effects.metal.
struct SmokeArea {
    float2 from, to, points;
    float step, solid;
};
SmokeArea area_of(const SpriteLayers& l, uint32_t width, uint32_t height) {
    const float step = float(l.step);
    return {l.from, l.to, {std::ceil(float(width) / step), std::ceil(float(height) / step)}, step, has_wall(l) ? 0.985f : 2.f};
}

}  // namespace

bool EffectsRenderer::start(id<MTLDevice> device, id<MTLLibrary> library, id<MTLCommandQueue> queue, MTLPixelFormat colour, MTLPixelFormat depth,
                            NSUInteger samples, int slots, NSError** e) {
    device_ = device;
    const auto function = [&](NSString* name, int layer, bool solid = false) {
        MTLFunctionConstantValues* values = [MTLFunctionConstantValues new];
        [values setConstantValue:&layer type:MTLDataTypeInt atIndex:0];
        [values setConstantValue:&solid type:MTLDataTypeBool atIndex:1];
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
    Together all;
    const auto pipeline = [&](id<MTLRenderPipelineState> __strong& to, NSString* label, id<MTLFunction> vertex, id<MTLFunction> fragment) {
        MTLRenderPipelineDescriptor* own = [d copy];  // As it is now. The next ones change it.
        own.label = label;
        own.vertexFunction = vertex;
        own.fragmentFunction = fragment;
        all.add([=, &to](NSError** why) { return vertex && fragment && (to = [device newRenderPipelineStateWithDescriptor:own error:why]) != nil; });
    };
    pipeline(flat_, @"Ripples and marks", function(@"sprite_vertex", 0), function(@"sprite_fragment", 0));
    pipeline(sharp_, @"Sparkles and flames", function(@"sprite_vertex", 2), function(@"sprite_fragment", 2));
    id<MTLFunction> over = [library newFunctionWithName:@"smoke_over_vertex"];
    pipeline(over_, @"Smoke over the picture", over, function(@"smoke_over_fragment", 1));
    c.blendingEnabled = NO;
    pipeline(wall_, @"Smoke that hides everything", over, function(@"smoke_over_fragment", 1, true));

    // The shader reads what is there and blends by itself.
    d.depthAttachmentPixelFormat = MTLPixelFormatInvalid;
    d.rasterSampleCount = 1;
    for (NSUInteger i = 0; i < 3; ++i) d.colorAttachments[i].pixelFormat = kSmokeFormats[i];
    pipeline(start_, @"Scene behind the smoke", [library newFunctionWithName:@"smoke_start_vertex"], [library newFunctionWithName:@"smoke_start_fragment"]);
    pipeline(smoke_, @"Smoke", function(@"sprite_vertex", 1), function(@"smoke_fragment", 1));
    pipeline(cloud_, @"Clouds", [library newFunctionWithName:@"cloud_vertex"], [library newFunctionWithName:@"cloud_fragment"]);
    for (NSUInteger i = 1; i < 3; ++i) d.colorAttachments[i].pixelFormat = MTLPixelFormatInvalid;
    pipeline(smooth_, @"Smoother smoke", [library newFunctionWithName:@"smoke_start_vertex"], [library newFunctionWithName:@"smoke_smooth_fragment"]);
    id<MTLFunction> sun = [library newFunctionWithName:@"cloud_sun"];
    all.add([=, this](NSError** why) { return sun && (sun_ = [device newComputePipelineStateWithFunction:sun error:why]) != nil; });
    if (!all.run(e)) return false;
    suns_ = [device newBufferWithLength:PH_MAX_CLOUDS * PH_CLOUD_SUNS * sizeof(float) options:MTLResourceStorageModePrivate];
    suns_.label = @"Sun on the clouds";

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

    MTLTextureDescriptor* n = [MTLTextureDescriptor new];
    n.textureType = MTLTextureType3D;
    n.pixelFormat = MTLPixelFormatRG8Unorm;
    n.width = n.height = n.depth = PH_CLOUD_NOISE;
    n.usage = MTLTextureUsageShaderRead;
    n.storageMode = MTLStorageModeShared;
    cloud_noise_ = [device newTextureWithDescriptor:n];
    cloud_noise_.label = @"Billows of clouds";
    [cloud_noise_ replaceRegion:MTLRegionMake3D(0, 0, 0, PH_CLOUD_NOISE, PH_CLOUD_NOISE, PH_CLOUD_NOISE) mipmapLevel:0 slice:0 withBytes:cloud_noise().data()
                    bytesPerRow:PH_CLOUD_NOISE * 2 bytesPerImage:PH_CLOUD_NOISE * PH_CLOUD_NOISE * 2];

    for (int i = 0; i < std::min(slots, kMostSlots); ++i) sprites_[i] = [device newBufferWithLength:kMostSprites * sizeof(GpuSprite) options:MTLResourceStorageModeShared];
    return true;
}

void EffectsRenderer::resize(uint32_t width, uint32_t height) {
    width_ = width, height_ = height;
    for (NSUInteger i = 0; i < 3; ++i) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kSmokeFormats[i] width:(width + 1) / 2 height:(height + 1) / 2 mipmapped:NO];
        const bool kept = i < 2;
        d.usage = kept ? MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead : MTLTextureUsageRenderTarget;
        d.storageMode = kept ? MTLStorageModePrivate : MTLStorageModeMemoryless;
        smoke_pictures_[i] = [device_ newTextureWithDescriptor:d];
        smoke_pictures_[i].label = @"Smoke";
        if (i > 0) continue;
        smooth_picture_ = [device_ newTextureWithDescriptor:d];
        smooth_picture_.label = @"Smoother smoke";
    }
    last_ = {};
}

void EffectsRenderer::let_go() {
    for (auto& picture : smoke_pictures_) picture = nil;
    smooth_picture_ = nil;
}

void EffectsRenderer::update(const Scene& scene, const GpuFrame& frame, float eye, uint32_t slot) {
    layers_[slot] = {};
    if (!scene.sprites.empty() || !scene.clouds.empty()) {
        const auto sprites = static_cast<GpuSprite*>(sprites_[slot].contents);
        SpriteLayers& l = layers_[slot] = arrange_sprites(scene.sprites, frame, last_, most_smoke_, sprites, kMostSprites, scene.clouds);
        send_clouds(scene, slot);
        keep_from_glaring(sprites, l.flat + l.smoke + l.sharp, eye);
    }
    last_ = layers_[slot];
}

void EffectsRenderer::send_clouds(const Scene& scene, uint32_t slot) {
    for (size_t i = 0; i < std::min(scene.clouds.size(), size_t(PH_MAX_CLOUDS)); ++i) {
        const SmokeCloud& c = *scene.clouds[i];
        Grids& g = grids_[slot][i];
        const NSUInteger across = NSUInteger(c.across), high = NSUInteger(c.high), deep = NSUInteger(c.deep);
        if (!g.air || g.air.width != across || g.air.height != high || g.air.depth != deep) {
            MTLTextureDescriptor* d = [MTLTextureDescriptor new];
            d.textureType = MTLTextureType3D;
            d.width = across, d.height = high, d.depth = deep;
            d.usage = MTLTextureUsageShaderRead;
            d.storageMode = MTLStorageModeShared;
            d.pixelFormat = MTLPixelFormatRGBA16Float;
            g.air = [device_ newTextureWithDescriptor:d];
            d.pixelFormat = MTLPixelFormatRG8Unorm;
            g.light = [device_ newTextureWithDescriptor:d];
            g.air.label = @"Air of a cloud", g.light.label = @"Light in a cloud";
        }
        const MTLRegion all = MTLRegionMake3D(0, 0, 0, across, high, deep);
        [g.air replaceRegion:all mipmapLevel:0 slice:0 withBytes:c.air.data() bytesPerRow:across * 8 bytesPerImage:across * high * 8];
        [g.light replaceRegion:all mipmapLevel:0 slice:0 withBytes:c.light.data() bytesPerRow:across * 2 bytesPerImage:across * high * 2];
        g.cloud = c.gpu;
    }
}

void EffectsRenderer::find_sun(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light) {
    const SpriteLayers& l = layers_[slot];
    const auto all = static_cast<const GpuSprite*>(sprites_[slot].contents);
    id<MTLComputeCommandEncoder> pass = nil;
    for (int i = l.flat; i < l.flat + l.smoke; ++i) {
        if (int(all[i].look.x) != PH_SPRITE_CLOUD) continue;
        if (!pass) {
            pass = [commands computeCommandEncoderWithDispatchType:MTLDispatchTypeConcurrent];
            pass.label = @"Sun on the clouds";
            [pass setComputePipelineState:sun_];
            [pass setBuffer:light.frame offset:0 atIndex:1];
            [pass setTexture:light.shadow atIndex:0];
        }
        const size_t which = size_t(all[i].look.z);
        const Grids& g = grids_[slot][which];
        [pass setBuffer:suns_ offset:which * PH_CLOUD_SUNS * sizeof(float) atIndex:0];
        [pass setBytes:&g.cloud length:sizeof g.cloud atIndex:2];
        [pass setTexture:g.air atIndex:1];
        [pass dispatchThreads:MTLSizeMake(PH_CLOUD_SUNS, 1, 1) threadsPerThreadgroup:MTLSizeMake(PH_CLOUD_SUNS, 1, 1)];
    }
    [pass endEncoding];
}

void EffectsRenderer::draw_cloud(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light, int sprite) {
    const size_t which = size_t(static_cast<const GpuSprite*>(sprites_[slot].contents)[sprite].look.z);
    const Grids& g = grids_[slot][which];
    [pass setRenderPipelineState:cloud_];
    [pass setVertexBytes:&g.cloud length:sizeof g.cloud atIndex:5];
    [pass setFragmentBytes:&g.cloud length:sizeof g.cloud atIndex:6];
    [pass setFragmentBuffer:suns_ offset:which * PH_CLOUD_SUNS * sizeof(float) atIndex:7];
    [pass setFragmentTexture:light.air atIndex:2];
    [pass setFragmentTexture:g.air atIndex:11];
    [pass setFragmentTexture:g.light atIndex:12];
    [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:1 baseInstance:NSUInteger(sprite)];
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
    [pass setFragmentTexture:cloud_noise_ atIndex:13];
}

void EffectsRenderer::draw_layer(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, int first, int count) {
    if (count == 0) return;
    [pass setRenderPipelineState:pipeline];
    [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:8 instanceCount:NSUInteger(count) baseInstance:NSUInteger(first)];
}

void EffectsRenderer::draw_smoke(id<MTLCommandBuffer> commands, uint32_t slot, const Light& light) {
    const SpriteLayers& l = layers_[slot];
    if (l.smoke == 0) return;
    find_sun(commands, slot, light);
    const SmokeArea area = area_of(l, width_, height_);
    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    for (NSUInteger i = 0; i < 3; ++i) {
        d.colorAttachments[i].texture = smoke_pictures_[i];
        d.colorAttachments[i].loadAction = MTLLoadActionDontCare;
        d.colorAttachments[i].storeAction = i < 2 ? MTLStoreActionStore : MTLStoreActionDontCare;
    }
    d.renderTargetWidth = NSUInteger(area.points.x);
    d.renderTargetHeight = NSUInteger(area.points.y);
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Smoke";
    [pass setViewport:{0, 0, double(area.points.x), double(area.points.y), 0, 1}];
    // The rest of the picture is never read. The part with smoke is, and a little more where it is smoothed.
    const auto edge = [&](float at, float most) { return NSUInteger(std::clamp(at, 0.f, most)); };
    const NSUInteger x = edge(l.from.x / area.step - 2, area.points.x), y = edge(l.from.y / area.step - 2, area.points.y);
    const MTLScissorRect part = {x, y, edge(std::ceil(l.to.x / area.step) + 2, area.points.x) - x, edge(std::ceil(l.to.y / area.step) + 2, area.points.y) - y};
    [pass setScissorRect:part];
    bind(pass, slot, light);
    [pass setFragmentBytes:&area length:sizeof area atIndex:5];
    [pass setRenderPipelineState:start_];
    [pass drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    // Strictly in order, whatever kind each of them is.
    const auto all = static_cast<const GpuSprite*>(sprites_[slot].contents);
    for (int i = l.flat, first = i; i <= l.flat + l.smoke; ++i) {
        const bool cloud = i < l.flat + l.smoke && int(all[i].look.x) == PH_SPRITE_CLOUD;
        if (!cloud && i < l.flat + l.smoke) continue;
        draw_layer(pass, smoke_, first, i - first);
        if (cloud) draw_cloud(pass, slot, light, i);
        first = i + 1;
    }
    [pass endEncoding];

    MTLRenderPassDescriptor* s = [MTLRenderPassDescriptor renderPassDescriptor];
    s.colorAttachments[0].texture = smooth_picture_;
    s.colorAttachments[0].loadAction = MTLLoadActionDontCare;
    s.colorAttachments[0].storeAction = MTLStoreActionStore;
    s.renderTargetWidth = d.renderTargetWidth, s.renderTargetHeight = d.renderTargetHeight;
    pass = [commands renderCommandEncoderWithDescriptor:s];
    pass.label = @"Smoother smoke";
    [pass setScissorRect:part];
    [pass setRenderPipelineState:smooth_];
    [pass setFragmentTexture:smoke_pictures_[0] atIndex:9];
    [pass drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [pass endEncoding];
}

void EffectsRenderer::lay_smoke(id<MTLRenderCommandEncoder> pass, id<MTLRenderPipelineState> pipeline, uint32_t slot, const Light& light) {
    if (layers_[slot].smoke == 0) return;
    const SmokeArea area = area_of(layers_[slot], width_, height_);
    [pass setCullMode:MTLCullModeNone];
    [pass setRenderPipelineState:pipeline];
    [pass setVertexBytes:&area length:sizeof area atIndex:0];
    [pass setVertexBuffer:light.frame offset:0 atIndex:3];
    [pass setFragmentBuffer:light.frame offset:0 atIndex:2];
    [pass setFragmentBytes:&area length:sizeof area atIndex:5];
    [pass setFragmentTexture:smooth_picture_ atIndex:9];
    [pass setFragmentTexture:smoke_pictures_[1] atIndex:10];
    [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4];
}

void EffectsRenderer::draw_wall(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light) {
    if (has_wall(layers_[slot])) lay_smoke(pass, wall_, slot, light);
}

void EffectsRenderer::draw(id<MTLRenderCommandEncoder> pass, uint32_t slot, const Light& light) {
    const SpriteLayers& l = layers_[slot];
    if (l.flat + l.smoke + l.sharp == 0) return;
    bind(pass, slot, light);
    draw_layer(pass, flat_, 0, l.flat);
    lay_smoke(pass, over_, slot, light);
    [pass setVertexBuffer:sprites_[slot] offset:0 atIndex:0];
    draw_layer(pass, sharp_, l.flat + l.smoke, l.sharp);
}

}  // namespace ph
