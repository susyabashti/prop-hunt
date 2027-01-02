#include "metal/pictures.h"

#include <AppleTextureEncoder.h>
#include <CommonCrypto/CommonDigest.h>
#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#include <compression.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <mutex>

#include "assets/model.h"
#include "core/pages.h"

namespace ph {
namespace {

constexpr uint32_t kMark = 0x31504850;       // "PHP1". Change the digit when the way pictures are packed changes.
constexpr NSUInteger kBlock = 4;             // Pixels along each side of a compressed block.
constexpr NSUInteger kBlockBytes = 16;
constexpr uint32_t kSmall = 128;              // Pixels along the longer side of a small version, at most.
constexpr float kGoodEnough = 1.f / 16384;   // The squared error at which the encoder stops trying harder.
constexpr float kInterfaceGoodEnough = 1.f / 131072;  // Nothing covers the interface's pictures, and nobody sees them from an angle.
constexpr uint32_t kForInterface = 2;        // In place of `colour` in a header.
constexpr size_t kNotWorthIt = 640;          // Pixels. Smaller pictures of the interface are full of detail and take little memory as they are.

// The start of a packed picture. `levels` numbers follow, the bytes that each size takes in the file, and then the blocks
// of each size, largest first. LZFSE has made them smaller, and loses nothing. A size that it could not make smaller is
// there as it is.
struct Header {
    uint32_t mark, width, height, levels, colour;
};
constexpr uint32_t kSqueezed = 0x32504850;   // "PHP2". Change the digit when the layout of the file changes, but not the blocks.
constexpr uint32_t kMostLevels = 15;

NSUInteger blocks(NSUInteger pixels) { return (pixels + kBlock - 1) / kBlock; }
NSUInteger bytes_of(NSUInteger width, NSUInteger height) { return blocks(width) * blocks(height) * kBlockBytes; }

NSURL* named(NSURL* folder, const uint8_t (&digest)[16]) {
    NSMutableString* name = [NSMutableString string];
    for (uint8_t d : digest) [name appendFormat:@"%02x", d];
    return [folder URLByAppendingPathComponent:[name stringByAppendingString:@".astc4x4.lzfse"]];
}

// Named after what is in the original, so a changed picture never finds an old copy. tools/players_copy.py does the same.
NSURL* packed_name(NSURL* folder, uint32_t colour, const void* data, size_t size) {
    CC_SHA256_CTX hash;
    CC_SHA256_Init(&hash);
    const uint32_t start[2] = {kMark, colour};
    CC_SHA256_Update(&hash, start, sizeof start);
    CC_SHA256_Update(&hash, data, CC_LONG(size));
    uint8_t digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256_Final(digest, &hash);
    uint8_t start_of_it[16];
    memcpy(start_of_it, digest, sizeof start_of_it);
    return named(folder, start_of_it);
}
NSURL* packed_file(NSURL* folder, const ImageFile& image) {
    PictureStandIn s;
    return read_stand_in(image.file, s) ? named(folder, s.names[image.colour]) : packed_name(folder, image.colour, image.file.data(), image.file.size());
}

bool sensible(const Header& h, uint32_t mark) {
    return h.mark == mark && h.width - 1 < 16384 && h.height - 1 < 16384 && h.levels - 1 < kMostLevels && std::max(h.width, h.height) >> (h.levels - 1);
}
NSUInteger bytes_of_level(const Header& h, uint32_t level) { return bytes_of(std::max(1u, h.width >> level), std::max(1u, h.height >> level)); }

// Null if there is no such file, or it isn't whole.
id<MTLTexture> read_packed(id<MTLDevice> device, NSURL* packed, bool small) {
    NSData* file = [NSData dataWithContentsOfURL:packed options:NSDataReadingMappedIfSafe error:nil];
    Header h = {};
    if (file.length < sizeof h) return nil;
    memcpy(&h, file.bytes, sizeof h);
    if (!sensible(h, kSqueezed)) return nil;
    uint32_t sizes[kMostLevels];
    NSUInteger at = sizeof h + h.levels * sizeof(uint32_t), end = at;
    if (file.length < at) return nil;
    memcpy(sizes, static_cast<const uint8_t*>(file.bytes) + sizeof h, h.levels * sizeof(uint32_t));
    for (uint32_t l = 0; l < h.levels; ++l) {
        if (sizes[l] > bytes_of_level(h, l)) return nil;
        end += sizes[l];
    }
    if (file.length != end) return nil;

    uint32_t skipped = 0;
    while (small && skipped + 1 < h.levels && std::max(h.width, h.height) >> skipped > kSmall) ++skipped;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:h.colour == 1 ? MTLPixelFormatASTC_4x4_sRGB : MTLPixelFormatASTC_4x4_LDR width:std::max(1u, h.width >> skipped) height:std::max(1u, h.height >> skipped) mipmapped:NO];
    d.mipmapLevelCount = h.levels - skipped;
    d.usage = MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModeShared;  // The CPU and GPU share memory, so this needs no copy in between.
    id<MTLTexture> texture = [device newTextureWithDescriptor:d];
    // For the largest one, and then for each smaller one. From malloc, room for many pictures at once would stay with the game: 50 MB.
    LongList<uint8_t> room(bytes_of_level(h, skipped));
    for (uint32_t l = 0; l < h.levels; ++l) {
        const NSUInteger w = std::max(1u, h.width >> l), tall = std::max(1u, h.height >> l), size = bytes_of(w, tall);
        const uint8_t* blocks_of_level = static_cast<const uint8_t*>(file.bytes) + at;
        at += sizes[l];
        if (l < skipped) continue;
        if (sizes[l] < size) {
            if (compression_decode_buffer(room.data(), size, blocks_of_level, sizes[l], nullptr, COMPRESSION_LZFSE) != size) return nil;
            blocks_of_level = room.data();
        }
        [texture replaceRegion:MTLRegionMake2D(0, 0, w, tall) mipmapLevel:l - skipped withBytes:blocks_of_level bytesPerRow:blocks(w) * kBlockBytes];
    }
    return texture;
}

// `blocks` has every size, largest first. Returns false after saying what went wrong.
bool write_packed(Header h, const uint8_t* blocks, NSURL* file) {
    h.mark = kSqueezed;
    uint32_t sizes[kMostLevels] = {};
    NSMutableData* squeezed = [NSMutableData data];
    for (uint32_t l = 0; l < h.levels; ++l) {
        const NSUInteger size = bytes_of_level(h, l);
        NSMutableData* level = [NSMutableData dataWithLength:size];
        const size_t made = compression_encode_buffer(static_cast<uint8_t*>(level.mutableBytes), size, blocks, size, nullptr, COMPRESSION_LZFSE);
        const bool smaller = made > 0 && made < size;  // 0 when it did not fit.
        sizes[l] = uint32_t(smaller ? made : size);
        [squeezed appendBytes:smaller ? level.bytes : blocks length:sizes[l]];
        blocks += size;
    }
    NSMutableData* out = [NSMutableData dataWithBytes:&h length:sizeof h];
    [out appendBytes:sizes length:h.levels * sizeof(uint32_t)];
    [out appendData:squeezed];
    NSError* e = nil;
    if ([out writeToURL:file options:NSDataWritingAtomic error:&e]) return true;
    fprintf(stderr, "Could not write %s: %s\n", file.path.UTF8String, e.localizedDescription.UTF8String);
    return false;
}

// Folders filled by an older build have the same blocks without LZFSE. Finding the blocks is the slow part, so those are
// taken over. False if there was nothing to take over.
bool take_over(NSURL* file) {
    NSURL* const old = file.URLByDeletingPathExtension;
    @autoreleasepool {
        NSData* from = [NSData dataWithContentsOfURL:old options:NSDataReadingMappedIfSafe error:nil];
        Header h = {};
        if (from.length < sizeof h) return false;
        memcpy(&h, from.bytes, sizeof h);
        if (!sensible(h, kMark)) return false;
        NSUInteger end = sizeof h;
        for (uint32_t l = 0; l < h.levels; ++l) end += bytes_of_level(h, l);
        if (from.length != end || !write_packed(h, static_cast<const uint8_t*>(from.bytes) + sizeof h, file)) return false;
    }
    [NSFileManager.defaultManager removeItemAtURL:old error:nil];
    return true;
}

id<MTLTexture> unpack_original(MTKTextureLoader* loader, const ImageFile& image, MTLStorageMode storage, NSError** error) {
    NSData* data = [NSData dataWithBytesNoCopy:const_cast<uint8_t*>(image.file.data()) length:image.file.size() freeWhenDone:NO];
    return [loader newTextureWithData:data
                              options:@{MTKTextureLoaderOptionSRGB : @(image.colour), MTKTextureLoaderOptionGenerateMipmaps : @YES,
                                        MTKTextureLoaderOptionTextureUsage : @(MTLTextureUsageShaderRead), MTKTextureLoaderOptionTextureStorageMode : @(storage)}
                                error:error];
}

}  // namespace

bool read_stand_in(const SharedBytes& file, PictureStandIn& out) {
    constexpr char mark[sizeof out.mark + 1] = "PropHuntStandIn1";
    if (file.size() != sizeof out || memcmp(file.data(), mark, sizeof out.mark)) return false;
    memcpy(&out, file.data(), sizeof out);
    return true;
}

PictureLoader::PictureLoader(id<MTLDevice> device, NSURL* packed) : device_(device), packed_(packed), originals_([[MTKTextureLoader alloc] initWithDevice:device]) {}

id<MTLTexture> PictureLoader::load(const ImageFile& image, NSError** error, bool small) const {
    if (image.exact) return unpack_original(originals_, image, MTLStorageModePrivate, error);
    if (id<MTLTexture> t = load_packed(image, small)) return t;
    return unpack_original(originals_, image, MTLStorageModePrivate, error);
}

// From the folder with everything the game loads.
static NSURL* fabrics_in(NSURL* content) { return [content URLByAppendingPathComponent:@"fabrics/fabrics.jpg"]; }

static id<MTLTexture> read_fabrics(id<MTLDevice> device, NSURL* content, NSURL* packed) {
    NSData* data = [NSData dataWithContentsOfURL:fabrics_in(content) options:NSDataReadingMappedIfSafe error:nil];
    id<MTLTexture> strip = data ? read_packed(device, packed_name(packed, 0, data.bytes, data.length), false) : nil;
    const bool compressed = strip != nil;
    if (data && !strip)
        strip = [[[MTKTextureLoader alloc] initWithDevice:device] newTextureWithData:data
            options:@{MTKTextureLoaderOptionSRGB : @NO, MTKTextureLoaderOptionTextureUsage : @(MTLTextureUsageShaderRead), MTKTextureLoaderOptionTextureStorageMode : @(MTLStorageModePrivate)}
              error:nil];
    // One square lies under the other in the file.
    const NSUInteger side = strip ? strip.width : 1, count = strip ? strip.height / side : 1;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:strip ? strip.pixelFormat : MTLPixelFormatRGBA8Unorm width:side height:side mipmapped:YES];
    d.textureType = MTLTextureType2DArray;
    d.arrayLength = count;
    d.usage = MTLTextureUsageShaderRead;
    d.storageMode = strip ? MTLStorageModePrivate : MTLStorageModeShared;
    if (compressed) {  // In the sizes below one block, neighbours in the strip share a block. Nobody could tell those from plain cloth.
        d.mipmapLevelCount = 1;
        while (side >> d.mipmapLevelCount >= kBlock && d.mipmapLevelCount < strip.mipmapLevelCount) ++d.mipmapLevelCount;
    }
    id<MTLTexture> squares = [device newTextureWithDescriptor:d];
    squares.label = @"Fabrics";
    if (!strip) {
        const uint8_t plain[4] = {128, 128, 128, 255};
        [squares replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 slice:0 withBytes:plain bytesPerRow:4 bytesPerImage:4];
        return squares;
    }
    id<MTLCommandBuffer> commands = [[device newCommandQueue] commandBuffer];
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    for (NSUInteger l = 0; l < (compressed ? squares.mipmapLevelCount : 1); ++l)
        for (NSUInteger i = 0, w = side >> l; i < count; ++i)
            [blit copyFromTexture:strip sourceSlice:0 sourceLevel:l sourceOrigin:MTLOriginMake(0, i * w, 0) sourceSize:MTLSizeMake(w, w, 1)
                        toTexture:squares destinationSlice:i destinationLevel:l destinationOrigin:MTLOriginMake(0, 0, 0)];
    if (!compressed) [blit generateMipmapsForTexture:squares];
    [blit endEncoding];
    [commands commit];
    [commands waitUntilCompleted];
    return squares;
}

id<MTLTexture> load_fabrics(id<MTLDevice> device, NSURL* resources) {
    // The menus and every map draw with the same squares, which nothing changes. So there is one copy for as long as anyone has it.
    static std::mutex mutex;
    static NSMapTable<NSString*, id<MTLTexture>>* const known = [NSMapTable strongToWeakObjectsMapTable];
    std::lock_guard lock(mutex);
    id<MTLTexture> squares = [known objectForKey:resources.path];
    if (squares.device == device) return squares;
    @autoreleasepool {  // The strip that the squares are cut from is as large again. It goes at once.
        squares = read_fabrics(device, [resources URLByAppendingPathComponent:@"content"], [resources URLByAppendingPathComponent:@"packed-pictures"]);
    }
    [known setObject:squares forKey:resources.path];
    return squares;
}

id<MTLTexture> PictureLoader::load_packed(const ImageFile& image, bool small) const {
    // The menus and a map show many of the same pictures. Nothing changes them, so there is one copy for as long as anyone has it.
    static std::mutex mutex;
    static NSMapTable<NSString*, id<MTLTexture>>* const known = [NSMapTable strongToWeakObjectsMapTable];
    NSURL* const file = packed_file(packed_, image);
    NSString* const name = small ? [file.path stringByAppendingString:@" small"] : file.path;
    const auto find = [&]() -> id<MTLTexture> {
        id<MTLTexture> t = [known objectForKey:name];
        return t.device == device_ ? t : nil;
    };
    {
        std::lock_guard lock(mutex);
        if (id<MTLTexture> t = find()) return t;
    }
    id<MTLTexture> const made = read_packed(device_, file, small);
    if (!made) return nil;
    std::lock_guard lock(mutex);
    if (id<MTLTexture> t = find()) return t;  // Another thread was faster.
    [known setObject:made forKey:name];
    return made;
}

// Returns false after saying what went wrong. `worst` gets the largest squared error of any picture.
static bool pack_texture(id<MTLTexture> t, const char* name, uint32_t colour, float good_enough, NSURL* file, float& worst) {
    const MTLPixelFormat f = t.pixelFormat;
    const bool blue_first = f == MTLPixelFormatBGRA8Unorm || f == MTLPixelFormatBGRA8Unorm_sRGB;
    if (!blue_first && f != MTLPixelFormatRGBA8Unorm && f != MTLPixelFormatRGBA8Unorm_sRGB) return true;  // Rare. The game reads the original.

    std::vector<uint8_t> pixels(t.width * t.height * 4);
    [t getBytes:pixels.data() bytesPerRow:t.width * 4 fromRegion:MTLRegionMake2D(0, 0, t.width, t.height) mipmapLevel:0];
    bool see_through = false;
    for (size_t i = 3; i < pixels.size() && !see_through; i += 4) see_through = pixels[i] != 255;
    const at_alpha_t alpha = !see_through ? at_alpha_opaque : colour == kForInterface ? at_alpha_premultiplied : at_alpha_not_premultiplied;
    at_encoder_t encoder = at_encoder_create(blue_first ? at_texel_format_bgra8_unorm : at_texel_format_rgba8_unorm, alpha, at_block_format_astc_4x4_ldr, alpha, nullptr);
    if (!encoder) return fprintf(stderr, "This Mac cannot compress pictures\n"), false;

    const Header header = {kMark, uint32_t(t.width), uint32_t(t.height), uint32_t(t.mipmapLevelCount), colour};
    NSMutableData* all = [NSMutableData data];
    for (NSUInteger l = 0; l < t.mipmapLevelCount; ++l) {
        const NSUInteger w = std::max<NSUInteger>(1, t.width >> l), h = std::max<NSUInteger>(1, t.height >> l);
        [t getBytes:pixels.data() bytesPerRow:w * 4 fromRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:l];
        NSMutableData* level = [NSMutableData dataWithLength:bytes_of(w, h)];
        const at_texel_region_t from = {pixels.data(), {uint32_t(w), uint32_t(h), 1}, w * 4, w * h * 4};
        const at_block_buffer_t to = {level.mutableBytes, blocks(w) * kBlockBytes, level.length};
        const float off = at_encoder_compress_texels(encoder, &from, &to, good_enough, colour ? at_flags_default : at_flags_weight_channels_equally);
        if (off < 0) return fprintf(stderr, "Could not compress the picture %s (%g)\n", name, off), false;
        if (l == 0) worst = std::max(worst, off);
        [all appendData:level];
    }
    return write_packed(header, static_cast<const uint8_t*>(all.bytes), file);
}

static bool pack(MTKTextureLoader* loader, const ImageFile& image, NSURL* file, float& worst) {
    NSError* e = nil;
    id<MTLTexture> t = unpack_original(loader, image, MTLStorageModeShared, &e);
    if (!t) return fprintf(stderr, "Could not read the picture %s: %s\n", image.name.c_str(), e.localizedDescription.UTF8String), false;
    return pack_texture(t, image.name.c_str(), image.colour, kGoodEnough, file, worst);
}

InterfacePicture::InterfacePicture(NSURL* file) : name_(file.lastPathComponent), data_([NSData dataWithContentsOfURL:file options:NSDataReadingMappedIfSafe error:nil]) {
    CGImageSourceRef source = data_ ? CGImageSourceCreateWithData((__bridge CFDataRef)data_, nullptr) : nullptr;
    if (!source) return;
    if (CGImageSourceGetStatus(source) == kCGImageStatusComplete) {
        NSDictionary* about = CFBridgingRelease(CGImageSourceCopyPropertiesAtIndex(source, 0, nullptr));
        width_ = [about[(__bridge NSString*)kCGImagePropertyPixelWidth] unsignedIntegerValue];
        height_ = [about[(__bridge NSString*)kCGImagePropertyPixelHeight] unsignedIntegerValue];
    }
    CFRelease(source);
}

NSURL* InterfacePicture::packed_file(NSURL* packed) const { return packed_name(packed, kForInterface, data_.bytes, data_.length); }

id<MTLTexture> InterfacePicture::load(id<MTLDevice> device, NSURL* packed, id<MTLCommandQueue> queue, dispatch_group_t made) const {
    id<MTLTexture> t = std::max(width_, height_) <= kNotWorthIt ? nil : read_packed(device, packed_file(packed), false);
    return t ?: unpack(queue, made);
}

id<MTLTexture> InterfacePicture::unpack(id<MTLCommandQueue> queue, dispatch_group_t made) const {
    CGImageSourceRef source = CGImageSourceCreateWithData((__bridge CFDataRef)data_, nullptr);
    CGImageRef image = source ? CGImageSourceCreateImageAtIndex(source, 0, nullptr) : nullptr;
    if (source) CFRelease(source);
    if (!image) return nil;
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
    t.storageMode = MTLStorageModeShared;
    id<MTLTexture> texture = [queue.device newTextureWithDescriptor:t];
    [texture replaceRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:0 withBytes:pixels.data() bytesPerRow:w * 4];
    make_smaller_copies(texture, queue, made);
    return texture;
}

bool InterfacePicture::pack(id<MTLCommandQueue> queue, NSURL* packed, bool& fresh, float& worst) const {
    fresh = false;
    if (readable() && std::max(width_, height_) <= kNotWorthIt) return true;
    NSURL* const file = packed_file(packed);
    fresh = ![NSFileManager.defaultManager fileExistsAtPath:file.path] && !take_over(file);
    if (!fresh) return true;
    dispatch_group_t made = dispatch_group_create();
    id<MTLTexture> t = readable() ? unpack(queue, made) : nil;
    if (!t) return fprintf(stderr, "Could not read the picture %s\n", name_.UTF8String), false;
    dispatch_group_wait(made, DISPATCH_TIME_FOREVER);
    return pack_texture(t, name_.UTF8String, kForInterface, kInterfaceGoodEnough, file, worst);
}

void make_smaller_copies(id<MTLTexture> texture, id<MTLCommandQueue> queue, dispatch_group_t made) {
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    [blit generateMipmapsForTexture:texture];
    [blit endEncoding];
    // The frame is drawn from another queue, which would not wait for this one.
    dispatch_group_enter(made);
    [commands addCompletedHandler:^(id<MTLCommandBuffer>) { dispatch_group_leave(made); }];
    [commands commit];
}

bool pack_pictures(NSURL* content, NSURL* interface, NSURL* packed) {
    NSFileManager* files = NSFileManager.defaultManager;
    NSError* e = nil;
    if (![files createDirectoryAtURL:packed withIntermediateDirectories:YES attributes:nil error:&e]) return fprintf(stderr, "%s\n", e.localizedDescription.UTF8String), false;
    MTKTextureLoader* loader = [[MTKTextureLoader alloc] initWithDevice:MTLCreateSystemDefaultDevice()];
    int fresh = 0, known = 0;
    float worst = 0;
    for (NSURL* url in [files enumeratorAtURL:content.URLByResolvingSymlinksInPath includingPropertiesForKeys:nil options:0 errorHandler:nil]) {
        if (![url.pathExtension isEqualToString:@"glb"]) continue;
        @autoreleasepool {
            const SharedBytes file_of_model = open_file(url.path.UTF8String);
            Model model;
            std::string error;
            if (!load_glb(file_of_model, model, error)) return fprintf(stderr, "%s: %s\n", url.path.UTF8String, error.c_str()), false;
            for (const ImageFile& image : model.images) {
                if (image.exact) continue;
                NSURL* file = packed_file(packed, image);
                if ([files fileExistsAtPath:file.path] || take_over(file)) {
                    ++known;
                    continue;
                }
                if (!pack(loader, image, file, worst)) return false;
                ++fresh;
            }
        }
    }
    if (NSData* fabrics = [NSData dataWithContentsOfURL:fabrics_in(content.URLByResolvingSymlinksInPath)]) {
        NSURL* const file = packed_name(packed, 0, fabrics.bytes, fabrics.length);
        if ([files fileExistsAtPath:file.path]) {
            ++known;
        } else {
            id<MTLTexture> strip = [loader newTextureWithData:fabrics
                                                      options:@{MTKTextureLoaderOptionSRGB : @NO, MTKTextureLoaderOptionGenerateMipmaps : @YES, MTKTextureLoaderOptionTextureUsage : @(MTLTextureUsageShaderRead),
                                                                MTKTextureLoaderOptionTextureStorageMode : @(MTLStorageModeShared)}
                                                        error:&e];
            if (!strip) return fprintf(stderr, "Could not read the fabrics: %s\n", e.localizedDescription.UTF8String), false;
            if (!pack_texture(strip, "fabrics", 0, kGoodEnough, file, worst)) return false;
            ++fresh;
        }
    }
    const auto say = [&](const char* whose) {
        printf("Compressed %d pictures of %s", fresh, whose);
        if (fresh) printf(", the worst with a signal of %.1f dB", -10 * std::log10(std::max(worst, 1e-9f)));
        printf(". %d were done before, or stay as they are.\n", known);
    };
    say("models");
    if (!interface) return true;
    fresh = known = 0, worst = 0;
    id<MTLCommandQueue> queue = [loader.device newCommandQueue];
    for (NSURL* url in [files contentsOfDirectoryAtURL:interface includingPropertiesForKeys:nil options:NSDirectoryEnumerationSkipsHiddenFiles error:nil]) {
        @autoreleasepool {
            bool is_fresh = false;
            if (!InterfacePicture(url).pack(queue, packed, is_fresh, worst)) return false;
            fresh += is_fresh, known += !is_fresh;
        }
    }
    say("the interface");
    return true;
}

}  // namespace ph
