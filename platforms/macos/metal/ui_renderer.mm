#import "metal/ui_renderer.h"

#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>

#include <mutex>

namespace ph {
namespace {

class MetalUiRenderer final : public UiRenderer {
public:
    ~MetalUiRenderer() override {
        for (size_t slot = 0; slot < PH_UI_PICTURE_SLOTS; ++slot) finish_loading(PictureId(slot));
        dispatch_group_wait(atlas_loading_, DISPATCH_TIME_FOREVER);
    }

    bool start(id<MTLDevice> device, NSURL* shaders, const Atlas& atlas, MTLPixelFormat output, std::string& error) {
        device_ = device;
        queue_ = [device newCommandQueue];
        NSError* e = nil;
        id<MTLLibrary> library = [device newLibraryWithURL:shaders error:&e];
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = @"Interface";
        d.vertexFunction = [library newFunctionWithName:@"ui_vertex"];
        d.fragmentFunction = [library newFunctionWithName:@"ui_fragment"];
        MTLRenderPipelineColorAttachmentDescriptor* c = d.colorAttachments[0];
        c.blendingEnabled = YES;
        c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
        c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
        output_ = output;
        for (int bright = 0; bright < 2; ++bright) {
            c.pixelFormat = bright ? kBrightFormat : output;
            pipeline_[bright] = library ? [device newRenderPipelineStateWithDescriptor:d error:&e] : nil;
        }
        if (!pipeline_[0] || !pipeline_[1]) return error = std::string("Could not prepare the interface: ") + (e ? e.localizedDescription.UTF8String : "no shaders"), false;

        MTLTextureDescriptor* t = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatR16Unorm width:atlas.width() height:atlas.height() mipmapped:YES];
        t.usage = MTLTextureUsageShaderRead;
        t.mipmapLevelCount = 4;  // Smaller copies would mix neighbouring letters.
        atlas_ = [device newTextureWithDescriptor:t];
        [atlas_ replaceRegion:MTLRegionMake2D(0, 0, atlas.width(), atlas.height()) mipmapLevel:0 withBytes:atlas.pixels() bytesPerRow:atlas.width() * 2];
        make_smaller_copies(atlas_, atlas_loading_);

        t = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:1 height:1 mipmapped:NO];
        empty_ = [device newTextureWithDescriptor:t];
        const uint32_t clear = 0;
        [empty_ replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 withBytes:&clear bytesPerRow:4];
        for (auto& p : pictures_) p = empty_;
        return true;
    }

    bool load_picture(PictureId slot, NSURL* file) override {
        CGImageSourceRef source = CGImageSourceCreateWithURL((__bridge CFURLRef)file, nullptr);
        if (!source) return false;
        if (CGImageSourceGetStatus(source) != kCGImageStatusComplete) return CFRelease(source), false;
        // Unpacking is the slow part. Every core helps with it, and the first frame that needs a picture waits.
        dispatch_group_t before = loading_[slot], loading = loading_[slot] = dispatch_group_create();
        dispatch_group_async(loading, dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
            if (before) dispatch_group_wait(before, DISPATCH_TIME_FOREVER);  // Or an older picture could take the newer one's place.
            unpack(slot, source, loading);
        });
        return true;
    }
    void set_picture(PictureId slot, id<MTLTexture> texture) override {
        finish_loading(slot);
        keep(slot, texture);
    }

    id<MTLTexture> picture(PictureId slot) override {
        finish_loading(slot);
        const std::lock_guard hold(lock_);
        return pictures_[slot];
    }

    void set_shapes(const Painter& painter) override {
        shapes_ = painter.shapes();
        least_blur_ = painter.least_blur();
        const float2 p = painter.pixels();
        frame_.screen = {p.x, p.y, 1 / p.x, 1 / p.y};
    }

    int least_blur() const override { return least_blur_; }
    void draw(id<MTLRenderCommandEncoder> enc, id<MTLTexture> blurred, id<MTLBuffer> frame, uint32_t slot, MTLPixelFormat target) override {
        if (shapes_.empty()) return;
        dispatch_group_wait(atlas_loading_, DISPATCH_TIME_FOREVER);
        for (const UiShape& s : shapes_)  // The rest may take their time.
            if (s.kind == PH_UI_PICTURE) finish_loading(PictureId(s.picture & 0xFF));
        const size_t size = shapes_.size() * sizeof(UiShape);
        id<MTLBuffer> __strong& buffer = buffers_[slot % 3];
        if (!buffer || buffer.length < size) buffer = [device_ newBufferWithLength:std::max<size_t>(size * 3 / 2, 256 * sizeof(UiShape)) options:MTLResourceStorageModeShared];
        memcpy(buffer.contents, shapes_.data(), size);
        [enc pushDebugGroup:@"Interface"];
        [enc setRenderPipelineState:pipeline_[target != output_]];
        [enc setVertexBuffer:buffer offset:0 atIndex:0];
        [enc setVertexBytes:&frame_ length:sizeof frame_ atIndex:1];
        [enc setFragmentBuffer:buffer offset:0 atIndex:0];
        [enc setFragmentBytes:&frame_ length:sizeof frame_ atIndex:1];
        [enc setFragmentBuffer:frame offset:0 atIndex:2];
        [enc setFragmentTexture:atlas_ atIndex:0];
        [enc setFragmentTexture:blurred atIndex:1];
        {
            const std::lock_guard hold(lock_);
            [enc setFragmentTextures:pictures_ withRange:NSMakeRange(2, PH_UI_PICTURE_SLOTS)];
        }
        [enc drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:shapes_.size()];
        [enc popDebugGroup];
    }

private:
    void finish_loading(PictureId slot) {
        if (loading_[slot]) dispatch_group_wait(loading_[slot], DISPATCH_TIME_FOREVER);
    }
    void keep(PictureId slot, id<MTLTexture> texture) {
        const std::lock_guard hold(lock_);
        pictures_[slot] = texture ?: empty_;
    }

    void unpack(PictureId slot, CGImageSourceRef source, dispatch_group_t loading) {
        CGImageRef image = CGImageSourceCreateImageAtIndex(source, 0, nullptr);
        CFRelease(source);
        if (!image) return;
        const size_t w = CGImageGetWidth(image), h = CGImageGetHeight(image);
        std::vector<uint8_t> pixels(w * h * 4);
        CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGContextRef context = CGBitmapContextCreate(pixels.data(), w, h, 8, w * 4, space, uint32_t(kCGImageAlphaPremultipliedLast));
        CGContextDrawImage(context, CGRectMake(0, 0, double(w), double(h)), image);
        CGContextRelease(context);
        CGColorSpaceRelease(space);
        CGImageRelease(image);
        MTLTextureDescriptor* t = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:YES];
        t.usage = MTLTextureUsageShaderRead;
        id<MTLTexture> texture = [device_ newTextureWithDescriptor:t];
        [texture replaceRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:0 withBytes:pixels.data() bytesPerRow:w * 4];
        make_smaller_copies(texture, loading);
        keep(slot, texture);
    }

    void make_smaller_copies(id<MTLTexture> texture, dispatch_group_t loading) {
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
        [blit generateMipmapsForTexture:texture];
        [blit endEncoding];
        // The frame is drawn from another queue, which would not wait for this one.
        dispatch_group_enter(loading);
        [commands addCompletedHandler:^(id<MTLCommandBuffer>) { dispatch_group_leave(loading); }];
        [commands commit];
    }

    dispatch_group_t atlas_loading_ = dispatch_group_create(), loading_[PH_UI_PICTURE_SLOTS] = {};
    std::mutex lock_;  // For pictures_, which are put in place in the background.
    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    MTLPixelFormat output_ = MTLPixelFormatInvalid;
    id<MTLRenderPipelineState> pipeline_[2];  // For that format, and for kBrightFormat. Its colours look the same on both.
    id<MTLTexture> atlas_, empty_, pictures_[PH_UI_PICTURE_SLOTS];
    id<MTLBuffer> buffers_[3];
    std::vector<UiShape> shapes_;
    int least_blur_ = 0;
    UiFrame frame_;
};

}  // namespace

std::unique_ptr<UiRenderer> UiRenderer::create(id<MTLDevice> device, NSURL* shaders, const Atlas& atlas, MTLPixelFormat output, std::string& error) {
    auto r = std::make_unique<MetalUiRenderer>();
    if (!r->start(device, shaders, atlas, output, error)) return nullptr;
    return r;
}

}  // namespace ph
