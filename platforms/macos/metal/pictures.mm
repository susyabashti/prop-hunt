#include "metal/pictures.h"

#include <AppleTextureEncoder.h>
#include <CommonCrypto/CommonDigest.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "assets/model.h"

namespace ph {
namespace {

constexpr uint32_t kMark = 0x31504850;       // "PHP1". Change the digit when the way pictures are packed changes.
constexpr NSUInteger kBlock = 4;             // Pixels along each side of a compressed block.
constexpr NSUInteger kBlockBytes = 16;
constexpr uint32_t kSmall = 128;              // Pixels along the longer side of a small version, at most.
constexpr float kGoodEnough = 1.f / 16384;   // The squared error at which the encoder stops trying harder.

// The start of a packed picture. The blocks of each size follow, largest first.
struct Header {
    uint32_t mark, width, height, levels, colour;
};

NSUInteger blocks(NSUInteger pixels) { return (pixels + kBlock - 1) / kBlock; }
NSUInteger bytes_of(NSUInteger width, NSUInteger height) { return blocks(width) * blocks(height) * kBlockBytes; }

// Named after what is in the original, so a changed picture never finds an old copy.
NSURL* packed_file(NSURL* folder, const ImageFile& image) {
    CC_SHA256_CTX hash;
    CC_SHA256_Init(&hash);
    const uint32_t start[2] = {kMark, image.colour};
    CC_SHA256_Update(&hash, start, sizeof start);
    CC_SHA256_Update(&hash, image.file.data(), CC_LONG(image.file.size()));
    uint8_t digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256_Final(digest, &hash);
    NSMutableString* name = [NSMutableString string];
    for (int i = 0; i < 16; ++i) [name appendFormat:@"%02x", digest[i]];
    return [folder URLByAppendingPathComponent:[name stringByAppendingString:@".astc4x4"]];
}

id<MTLTexture> unpack_original(MTKTextureLoader* loader, const ImageFile& image, MTLStorageMode storage, NSError** error) {
    NSData* data = [NSData dataWithBytesNoCopy:const_cast<uint8_t*>(image.file.data()) length:image.file.size() freeWhenDone:NO];
    return [loader newTextureWithData:data
                              options:@{MTKTextureLoaderOptionSRGB : @(image.colour), MTKTextureLoaderOptionGenerateMipmaps : @YES,
                                        MTKTextureLoaderOptionTextureUsage : @(MTLTextureUsageShaderRead), MTKTextureLoaderOptionTextureStorageMode : @(storage)}
                                error:error];
}

}  // namespace

PictureLoader::PictureLoader(id<MTLDevice> device, NSURL* packed) : device_(device), packed_(packed), originals_([[MTKTextureLoader alloc] initWithDevice:device]) {}

id<MTLTexture> PictureLoader::load(const ImageFile& image, NSError** error, bool small) const {
    if (id<MTLTexture> t = load_packed(image, small)) return t;
    return unpack_original(originals_, image, MTLStorageModePrivate, error);
}

id<MTLTexture> PictureLoader::load_packed(const ImageFile& image, bool small) const {
    NSData* file = [NSData dataWithContentsOfURL:packed_file(packed_, image) options:NSDataReadingMappedIfSafe error:nil];
    Header h = {};
    if (file.length < sizeof h) return nil;
    memcpy(&h, file.bytes, sizeof h);
    if (h.mark != kMark || h.width - 1 >= 16384 || h.height - 1 >= 16384 || h.levels - 1 >= 15 || !(std::max(h.width, h.height) >> (h.levels - 1))) return nil;
    NSUInteger end = sizeof h;
    for (uint32_t l = 0; l < h.levels; ++l) end += bytes_of(std::max(1u, h.width >> l), std::max(1u, h.height >> l));
    if (file.length != end) return nil;

    uint32_t skipped = 0;
    while (small && skipped + 1 < h.levels && std::max(h.width, h.height) >> skipped > kSmall) ++skipped;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:h.colour ? MTLPixelFormatASTC_4x4_sRGB : MTLPixelFormatASTC_4x4_LDR width:std::max(1u, h.width >> skipped) height:std::max(1u, h.height >> skipped) mipmapped:NO];
    d.mipmapLevelCount = h.levels - skipped;
    d.usage = MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModeShared;  // The CPU and GPU share memory, so this needs no copy in between.
    id<MTLTexture> texture = [device_ newTextureWithDescriptor:d];
    const uint8_t* from = static_cast<const uint8_t*>(file.bytes) + sizeof h;
    for (uint32_t l = 0; l < h.levels; ++l) {
        const NSUInteger w = std::max(1u, h.width >> l), tall = std::max(1u, h.height >> l);
        if (l >= skipped) [texture replaceRegion:MTLRegionMake2D(0, 0, w, tall) mipmapLevel:l - skipped withBytes:from bytesPerRow:blocks(w) * kBlockBytes];
        from += bytes_of(w, tall);
    }
    return texture;
}

// Returns false after saying what went wrong. `worst` gets the largest squared error of any picture.
static bool pack(MTKTextureLoader* loader, const ImageFile& image, NSURL* file, float& worst) {
    NSError* e = nil;
    id<MTLTexture> t = unpack_original(loader, image, MTLStorageModeShared, &e);
    if (!t) {
        fprintf(stderr, "Could not read the picture %s: %s\n", image.name.c_str(), e.localizedDescription.UTF8String);
        return false;
    }
    const MTLPixelFormat f = t.pixelFormat;
    const bool blue_first = f == MTLPixelFormatBGRA8Unorm || f == MTLPixelFormatBGRA8Unorm_sRGB;
    if (!blue_first && f != MTLPixelFormatRGBA8Unorm && f != MTLPixelFormatRGBA8Unorm_sRGB) return true;  // Rare. The game reads the original.

    std::vector<uint8_t> pixels(t.width * t.height * 4);
    [t getBytes:pixels.data() bytesPerRow:t.width * 4 fromRegion:MTLRegionMake2D(0, 0, t.width, t.height) mipmapLevel:0];
    bool see_through = false;
    for (size_t i = 3; i < pixels.size() && !see_through; i += 4) see_through = pixels[i] != 255;
    const at_alpha_t alpha = see_through ? at_alpha_not_premultiplied : at_alpha_opaque;
    at_encoder_t encoder = at_encoder_create(blue_first ? at_texel_format_bgra8_unorm : at_texel_format_rgba8_unorm, alpha, at_block_format_astc_4x4_ldr, alpha, nullptr);
    if (!encoder) return fprintf(stderr, "This Mac cannot compress pictures\n"), false;

    const Header header = {kMark, uint32_t(t.width), uint32_t(t.height), uint32_t(t.mipmapLevelCount), image.colour};
    NSMutableData* out = [NSMutableData dataWithBytes:&header length:sizeof header];
    for (NSUInteger l = 0; l < t.mipmapLevelCount; ++l) {
        const NSUInteger w = std::max<NSUInteger>(1, t.width >> l), h = std::max<NSUInteger>(1, t.height >> l);
        [t getBytes:pixels.data() bytesPerRow:w * 4 fromRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:l];
        NSMutableData* level = [NSMutableData dataWithLength:bytes_of(w, h)];
        const at_texel_region_t from = {pixels.data(), {uint32_t(w), uint32_t(h), 1}, w * 4, w * h * 4};
        const at_block_buffer_t to = {level.mutableBytes, blocks(w) * kBlockBytes, level.length};
        const float off = at_encoder_compress_texels(encoder, &from, &to, kGoodEnough, image.colour ? at_flags_default : at_flags_weight_channels_equally);
        if (off < 0) return fprintf(stderr, "Could not compress the picture %s (%g)\n", image.name.c_str(), off), false;
        if (l == 0) worst = std::max(worst, off);
        [out appendData:level];
    }
    if ([out writeToURL:file options:NSDataWritingAtomic error:&e]) return true;
    fprintf(stderr, "Could not write %s: %s\n", file.path.UTF8String, e.localizedDescription.UTF8String);
    return false;
}

bool pack_pictures(NSURL* content, NSURL* packed) {
    NSFileManager* files = NSFileManager.defaultManager;
    NSError* e = nil;
    if (![files createDirectoryAtURL:packed withIntermediateDirectories:YES attributes:nil error:&e]) return fprintf(stderr, "%s\n", e.localizedDescription.UTF8String), false;
    MTKTextureLoader* loader = [[MTKTextureLoader alloc] initWithDevice:MTLCreateSystemDefaultDevice()];
    int fresh = 0, known = 0;
    float worst = 0;
    for (NSURL* url in [files enumeratorAtURL:content.URLByResolvingSymlinksInPath includingPropertiesForKeys:nil options:0 errorHandler:nil]) {
        if (![url.pathExtension isEqualToString:@"glb"]) continue;
        @autoreleasepool {
            NSData* data = [NSData dataWithContentsOfURL:url];
            Model model;
            std::string error;
            if (!load_glb({static_cast<const uint8_t*>(data.bytes), data.length}, model, error)) return fprintf(stderr, "%s: %s\n", url.path.UTF8String, error.c_str()), false;
            for (const ImageFile& image : model.images) {
                NSURL* file = packed_file(packed, image);
                if ([files fileExistsAtPath:file.path]) {
                    ++known;
                    continue;
                }
                if (!pack(loader, image, file, worst)) return false;
                ++fresh;
            }
        }
    }
    printf("Compressed %d pictures", fresh);
    if (fresh) printf(", the worst with a signal of %.1f dB", -10 * std::log10(std::max(worst, 1e-9f)));
    printf(". %d were done before.\n", known);
    return true;
}

}  // namespace ph
