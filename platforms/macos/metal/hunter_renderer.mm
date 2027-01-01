#import "metal/hunter_renderer.h"

#include <algorithm>
#include <map>
#include <vector>

#include "metal/together.h"

namespace ph {
namespace {

constexpr NSUInteger kSamples = 4, kShadowPixels = 2048, kSlots = 3;
constexpr MTLPixelFormat kColour = MTLPixelFormatRGBA8Unorm, kDepth = MTLPixelFormatDepth32Float;

bool fail(std::string& error, NSString* what, NSError* e) {
    error = [NSString stringWithFormat:@"%@%@%@", what, e ? @": " : @"", e ? e.localizedDescription : @""].UTF8String;
    return false;
}

}  // namespace

// What stays the same while one Hunter is on show, and what changes with each frame.
struct HunterRenderer::Prepared {
    id<MTLBuffer> vertices, indices, influences, morphs;
    id<MTLBuffer> bones[kSlots], bent;
    std::vector<id<MTLTexture>> images;  // One for each of the scene's. Null where there is none.
    std::vector<std::shared_ptr<const PaintedSheets>> painted;  // Those of them that were painted.
    id<MTLTexture> around;
};

bool HunterRenderer::start(id<MTLDevice> device, NSURL* shaders, NSURL* packed, std::string& error) {
    device_ = device;
    pictures_ = std::make_unique<PictureLoader>(device, packed);
    NSError* e = nil;
    id<MTLLibrary> library = [device newLibraryWithURL:shaders error:&e];
    if (!library) return fail(error, @"Could not prepare the Hunters", e);
    fabrics_ = load_fabrics(device, [shaders.URLByDeletingLastPathComponent URLByAppendingPathComponent:@"content/fabrics/fabrics.jpg"]);
    Together all;
    all.add([=, this](NSError** why) { return painter_.start(device, library, why); });
    all.add([=, this](NSError** why) { return (bend_ = [device newComputePipelineStateWithFunction:[library newFunctionWithName:@"bend"] error:why]) != nil; });
    const auto pipeline = [&](id<MTLRenderPipelineState> __strong& to, NSString* vertex, NSString* fragment, bool lit) {
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = fragment ?: vertex;
        d.vertexFunction = [library newFunctionWithName:vertex];
        d.fragmentFunction = fragment ? [library newFunctionWithName:fragment] : nil;
        d.depthAttachmentPixelFormat = kDepth;
        if (lit) {
            d.colorAttachments[0].pixelFormat = kColour;
            d.rasterSampleCount = kSamples;
        }
        if ([fragment isEqualToString:@"stage_hole_fragment"]) d.alphaToCoverageEnabled = d.alphaToOneEnabled = YES;
        if ([fragment isEqualToString:@"stage_ground_fragment"]) {  // Its colour already counts its opacity.
            MTLRenderPipelineColorAttachmentDescriptor* c = d.colorAttachments[0];
            c.blendingEnabled = YES;
            c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
            c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
        }
        all.add([=, &to](NSError** why) { return (to = [device newRenderPipelineStateWithDescriptor:d error:why]) != nil; });
    };
    pipeline(shadow_solid_, @"stage_shadow_vertex", nil, false);
    pipeline(shadow_holes_, @"stage_shadow_vertex", @"stage_shadow_fragment", false);
    pipeline(solid_, @"stage_vertex", @"stage_fragment", true);
    pipeline(holes_, @"stage_vertex", @"stage_hole_fragment", true);
    pipeline(ground_, @"stage_ground_vertex", @"stage_ground_fragment", true);
    if (!all.run(&e)) return fail(error, @"Could not prepare the Hunters", e);

    const auto depth = [&](MTLCompareFunction compare, bool writes) {
        MTLDepthStencilDescriptor* d = [MTLDepthStencilDescriptor new];
        d.depthCompareFunction = compare;
        d.depthWriteEnabled = writes;
        return [device newDepthStencilStateWithDescriptor:d];
    };
    shadow_depth_ = depth(MTLCompareFunctionLess, true);
    solid_depth_ = depth(MTLCompareFunctionGreater, true);
    ground_depth_ = depth(MTLCompareFunctionGreater, false);

    shadow_ = texture(kDepth, kShadowPixels, kShadowPixels, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead, 1, false);
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kColour width:1 height:1 mipmapped:NO];
    blank_ = [device newTextureWithDescriptor:d];
    const uint32_t white = 0xFFFFFFFF;
    [blank_ replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 withBytes:&white bytesPerRow:4];
    return true;
}

id<MTLTexture> HunterRenderer::texture(MTLPixelFormat format, NSUInteger width, NSUInteger height, MTLTextureUsage usage, NSUInteger samples, bool only_while_drawing) const {
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:width height:height mipmapped:NO];
    d.usage = usage;
    // Apple's chips keep these in their own small memory, and never write them out.
    d.storageMode = only_while_drawing && [device_ supportsFamily:MTLGPUFamilyApple1] ? MTLStorageModeMemoryless : MTLStorageModePrivate;
    if (samples > 1) {
        d.textureType = MTLTextureType2DMultisample;
        d.sampleCount = samples;
    }
    return [device_ newTextureWithDescriptor:d];
}

std::shared_ptr<const PaintedSheets> HunterRenderer::painted(const std::shared_ptr<const Painting>& painting, const std::atomic<bool>& stop, NSError** e) const {
    {
        std::lock_guard lock(known_mutex_);
        for (const Known& k : known_)
            if (k.painting.lock() == painting)
                if (auto sheets = k.sheets.lock()) return sheets;
    }
    const auto sheets = std::make_shared<const PaintedSheets>(painter_.paint_gently(*painting, *pictures_, stop, e));
    if (!(*sheets)[0]) return nullptr;
    std::lock_guard lock(known_mutex_);
    std::erase_if(known_, [](const Known& k) { return k.painting.expired() || k.sheets.expired(); });
    known_.push_back({painting, sheets});
    return sheets;
}

std::shared_ptr<void> HunterRenderer::prepare(const OnStage& stage, const std::atomic<bool>& stop, std::string& error) const {
    auto p = std::make_shared<Prepared>();
    const Scene& scene = stage.scene();
    @autoreleasepool {
        const auto buffer = [&](const void* data, size_t size, MTLResourceOptions options = MTLResourceStorageModeShared) {
            return data && size ? [device_ newBufferWithBytes:data length:size options:options] : [device_ newBufferWithLength:std::max<size_t>(size, 16) options:options];
        };
        p->vertices = buffer(scene.vertices.data(), scene.vertices.size() * sizeof(GpuVertex));
        p->indices = buffer(scene.indices.data(), scene.indices.size() * 4);
        p->influences = buffer(scene.influences.data(), scene.influences.size() * sizeof(GpuInfluence));
        p->morphs = buffer(scene.morphs.data(), scene.morphs.size() * sizeof(GpuMorph));
        for (id<MTLBuffer> __strong& b : p->bones) b = buffer(nullptr, scene.bones.size() * sizeof(float4x4));
        p->bent = buffer(nullptr, scene.bent_vertices * sizeof(GpuVertex), MTLResourceStorageModePrivate);

        const Surroundings& s = stage.surroundings();
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:NSUInteger(s.width) height:NSUInteger(s.height) mipmapped:NO];
        d.textureType = MTLTextureType2DArray;
        d.arrayLength = PH_STAGE_ROUGHNESSES;
        p->around = [device_ newTextureWithDescriptor:d];
        const NSUInteger row = NSUInteger(s.width) * sizeof(packed_half4x16);
        for (NSUInteger i = 0; i < PH_STAGE_ROUGHNESSES; ++i)
            [p->around replaceRegion:MTLRegionMake2D(0, 0, NSUInteger(s.width), NSUInteger(s.height)) mipmapLevel:0 slice:i withBytes:s.mirrored[i].data() bytesPerRow:row bytesPerImage:row * NSUInteger(s.height)];

        p->images.resize(scene.images.size());
        id<MTLTexture> __strong* const images = p->images.data();
        dispatch_apply(scene.images.size(), DISPATCH_APPLY_AUTO, ^(size_t i) {
            @autoreleasepool {
                if (!stop && !scene.images[i].painting) images[i] = pictures_->load(scene.images[i], nil);
            }
        });
        // The pictures of weapons and gloves are painted here, by their finish.
        std::map<const Painting*, std::shared_ptr<const PaintedSheets>> sheets_of;
        for (size_t i = 0; i < p->images.size(); ++i) {
            const ImageFile& image = scene.images[i];
            if (image.painting) {
                const auto [sheets, is_new] = sheets_of.try_emplace(image.painting.get());
                NSError* e = nil;
                if (is_new) p->painted.push_back(sheets->second = painted(image.painting, stop, &e));
                p->images[i] = sheets->second ? (*sheets->second)[size_t(image.sheet)] : nil;
                if (!p->images[i] && !stop) return fail(error, @"Could not paint the weapon", e), nullptr;
            }
            if (stop) return nullptr;
            if (!p->images[i]) return error = "Could not read the picture " + image.name, nullptr;
        }
    }
    return p;
}

void HunterRenderer::draw_parts(id<MTLRenderCommandEncoder> pass, const Scene& scene, const Prepared& p, id<MTLRenderPipelineState> solid, id<MTLRenderPipelineState> holes, bool lit) const {
    id<MTLRenderPipelineState> set = nil;
    for (const Instance& i : scene.instances) {
        if (!i.shown) continue;
        const Mesh& mesh = scene.meshes[i.mesh];
        const GpuMaterial& m = scene.materials[i.material];
        id<MTLRenderPipelineState> wanted = m.image_use.z > 0 ? holes : solid;
        if (wanted != set) [pass setRenderPipelineState:set = wanted];
        [pass setVertexBuffer:mesh.bend >= 0 ? p.bent : p.vertices offset:0 atIndex:0];
        [pass setVertexBytes:&i.transform length:sizeof i.transform atIndex:1];
        [pass setFragmentBytes:&m length:sizeof m atIndex:0];
        const uint32_t images[] = {m.colour_image, m.surface_image, m.normal_image, m.glow_image};
        for (NSUInteger k = 0; k < (lit ? 4 : 1); ++k) [pass setFragmentTexture:images[k] ? p.images[images[k] - 1] : blank_ atIndex:k];
        if (lit) [pass setFragmentTexture:m.fabric_image ? p.images[m.fabric_image - 1] : blank_ atIndex:6];
        [pass drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:mesh.gpu.index_count indexType:MTLIndexTypeUInt32 indexBuffer:p.indices
                  indexBufferOffset:mesh.gpu.first_index * 4 instanceCount:1 baseVertex:NSInteger(mesh.gpu.base_vertex) baseInstance:0];
    }
}

id<MTLTexture> HunterRenderer::draw(id<MTLCommandBuffer> commands, const OnStage& stage, void* prepared, const GpuStage& light, NSUInteger width, NSUInteger height, MTLScissorRect seen, uint32_t slot) {
    const Prepared& p = *static_cast<const Prepared*>(prepared);
    const Scene& scene = stage.scene();
    slot %= kSlots;
    if (picture_.width != width || picture_.height != height) {
        picture_ = texture(kColour, width, height, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead, 1, false);
        colour4_ = texture(kColour, width, height, MTLTextureUsageRenderTarget, kSamples, true);
        depth4_ = texture(kDepth, width, height, MTLTextureUsageRenderTarget, kSamples, true);
    }

    memcpy(p.bones[slot].contents, scene.bones.data(), scene.bones.size() * sizeof(float4x4));
    id<MTLComputeCommandEncoder> bend = [commands computeCommandEncoder];
    bend.label = @"Bend the Hunter";
    [bend setComputePipelineState:bend_];
    [bend setBuffer:p.vertices offset:0 atIndex:0];
    [bend setBuffer:p.influences offset:0 atIndex:1];
    [bend setBuffer:p.morphs offset:0 atIndex:2];
    [bend setBuffer:p.bones[slot] offset:0 atIndex:3];
    [bend setBuffer:p.bent offset:0 atIndex:5];
    for (const GpuBend& b : scene.bends) {
        [bend setBytes:&b length:sizeof b atIndex:4];
        [bend dispatchThreads:MTLSizeMake(b.vertex_count, 1, 1) threadsPerThreadgroup:MTLSizeMake(bend_.threadExecutionWidth, 1, 1)];
    }
    [bend endEncoding];

    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    d.depthAttachment.texture = shadow_;
    d.depthAttachment.loadAction = MTLLoadActionClear;
    d.depthAttachment.clearDepth = 1;
    d.depthAttachment.storeAction = MTLStoreActionStore;
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Shadow of the Hunter";
    [pass setDepthStencilState:shadow_depth_];
    [pass setVertexBytes:&light length:sizeof light atIndex:2];
    draw_parts(pass, scene, p, shadow_solid_, shadow_holes_, false);
    [pass endEncoding];

    d = [MTLRenderPassDescriptor renderPassDescriptor];
    d.colorAttachments[0].texture = colour4_;
    d.colorAttachments[0].resolveTexture = picture_;
    d.colorAttachments[0].loadAction = MTLLoadActionClear;
    d.colorAttachments[0].clearColor = MTLClearColorMake(0, 0, 0, 0);
    d.colorAttachments[0].storeAction = MTLStoreActionMultisampleResolve;
    d.depthAttachment.texture = depth4_;
    d.depthAttachment.loadAction = MTLLoadActionClear;
    d.depthAttachment.clearDepth = 0;
    d.depthAttachment.storeAction = MTLStoreActionDontCare;
    pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Hunter";
    [pass setScissorRect:seen];
    [pass setFrontFacingWinding:MTLWindingCounterClockwise];
    [pass setDepthStencilState:solid_depth_];
    [pass setVertexBytes:&light length:sizeof light atIndex:2];
    [pass setFragmentBytes:&light length:sizeof light atIndex:1];
    [pass setFragmentTexture:shadow_ atIndex:4];
    [pass setFragmentTexture:p.around atIndex:5];
    [pass setFragmentTexture:fabrics_ atIndex:7];
    draw_parts(pass, scene, p, solid_, holes_, true);
    if (stage.on_ground()) {
        [pass setDepthStencilState:ground_depth_];
        [pass setRenderPipelineState:ground_];
        [pass drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4];
    }
    [pass endEncoding];
    return picture_;
}

}  // namespace ph
