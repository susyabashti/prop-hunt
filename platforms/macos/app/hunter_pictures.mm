#import "app/hunter_pictures.h"

#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#import <Metal/Metal.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <cstdlib>

#import "app/interface_host.h"
#import "app/offscreen.h"
#import "metal/hunter_renderer.h"
#include "render/view.h"
#include "ui/catalogue.h"

namespace ph {
namespace {

id<MTLDevice> apple_gpu() {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    return [device supportsFamily:MTLGPUFamilyApple5] ? device : nil;
}

NSURL* shaders() { return [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"]; }

// One picture that is put together from many. Its colours already count their opacity.
class Sheet {
public:
    Sheet(id<MTLDevice> device, float2 cell, int cells) : w_(NSUInteger(cell.x)), h_(NSUInteger(cell.y)) {
        rows_ = NSUInteger((cells + kHuntersAcross - 1) / kHuntersAcross);
        pixels_ = [device newBufferWithLength:row() * h_ * rows_ options:MTLResourceStorageModeShared];
        memset(pixels_.contents, 0, pixels_.length);
    }
    void keep(id<MTLCommandBuffer> commands, id<MTLTexture> from, int cell) {
        const NSUInteger x = NSUInteger(cell % kHuntersAcross), y = NSUInteger(cell / kHuntersAcross);
        id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
        [blit copyFromTexture:from sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w_, h_, 1)
                     toBuffer:pixels_ destinationOffset:y * h_ * row() + x * w_ * 4 destinationBytesPerRow:row() destinationBytesPerImage:row() * h_];
        [blit endEncoding];
    }
    bool write(NSURL* file) const {
        CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGContextRef context = CGBitmapContextCreate(pixels_.contents, w_ * NSUInteger(kHuntersAcross), h_ * rows_, 8, row(), space, uint32_t(kCGImageAlphaPremultipliedLast));
        CGImageRef image = CGBitmapContextCreateImage(context);
        CGImageDestinationRef out = CGImageDestinationCreateWithURL((__bridge CFURLRef)file, (__bridge CFStringRef)UTTypePNG.identifier, 1, nullptr);
        bool good = false;
        if (out) {
            CGImageDestinationAddImage(out, image, nullptr);
            good = CGImageDestinationFinalize(out);
            CFRelease(out);
        }
        CGImageRelease(image);
        CGContextRelease(context);
        CGColorSpaceRelease(space);
        return good;
    }

private:
    NSUInteger row() const { return w_ * NSUInteger(kHuntersAcross) * 4; }
    NSUInteger w_, h_, rows_;
    id<MTLBuffer> pixels_;
};

// The screen without the world that the game draws behind it. This one covers it all anyway.
class Screenshot {
public:
    Screenshot(id<MTLDevice> device, NSUInteger w, NSUInteger h) : device_(device), queue_([device newCommandQueue]) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
        d.usage = MTLTextureUsageRenderTarget;
        d.storageMode = MTLStorageModePrivate;
        target_ = [device newTextureWithDescriptor:d];
        d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:1 height:1 mipmapped:NO];
        behind_ = [device newTextureWithDescriptor:d];
        const uint32_t black = 0xFF000000;
        [behind_ replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 withBytes:&black bytesPerRow:4];
        Scene nothing;
        const GpuFrame frame = make_frame(nothing, nothing.daylight.look(), {}, float(w), float(h), 0, 0, nullptr);
        frame_ = [device newBufferWithBytes:&frame length:sizeof frame options:MTLResourceStorageModeShared];
        pixels_ = [device newBufferWithLength:w * h * 4 options:MTLResourceStorageModeShared];
    }
    // The bytes are blue, green, red and one more.
    const uint8_t* take(Overlay& overlay) {
        const NSUInteger w = target_.width, h = target_.height;
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        overlay.prepare(commands, 0);
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = target_;
        d.colorAttachments[0].loadAction = MTLLoadActionClear;
        d.colorAttachments[0].storeAction = MTLStoreActionStore;
        id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
        overlay.draw(pass, behind_, frame_, 0, target_.pixelFormat);
        [pass endEncoding];
        id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
        [blit copyFromTexture:target_ sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1)
                     toBuffer:pixels_ destinationOffset:0 destinationBytesPerRow:w * 4 destinationBytesPerImage:w * h * 4];
        [blit endEncoding];
        [commands commit];
        [commands waitUntilCompleted];
        if (commands.error) fprintf(stderr, "%s\n", commands.error.localizedDescription.UTF8String);
        return static_cast<const uint8_t*>(pixels_.contents);
    }
    bool save(NSString* path) const { return save_png(device_, target_, path); }

private:
    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    id<MTLTexture> target_, behind_;
    id<MTLBuffer> frame_, pixels_;
};

}  // namespace

bool make_hunter_pictures(const std::string& content, NSURL* folder) {
    id<MTLDevice> device = apple_gpu();
    if (!device) {
        printf("No pictures of the Hunters were made, because this machine has no Apple GPU.\n");
        return true;
    }
    std::string error;
    const std::vector<HunterKind> kinds = load_hunter_kinds(content, error);
    HunterRenderer renderer;
    if (kinds.empty() || !renderer.start(device, shaders(), [NSBundle.mainBundle.resourceURL URLByAppendingPathComponent:@"packed-pictures"], error)) {
        fprintf(stderr, "%s\n", error.c_str());
        return false;
    }
    id<MTLCommandQueue> queue = [device newCommandQueue];
    Sheet faces(device, kHunterFaceSize, int(kinds.size())), gloves(device, kHunterGloveSize, int(kinds.size()));
    for (int i = 0; i < int(kinds.size()); ++i) {
        @autoreleasepool {
            const std::unique_ptr<HunterStage> stage = HunterStage::load(content, kinds[size_t(i)], 0, {}, error);
            const std::shared_ptr<void> prepared = stage ? renderer.prepare(*stage, false, error) : nullptr;
            if (!prepared) {
                fprintf(stderr, "%s: %s\n", kinds[size_t(i)].id.c_str(), error.c_str());
                return false;
            }
            const auto picture = [&](Sheet& sheet, float2 size, const GpuStage& light) {
                id<MTLCommandBuffer> commands = [queue commandBuffer];
                sheet.keep(commands, renderer.draw(commands, *stage, prepared.get(), light, NSUInteger(size.x), NSUInteger(size.y), 0), i);
                [commands commit];
                [commands waitUntilCompleted];
                if (commands.error) error = commands.error.localizedDescription.UTF8String;
                return !commands.error;
            };
            GpuStage light = stage->show(portrait_view(stage->head()));
            bool good = picture(faces, kHunterFaceSize, light);
            if (stage->show_gloves(kHunterGloveSize.x / kHunterGloveSize.y, light)) good = picture(gloves, kHunterGloveSize, light) && good;
            if (!good) {
                fprintf(stderr, "%s: %s\n", kinds[size_t(i)].id.c_str(), error.c_str());
                return false;
            }
        }
    }
    [NSFileManager.defaultManager createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:nil error:nil];
    if (!faces.write([folder URLByAppendingPathComponent:@"faces.png"]) || !gloves.write([folder URLByAppendingPathComponent:@"gloves.png"])) {
        fprintf(stderr, "Could not write to %s\n", folder.path.UTF8String);
        return false;
    }
    printf("Drew %zu Hunters.\n", kinds.size());
    return true;
}

int check_hunters(const std::vector<std::string>& args) {
    unsigned w = 0, h = 0;
    if (sscanf(option(args, "--size", "1440x900").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) return fprintf(stderr, "--size must look like 1440x900\n"), 1;
    id<MTLDevice> device = apple_gpu();
    if (!device) {
        printf("The Hunters were not drawn, because this machine has no Apple GPU.\n");
        return 77;  // ctest calls this skipped.
    }
    std::string error;
    const std::unique_ptr<InterfaceHost> host = InterfaceHost::create(device, MTLPixelFormatBGRA8Unorm, content_folder(args), error);
    if (!host) return fprintf(stderr, "%s\n", error.c_str()), 1;
    Screenshot shot(device, w, h);
    const float2 pixels{float(w), float(h)};
    const size_t count = size_t(w) * h;
    bool all = !host->interface().hunter_kinds.empty();
    for (const HunterKind& kind : host->interface().hunter_kinds) {
        @autoreleasepool {
            // The screen shows the player's Hunter each time that it opens, and that one just stands there: only a Hunter
            // who is picked from the list greets the player.
            host->show_sample("main", true);
            host->update(1 / 60.f, pixels);
            host->interface().profile.hunter = kind.id;
            host->show_sample("hunters", true);
            host->update(1 / 60.f, pixels);
            host->interface().hunter_shown = 0;  // Still loading, at this point.
            for (int i = 0; i < 40; ++i) host->interface().update(1 / 60.f, pixels, host->menu(), host->hud());
            const uint8_t* bytes = shot.take(*host->overlay());
            const std::vector<uint8_t> without(bytes, bytes + count * 4);
            host->finish_loading();
            host->update(1 / 60.f, pixels);
            bytes = shot.take(*host->overlay());
            size_t there = 0;
            uint64_t bright = 0;
            for (size_t i = 0; i < count; ++i) {
                int apart = 0;
                for (size_t c = 0; c < 3; ++c) apart = std::max(apart, std::abs(bytes[i * 4 + c] - without[i * 4 + c]));
                if (apart > 12) ++there, bright += uint64_t(bytes[i * 4] + bytes[i * 4 + 1] * 6 + bytes[i * 4 + 2] * 3) / 10;
            }
            const double share = double(there) * 100 / double(count), light = there ? double(bright) / double(there) : 0;
            const bool good = share > 4 && share < 40 && light > 25 && light < 200;
            printf("%-6s %-14s fills %4.1f%% of the screen, brightness %3.0f\n", good ? "ok" : "FAILED", kind.id.c_str(), share, light);
            all = all && good;
            const std::string folder = option(args, "--screenshots", "");
            if (!folder.empty() && !shot.save(@((folder + "/" + kind.id + ".png").c_str()))) return fprintf(stderr, "Could not write to %s\n", folder.c_str()), 1;
        }
    }
    return all ? 0 : 1;
}

}  // namespace ph
