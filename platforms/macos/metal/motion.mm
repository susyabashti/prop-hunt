#import "metal/motion.h"

#include <algorithm>

#import "metal/upscaling.h"

namespace ph {
namespace {

void run(id<MTLComputeCommandEncoder> pass, id<MTLComputePipelineState> pipeline, id<MTLTexture> fills) {
    [pass setComputePipelineState:pipeline];
    const NSUInteger w = pipeline.threadExecutionWidth;
    [pass dispatchThreads:MTLSizeMake(fills.width, fills.height, 1) threadsPerThreadgroup:MTLSizeMake(w, pipeline.maxTotalThreadsPerThreadgroup / w, 1)];
}

}  // namespace

bool MotionRenderer::start(id<MTLDevice> device, id<MTLLibrary> library, NSError** e) {
    device_ = device;
    const auto compute = [&](NSString* name) { return [device newComputePipelineStateWithFunction:[library newFunctionWithName:name] error:e]; };
    if (!(still_ = compute(@"motion_of_still")) || !(squares_ = compute(@"blur_squares")) || !(around_ = compute(@"blur_around")) || !(blur_ = compute(@"motion_blur"))) return false;
    MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
    d.label = @"Motion of moving things";
    d.vertexFunction = [library newFunctionWithName:@"moving_vertex"];
    d.fragmentFunction = [library newFunctionWithName:@"moving_fragment"];
    d.colorAttachments[0].pixelFormat = kMotionFormat;
    moving_ = [device newRenderPipelineStateWithDescriptor:d error:e];
    return moving_ != nil;
}

void MotionRenderer::resize(NSUInteger width, NSUInteger height, bool blurs, MTLPixelFormat format, MTLTextureUsage depth_use, MTLTextureUsage motion_use) {
    const auto make = [&](NSString* label, MTLPixelFormat pixels, NSUInteger w, NSUInteger h, MTLTextureUsage use) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:pixels width:w height:h mipmapped:NO];
        d.usage = use;
        d.storageMode = MTLStorageModePrivate;
        id<MTLTexture> t = [device_ newTextureWithDescriptor:d];
        t.label = label;
        return t;
    };
    const MTLTextureUsage both = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
    drop();
    depth_ = make(@"Depth", kSceneDepthFormat, width, height, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead | depth_use);
    motion_ = make(@"Motion", kMotionFormat, width, height, MTLTextureUsageRenderTarget | both | motion_use);
    if (!blurs) return;
    const NSUInteger side = NSUInteger(longest_streak());
    blurred_ = make(@"Motion blur", format, width, height, both);
    longest_ = make(@"Longest streaks", kMotionFormat, (width + side - 1) / side, (height + side - 1) / side, both);
    longest_around_ = make(@"Longest streaks around", kMotionFormat, longest_.width, longest_.height, both);
}

void MotionRenderer::drop() { depth_ = motion_ = blurred_ = longest_ = longest_around_ = nil; }

float MotionRenderer::longest_streak() const { return float(std::max<NSUInteger>(8, depth_.height / 40)); }

void MotionRenderer::find_still(id<MTLCommandBuffer> commands, const GpuMotion& m) {
    id<MTLComputeCommandEncoder> pass = [commands computeCommandEncoder];
    pass.label = @"Motion of the camera";
    [pass setBytes:&m length:sizeof m atIndex:0];
    [pass setTexture:depth_ atIndex:0];
    [pass setTexture:motion_ atIndex:1];
    run(pass, still_, motion_);
    [pass endEncoding];
}

id<MTLRenderCommandEncoder> MotionRenderer::begin_moving(id<MTLCommandBuffer> commands, const GpuMotion& m) {
    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    d.colorAttachments[0].texture = motion_;
    d.colorAttachments[0].loadAction = MTLLoadActionLoad;
    d.colorAttachments[0].storeAction = MTLStoreActionStore;
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Motion of moving things";
    [pass setRenderPipelineState:moving_];
    [pass setVertexBytes:&m length:sizeof m atIndex:6];
    [pass setFragmentTexture:depth_ atIndex:0];
    return pass;
}

id<MTLTexture> MotionRenderer::blur(id<MTLCommandBuffer> commands, id<MTLTexture> picture, id<MTLBuffer> frame, const GpuMotion& m) {
    id<MTLComputeCommandEncoder> pass = [commands computeCommandEncoder];
    pass.label = @"Motion blur";
    [pass setBytes:&m length:sizeof m atIndex:0];
    [pass setBuffer:frame offset:0 atIndex:1];
    [pass setTexture:motion_ atIndex:0];
    [pass setTexture:longest_ atIndex:1];
    run(pass, squares_, longest_);
    [pass setTexture:longest_ atIndex:0];
    [pass setTexture:longest_around_ atIndex:1];
    run(pass, around_, longest_around_);
    [pass setTexture:picture atIndex:0];
    [pass setTexture:motion_ atIndex:1];
    [pass setTexture:depth_ atIndex:2];
    [pass setTexture:longest_around_ atIndex:3];
    [pass setTexture:blurred_ atIndex:4];
    run(pass, blur_, blurred_);
    [pass endEncoding];
    return blurred_;
}

}  // namespace ph
