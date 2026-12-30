#import "app/hunter_pictures.h"

#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#import <Metal/Metal.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <cstdlib>
#include <functional>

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
                sheet.keep(commands, renderer.draw(commands, *stage, prepared.get(), light, NSUInteger(size.x), NSUInteger(size.y), {0, 0, NSUInteger(size.x), NSUInteger(size.y)}, 0), i);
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

namespace {

// Opens a screen, takes its picture before and after what it draws live is there, and compares the two.
class LiveCheck {
public:
    // False when nothing can be checked, and `code` says how the app should exit.
    bool start(const std::vector<std::string>& args, int& code) {
        unsigned w = 0, h = 0;
        code = 1;
        if (sscanf(option(args, "--size", "1440x900").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) return fprintf(stderr, "--size must look like 1440x900\n"), false;
        id<MTLDevice> device = apple_gpu();
        if (!device) {
            printf("Nothing was drawn, because this machine has no Apple GPU.\n");
            code = 77;  // ctest calls this skipped.
            return false;
        }
        std::string error;
        host_ = InterfaceHost::create(device, MTLPixelFormatBGRA8Unorm, content_folder(args), error);
        if (!host_) return fprintf(stderr, "%s\n", error.c_str()), false;
        host_->interface().progress.everything = true;
        shot_ = std::make_unique<Screenshot>(device, w, h);
        pixels_ = {float(w), float(h)};
        folder_ = option(args, "--screenshots", "");
        return true;
    }
    Interface& interface() { return host_->interface(); }

    // `choose` sets what the player has on. The screen looks at that each time that it opens. `least` and `most` are
    // the share of the screen that has to change, in percent.
    bool look(const std::string& name, const char* screen, const std::function<void(Interface&)>& choose, double least, double most) {
        @autoreleasepool {
            const size_t count = size_t(pixels_.x) * size_t(pixels_.y);
            host_->show_sample("main", true);
            host_->update(1 / 60.f, pixels_);
            choose(host_->interface());
            host_->show_sample(screen, true);
            host_->update(1 / 60.f, pixels_);
            host_->interface().hunter_shown = 0;  // Still loading, at this point.
            for (int i = 0; i < 40; ++i) host_->interface().update(1 / 60.f, pixels_, host_->menu(), host_->hud());
            const uint8_t* bytes = shot_->take(*host_->overlay());
            const std::vector<uint8_t> without(bytes, bytes + count * 4);
            host_->finish_loading();
            host_->update(1 / 60.f, pixels_);
            bytes = shot_->take(*host_->overlay());
            size_t there = 0;
            uint64_t bright = 0;
            for (size_t i = 0; i < count; ++i) {
                int apart = 0;
                for (size_t c = 0; c < 3; ++c) apart = std::max(apart, std::abs(bytes[i * 4 + c] - without[i * 4 + c]));
                if (apart > 12) ++there, bright += uint64_t(bytes[i * 4] + bytes[i * 4 + 1] * 6 + bytes[i * 4 + 2] * 3) / 10;
            }
            const double share = double(there) * 100 / double(count), light = there ? double(bright) / double(there) : 0;
            const bool good = share > least && share < most && light > 25 && light < 200;
            printf("%-6s %-28s changes %4.1f%% of the screen, brightness %3.0f\n", good ? "ok" : "FAILED", name.c_str(), share, light);
            return keep(name) && good;
        }
    }
    // The same after the player did something, only for looking at.
    bool look_again(const std::string& name, const std::vector<InputEvent>& input, int frames) {
        if (folder_.empty()) return true;
        @autoreleasepool {
            for (const InputEvent& e : input) host_->handle(e), host_->update(1 / 60.f, pixels_);
            for (int i = 0; i < frames; ++i) host_->update(1 / 60.f, pixels_);
            shot_->take(*host_->overlay());
            return keep(name);
        }
    }

private:
    bool keep(const std::string& name) {
        if (folder_.empty() || shot_->save(@((folder_ + "/" + name + ".png").c_str()))) return true;
        return fprintf(stderr, "Could not write to %s\n", folder_.c_str()), false;
    }

    std::unique_ptr<InterfaceHost> host_;
    std::unique_ptr<Screenshot> shot_;
    float2 pixels_;
    std::string folder_;
};

}  // namespace

int check_hunters(const std::vector<std::string>& args) {
    LiveCheck check;
    int code = 0;
    if (!check.start(args, code)) return code;
    const std::vector<HunterKind> kinds = check.interface().hunter_kinds;
    bool all = !kinds.empty();
    // The Hunter who plays just stands there. Only one who is picked from the list greets the player.
    for (const HunterKind& kind : kinds) all = check.look(kind.id, "hunters", [&](Interface& ui) { ui.profile.hunter = kind.id; }, 4, 40) && all;
    return all ? 0 : 1;
}

int check_skins(const std::vector<std::string>& args) {
    LiveCheck check;
    int code = 0;
    if (!check.start(args, code)) return code;
    check.interface().still_pictures = false;
    const auto weapons = weapon_table();
    const auto finishes = finish_table();
    bool all = true;
    for (int w = 0; w < int(weapons.size()); ++w) {
        // Three that were not made with this weapon in mind.
        for (int i = 0, f = w; i < 3; f = (f + 1) % int(finishes.size())) {
            if (find_weapon(finishes[size_t(f)].weapon) == w) continue;
            const std::string name = std::string(weapons[size_t(w)].id) + "-" + finishes[size_t(f)].id;
            all = check.look(name, "loadout-close", [&](Interface& ui) { ui.profile.finish[w] = f, ui.profile.wear[w] = i == 2 ? 1.f : 0.f, ui.carry(w); }, 1, 40) && all;
            f += 6, ++i;
        }
        using What = InputEvent::What;
        const float2 from{500, 300};
        all = check.look_again(std::string(weapons[size_t(w)].id) + "-turned", {{.what = What::kPointer, .at = from}, {.what = What::kPress, .key = Key::kMouseLeft}, {.what = What::kPointer, .at = from + float2(-90, 50)},
                                                                        {.what = What::kRelease, .key = Key::kMouseLeft}, {.what = What::kPress, .key = Key::kL}}, 40) && all;
        check.look_again(std::string(weapons[size_t(w)].id) + "-lit", {{.what = What::kRelease, .key = Key::kL}}, 60);
        // And in the hands, where every other weapon is held by someone else in other gloves.
        all = check.look(std::string(weapons[size_t(w)].id) + "-in-hand", "loadout-in-hand", [&](Interface& ui) {
            ui.profile.hunter = ui.hunter_kinds.empty() ? "" : ui.hunter_kinds[size_t(w) % ui.hunter_kinds.size()].id;
            ui.profile.gloves = w % 2 ? w % int(glove_table().size()) : -1;
            ui.carry(w);
        }, 1, 40) && all;
        const InputEvent press{.what = What::kPress, .key = Key::kF}, release{.what = What::kRelease, .key = Key::kF};
        check.look_again(std::string(weapons[size_t(w)].id) + "-inspected", {press, release}, 70);
    }
    return all ? 0 : 1;
}

}  // namespace ph
