#include "metal/light_file.h"

#include <CommonCrypto/CommonDigest.h>

#include <cstdio>
#include <map>
#include <vector>

#import "metal/pictures.h"
#import "metal/renderer.h"
#include "play/menu_scene.h"
#include "scene/map_scene.h"

namespace ph {
namespace {

// Change the digit when the file, or the steps in MetalRenderer::bake(), change. The shaders are counted in already.
constexpr char kMark[] = "PHL1" PH_LIGHT_SHADERS;

using Digest = std::array<uint8_t, CC_SHA256_DIGEST_LENGTH>;

class Hash {
public:
    Hash() { CC_SHA256_Init(&state_); }
    void add(const void* bytes, size_t count) {
        for (auto* p = static_cast<const uint8_t*>(bytes); count;) {
            const size_t now = std::min<size_t>(count, 1u << 30);
            CC_SHA256_Update(&state_, p, CC_LONG(now));
            p += now, count -= now;
        }
    }
    template <typename T>
    void add(const T& value) { add(&value, sizeof value); }
    Digest done() {
        Digest d;
        CC_SHA256_Final(d.data(), &state_);
        return d;
    }

private:
    CC_SHA256_CTX state_;
};

struct Header {
    char mark[4] = {'P', 'H', 'L', '1'};
    uint32_t width, height, depth;
    float brightness[4] = {};  // One for each phase.
};
static_assert(sizeof(Header) == 32 && kPhaseCount <= 4);

// One picture inside a file.
struct Piece {
    id<MTLTexture> texture;
    NSUInteger level, slice, offset, row, layer;  // The last two are the bytes in one row and in one layer.
    MTLSize size;
};
struct Layout {
    std::vector<Piece> pieces;
    std::array<size_t, kPhaseCount> maps;  // Where each phase's BrightnessMap starts.
    size_t points, length;
};

Layout layout_of(std::span<const StoredLight, kPhaseCount> lights) {
    constexpr NSUInteger kPixel = 8;  // Four half precision numbers.
    Layout l;
    size_t at = sizeof(Header);
    const auto add = [&](id<MTLTexture> t, NSUInteger level, NSUInteger slice, MTLSize size) {
        l.pieces.push_back({t, level, slice, at, size.width * kPixel, size.width * size.height * kPixel, size});
        at += size.width * size.height * size.depth * kPixel;
    };
    l.points = lights[0].bounce[0].width * lights[0].bounce[0].height * lights[0].bounce[0].depth;
    for (size_t i = 0; i < kPhaseCount; ++i) {
        for (id<MTLTexture> b : lights[i].bounce) add(b, 0, 0, MTLSizeMake(b.width, b.height, b.depth));
        for (NSUInteger level = 0; level < kReflectionLevels; ++level)
            for (NSUInteger face = 0; face < 6; ++face) add(lights[i].reflection, level, face, MTLSizeMake(kReflectionSize >> level, kReflectionSize >> level, 1));
        l.maps[i] = at;
        at += (l.points * sizeof(float) + 7) / 8 * 8;
    }
    l.length = at;
    return l;
}

}  // namespace

std::array<GpuFrame, kPhaseCount> bake_frames(const Scene& scene) {
    CameraPose pose;
    pose.position = scene.spawn;
    std::array<GpuFrame, kPhaseCount> frames;
    for (int i = 0; i < kPhaseCount; ++i) frames[size_t(i)] = make_frame(scene, look_for(Phase(i)), pose, 16, 9, 0, 0, nullptr);
    return frames;
}

NSURL* light_file(NSURL* folder, const Scene& scene, const std::array<GpuFrame, kPhaseCount>& frames) {
    std::map<uint32_t, Digest> shapes, pictures;
    const auto shape = [&](uint32_t mesh) {
        const auto [known, fresh] = shapes.try_emplace(mesh);
        if (fresh) {
            const GpuMesh& m = scene.meshes[mesh].gpu;
            Hash h;
            h.add(scene.vertices.data() + m.base_vertex, m.vertex_count * sizeof(GpuVertex));
            h.add(scene.indices.data() + m.first_index, m.index_count * sizeof(uint32_t));
            known->second = h.done();
        }
        return known->second;
    };
    const auto picture = [&](uint32_t image) {
        const auto [known, fresh] = pictures.try_emplace(image);
        if (fresh && image) {
            const SharedBytes& file = scene.images[image - 1].file;
            if (PictureStandIn s; read_stand_in(file, s)) return known->second = std::to_array(s.whole);
            Hash h;
            h.add(file.data(), file.size());
            known->second = h.done();
        }
        return known->second;
    };
    Hash all;
    all.add(kMark);
    for (uint32_t number : {kBakeBounces, kEarlyBatches, kLastBatches, kBakeRays, uint32_t(kReflectionLevels), uint32_t(kReflectionSize)}) all.add(number);
    all.add(frames);
    all.add(scene.bounds);
    all.add(scene.light_spacing);
    all.add(scene.lights.data(), scene.lights.size() * sizeof(GpuLight));
    const size_t still = scene.still_count();
    for (size_t i = 0; i < still; ++i) {
        const Instance& s = scene.instances[i];
        GpuMaterial m = scene.materials[s.material];
        all.add(picture(m.colour_image)), all.add(picture(m.glow_image));
        m.colour_image = m.surface_image = m.normal_image = m.glow_image = 0;
        all.add(&m, offsetof(GpuMaterial, fabric_image));  // Threads are as light as their cloth, on average.
        all.add(s.transform);
        all.add(uint32_t(s.transparent));
        all.add(shape(s.mesh));
    }
    const Digest d = all.done();
    NSMutableString* name = [NSMutableString string];
    for (int i = 0; i < 16; ++i) [name appendFormat:@"%02x", d[size_t(i)]];
    return [folder URLByAppendingPathComponent:[name stringByAppendingString:@".light"]];
}

bool read_light(id<MTLCommandQueue> queue, NSURL* file, const Scene& scene, std::span<StoredLight, kPhaseCount> lights) {
    const Layout layout = layout_of(lights);
    FILE* in = fopen(file.path.UTF8String, "rb");
    if (!in) return false;
    id<MTLBuffer> bytes = [queue.device newBufferWithLength:layout.length + 1 options:MTLResourceStorageModeShared];
    const size_t got = fread(bytes.contents, 1, layout.length + 1, in);
    fclose(in);
    Header h, expected;
    id<MTLTexture> size = lights[0].bounce[0];
    if (got != layout.length) return false;
    memcpy(&h, bytes.contents, sizeof h);
    if (memcmp(h.mark, expected.mark, sizeof h.mark) || h.width != size.width || h.height != size.height || h.depth != size.depth) return false;

    id<MTLCommandBuffer> commands = [queue commandBuffer];
    id<MTLBlitCommandEncoder> copy = [commands blitCommandEncoder];
    for (const Piece& p : layout.pieces)
        [copy copyFromBuffer:bytes sourceOffset:p.offset sourceBytesPerRow:p.row sourceBytesPerImage:p.layer sourceSize:p.size
                   toTexture:p.texture destinationSlice:p.slice destinationLevel:p.level destinationOrigin:MTLOriginMake(0, 0, 0)];
    [copy endEncoding];
    [commands commit];  // Everything drawn later waits for this by itself.
    for (size_t i = 0; i < kPhaseCount; ++i) {
        std::vector<float> values(layout.points);
        memcpy(values.data(), static_cast<const uint8_t*>(bytes.contents) + layout.maps[i], layout.points * sizeof(float));
        lights[i].brightness = h.brightness[i];
        lights[i].map = {scene.bounds.lo, scene.light_spacing, int(h.width), int(h.height), int(h.depth), std::move(values)};
    }
    return true;
}

bool write_light(id<MTLCommandQueue> queue, NSURL* file, std::span<const StoredLight, kPhaseCount> lights, std::string& error) {
    const Layout layout = layout_of(lights);
    id<MTLBuffer> bytes = [queue.device newBufferWithLength:layout.length options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    id<MTLBlitCommandEncoder> copy = [commands blitCommandEncoder];
    for (const Piece& p : layout.pieces)
        [copy copyFromTexture:p.texture sourceSlice:p.slice sourceLevel:p.level sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:p.size
                     toBuffer:bytes destinationOffset:p.offset destinationBytesPerRow:p.row destinationBytesPerImage:p.layer];
    [copy endEncoding];
    [commands commit];
    [commands waitUntilCompleted];
    if (commands.error) return error = commands.error.localizedDescription.UTF8String, false;
    Header h;
    id<MTLTexture> size = lights[0].bounce[0];
    h.width = uint32_t(size.width), h.height = uint32_t(size.height), h.depth = uint32_t(size.depth);
    for (size_t i = 0; i < kPhaseCount; ++i) {
        h.brightness[i] = lights[i].brightness;
        memcpy(static_cast<uint8_t*>(bytes.contents) + layout.maps[i], lights[i].map.values.data(), layout.points * sizeof(float));
    }
    memcpy(bytes.contents, &h, sizeof h);
    NSError* e = nil;
    if ([[NSData dataWithBytesNoCopy:bytes.contents length:layout.length freeWhenDone:NO] writeToURL:file options:NSDataWritingAtomic error:&e]) return true;
    return error = e.localizedDescription.UTF8String, false;
}

bool pack_light(const std::string& content, NSURL* shaders, NSURL* packed) {
    NSFileManager* files = NSFileManager.defaultManager;
    NSError* e = nil;
    if (![files createDirectoryAtURL:packed withIntermediateDirectories:YES attributes:nil error:&e]) return fprintf(stderr, "%s\n", e.localizedDescription.UTF8String), false;
    NSMutableSet<NSString*>* used = [NSMutableSet set];
    int fresh = 0;
    for (int i = 0; i <= kMapCount; ++i) {
        const bool menus = i == kMapCount;  // The last one is the place behind them.
        const MapId id = MapId(menus ? 0 : i);
        if (!menus && ![files fileExistsAtPath:@((content + "/maps/" + map_folder(id) + "/map.json").c_str())]) continue;
        @autoreleasepool {
            MapFile map;
            Scene scene;
            std::string error;
            bool good = menus ? load_menu_place(content, scene, error) : load_map(content, id, map, error) && load_map_scene(content, map, scene, error);
            if (good) {
                NSURL* file = light_file(packed, scene, bake_frames(scene));
                [used addObject:file.lastPathComponent];
                if ([files fileExistsAtPath:file.path]) continue;
                auto renderer = Renderer::create(MTLCreateSystemDefaultDevice(), shaders, scene, MTLPixelFormatBGRA8Unorm, error);
                good = renderer && renderer->keep_light(file, error);
                ++fresh;
            }
            if (!good) return fprintf(stderr, "The light of the %s: %s\n", menus ? "menus" : map_folder(id), error.c_str()), false;
        }
    }
    for (NSURL* old in [files contentsOfDirectoryAtURL:packed includingPropertiesForKeys:nil options:0 error:nil])
        if ([old.pathExtension isEqualToString:@"light"] && ![used containsObject:old.lastPathComponent]) [files removeItemAtURL:old error:nil];
    printf("Worked out the light of %d places. %d were done before.\n", fresh, int(used.count) - fresh);
    return true;
}

}  // namespace ph
