#import "metal/upscaling.h"

#import <MetalFX/MetalFX.h>

namespace ph {
namespace {

id<MTLFXSpatialScaler> scaler(id it) { return it; }
id<MTLFXFrameInterpolator> interpolator(id it) { return it; }

// Beyond this the numbers would only lose precision. Nothing in a map is farther away.
constexpr float kFarthest = 1000;

}  // namespace

// --- Larger ---

bool Upscaler::works_on(id<MTLDevice> device) { return [MTLFXSpatialScalerDescriptor supportsDevice:device]; }

bool Upscaler::fit(id<MTLDevice> device, NSUInteger from_width, NSUInteger from_height, NSUInteger to_width, NSUInteger to_height) {
    now_ = nil;
    if (!works_on(device)) return false;
    NSString* const size = [NSString stringWithFormat:@"%lu %lu %lu %lu", from_width, from_height, to_width, to_height];
    if ((now_ = ready_[size])) return true;
    if (ready_.count >= 8) [ready_ removeAllObjects];  // From another size of the window.
    MTLFXSpatialScalerDescriptor* d = [MTLFXSpatialScalerDescriptor new];
    d.inputWidth = from_width;
    d.inputHeight = from_height;
    d.outputWidth = to_width;
    d.outputHeight = to_height;
    d.colorTextureFormat = d.outputTextureFormat = kPictureFormat;
    d.colorProcessingMode = MTLFXSpatialScalerColorProcessingModePerceptual;
    now_ = [d newSpatialScalerWithDevice:device];
    if (!now_) return false;
    ready_[size] = now_;
    return true;
}

MTLTextureUsage Upscaler::needs_from() const { return scaler(now_).colorTextureUsage; }
MTLTextureUsage Upscaler::needs_to() const { return scaler(now_).outputTextureUsage; }

void Upscaler::enlarge(id<MTLCommandBuffer> commands, id<MTLTexture> from, id<MTLTexture> to) {
    id<MTLFXSpatialScaler> s = scaler(now_);
    s.colorTexture = from;
    s.inputContentWidth = from.width;
    s.inputContentHeight = from.height;
    s.outputTexture = to;
    [s encodeToCommandBuffer:commands];
    s.colorTexture = s.outputTexture = nil;  // It would keep them in memory.
}

// --- In between ---

bool FrameMaker::works_on(id<MTLDevice> device) { return [MTLFXFrameInterpolatorDescriptor supportsDevice:device]; }

bool FrameMaker::fit(id<MTLDevice> device, NSUInteger motion_width, NSUInteger motion_height, NSUInteger width, NSUInteger height) {
    now_ = nil;
    if (!works_on(device)) return false;
    MTLFXFrameInterpolatorDescriptor* d = [MTLFXFrameInterpolatorDescriptor new];
    d.inputWidth = motion_width;
    d.inputHeight = motion_height;
    d.outputWidth = width;
    d.outputHeight = height;
    d.colorTextureFormat = d.outputTextureFormat = kPictureFormat;
    d.depthTextureFormat = kSceneDepthFormat;
    d.motionTextureFormat = kMotionFormat;
    now_ = [d newFrameInterpolatorWithDevice:device];
    return now_ != nil;
}

MTLTextureUsage FrameMaker::needs_picture() const { return interpolator(now_).colorTextureUsage; }
MTLTextureUsage FrameMaker::needs_depth() const { return interpolator(now_).depthTextureUsage; }
MTLTextureUsage FrameMaker::needs_motion() const { return interpolator(now_).motionTextureUsage; }
MTLTextureUsage FrameMaker::needs_result() const { return interpolator(now_).outputTextureUsage; }

void FrameMaker::make(id<MTLCommandBuffer> commands, const Between& of, id<MTLTexture> into) {
    id<MTLFXFrameInterpolator> m = interpolator(now_);
    m.prevColorTexture = of.before;
    m.colorTexture = of.after;
    m.depthTexture = of.depth;
    m.motionTexture = of.motion;
    m.uiTexture = nil;
    m.outputTexture = into;
    m.motionVectorScaleX = float(of.motion.width);  // Ours count in screens.
    m.motionVectorScaleY = float(of.motion.height);
    m.depthReversed = YES;
    m.deltaTime = of.seconds;
    m.nearPlane = of.near_plane;
    m.farPlane = kFarthest;
    m.fieldOfView = std::atan(1 / of.projection.c[1].y) * 360 / kPi;
    m.aspectRatio = of.projection.c[1].y / of.projection.c[0].x;
    m.jitterOffsetX = m.jitterOffsetY = 0;
    m.shouldResetHistory = of.fresh;
#ifdef __MAC_27_0  // Older versions of Xcode do not know these.
    if (@available(macOS 27.0, *)) {
        simd_float4x4 view, clip;
        for (int i = 0; i < 4; ++i) {
            const float4 &v = of.view.c[i], &p = of.projection.c[i];
            view.columns[i] = simd_make_float4(v.x, v.y, v.z, v.w);
            clip.columns[i] = simd_make_float4(p.x, p.y, p.z, p.w);
        }
        m.worldToViewMatrix = view;
        m.viewToClipMatrix = clip;
    }
#endif
    [m encodeToCommandBuffer:commands];
    m.prevColorTexture = m.colorTexture = m.depthTexture = m.motionTexture = m.outputTexture = nil;
}

}  // namespace ph
