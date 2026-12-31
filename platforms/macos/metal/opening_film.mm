#import "metal/opening_film.h"

#import <MetalKit/MetalKit.h>

namespace ph {
namespace {
constexpr NSUInteger kSamples = 4;
}

std::unique_ptr<OpeningFilm> OpeningFilm::create(id<MTLDevice> device, NSURL* shaders, const std::string& pictures, std::string& error) {
    auto film = std::make_unique<OpeningFilm>();
    film->device_ = device;
    film->queue_ = [device newCommandQueue];
    NSError* e = nil;
    id<MTLLibrary> library = [device newLibraryWithURL:shaders error:&e];
    const auto pipeline = [&](NSString* vertex, NSString* fragment, NSUInteger samples, bool over) -> id<MTLRenderPipelineState> {
        if (!library) return nil;
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = @"Opening";
        d.vertexFunction = [library newFunctionWithName:vertex];
        d.fragmentFunction = [library newFunctionWithName:fragment];
        d.rasterSampleCount = samples;
        MTLRenderPipelineColorAttachmentDescriptor* c = d.colorAttachments[0];
        c.pixelFormat = kFormat;
        c.blendingEnabled = over;
        c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
        c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
        return [device newRenderPipelineStateWithDescriptor:d error:&e];
    };
    film->shapes_ = pipeline(@"film_vertex", @"film_fragment", kSamples, true);
    film->screen_ = pipeline(@"film_screen_vertex", @"film_screen_fragment", kSamples, false);
    film->over_ = pipeline(@"film_screen_vertex", @"film_over_fragment", 1, true);
    if (!film->shapes_ || !film->screen_ || !film->over_) return error = std::string("Could not prepare the opening: ") + (e ? e.localizedDescription.UTF8String : "no shaders"), nullptr;

    MTKTextureLoader* loader = [[MTKTextureLoader alloc] initWithDevice:device];
    const auto load = [&](const char* name) {
        NSURL* file = [[NSURL fileURLWithPath:@(pictures.c_str())] URLByAppendingPathComponent:@(name)];
        return [loader newTextureWithContentsOfURL:file options:@{MTKTextureLoaderOptionSRGB : @NO, MTKTextureLoaderOptionAllocateMipmaps : @YES, MTKTextureLoaderOptionGenerateMipmaps : @YES} error:&e];
    };
    film->hills_ = load("hills.webp");
    film->logo_ = load("logo.webp");
    if (!film->hills_ || !film->logo_) return error = std::string("A picture of the opening is missing: ") + (e ? e.localizedDescription.UTF8String : ""), nullptr;
    return film;
}

id<MTLTexture> OpeningFilm::own(id<MTLTexture> __strong& kept, id<MTLTexture> like, bool many, bool read) {
    if (kept && kept.width == like.width && kept.height == like.height) return kept;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kFormat width:like.width height:like.height mipmapped:NO];
    if (many) d.textureType = MTLTextureType2DMultisample, d.sampleCount = kSamples;
    d.usage = MTLTextureUsageRenderTarget | (read ? MTLTextureUsageShaderRead : 0);
    // The samples only live while a pass runs. Not every chip can leave them out of memory.
    d.storageMode = many && [device_ supportsFamily:MTLGPUFamilyApple1] ? MTLStorageModeMemoryless : MTLStorageModePrivate;
    return kept = [device_ newTextureWithDescriptor:d];
}

// A new one each time: the film is short, and the chip may still read the last.
id<MTLBuffer> OpeningFilm::corners(const std::vector<GpuFilmCorner>& all) {
    return all.empty() ? nil : [device_ newBufferWithBytes:all.data() length:all.size() * sizeof(GpuFilmCorner) options:MTLResourceStorageModeShared];
}

void OpeningFilm::draw(id<MTLCommandBuffer> commands, const OpeningLook& look, id<MTLTexture> target) {
    const float2 size{float(target.width), float(target.height)};
    const OpeningPicture picture = opening_picture(look, size);
    const auto begin = [&](id<MTLTexture> soft, id<MTLTexture> into, NSString* what) {
        MTLRenderPassDescriptor* pass = [MTLRenderPassDescriptor renderPassDescriptor];
        pass.colorAttachments[0].texture = soft;
        pass.colorAttachments[0].resolveTexture = into;
        pass.colorAttachments[0].loadAction = MTLLoadActionClear;
        pass.colorAttachments[0].clearColor = MTLClearColorMake(0, 0, 0, 0);
        pass.colorAttachments[0].storeAction = MTLStoreActionMultisampleResolve;
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:pass];
        enc.label = what;
        return enc;
    };
    const auto shapes = [&](id<MTLRenderCommandEncoder> enc, const std::vector<GpuFilmCorner>& all) {
        if (all.empty()) return;
        [enc setRenderPipelineState:shapes_];
        [enc setVertexBuffer:corners(all) offset:0 atIndex:0];
        [enc setVertexBytes:&picture.frame length:sizeof picture.frame atIndex:1];
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:all.size()];
    };

    id<MTLTexture> const ninja = own(ninja_, target, false, true);
    id<MTLRenderCommandEncoder> enc = begin(own(ninja_soft_, target, true, false), ninja, @"Ninja");
    shapes(enc, picture.ninja);
    [enc endEncoding];

    enc = begin(own(soft_, target, true, false), target, @"Lake");
    [enc setRenderPipelineState:screen_];
    [enc setFragmentBytes:&picture.frame length:sizeof picture.frame atIndex:0];
    [enc setFragmentBytes:&size length:sizeof size atIndex:1];
    [enc setFragmentTexture:hills_ atIndex:0];
    [enc setFragmentTexture:logo_ atIndex:1];
    [enc setFragmentTexture:ninja atIndex:2];
    [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    shapes(enc, picture.effects);
    [enc endEncoding];
}

void OpeningFilm::draw_over(const OpeningLook& look, id<MTLTexture> game) {
    id<MTLCommandBuffer> commands = [queue_ commandBuffer];
    id<MTLTexture> const film = own(finished_, game, false, true);
    draw(commands, look, film);
    MTLRenderPassDescriptor* pass = [MTLRenderPassDescriptor renderPassDescriptor];
    pass.colorAttachments[0].texture = game;
    pass.colorAttachments[0].loadAction = MTLLoadActionLoad;
    pass.colorAttachments[0].storeAction = MTLStoreActionStore;
    id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:pass];
    [enc setRenderPipelineState:over_];
    [enc setFragmentTexture:film atIndex:0];
    [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [enc endEncoding];
    [commands commit];
    [commands waitUntilCompleted];
}

}  // namespace ph
