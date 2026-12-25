// Draws a picture of every Prop from its finished model, for the menus. Runs during the build.
//   form_pictures CONTENT SHADERS OUT [ID...]
#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#import <Metal/Metal.h>
#import <MetalKit/MetalKit.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <future>

#include "assets/model.h"
#include "form_pictures/shot.h"
#include "render/pack.h"
#include "render/ray_tree.h"
#include "sim/forms.h"
#include "sim/map_file.h"

using namespace ph;

namespace {

constexpr uint32_t kSize = 320;    // Sharp in the largest place that shows one, on the largest Mac display.
constexpr uint32_t kRays = PH_RAYS_BY_HAND ? 32 : 384;  // For each pixel. By hand they are slow, so those pictures are grainy.
constexpr uint32_t kAtOnce = 32;   // A few at a time, so the Mac stays smooth meanwhile.
constexpr float kExposure = 0.785f;
constexpr float kMargin = 0.97f;   // How much of the picture the Prop fills.

// Where each Prop is seen from, in degrees: how far round to the right, and how far up. As approved in art/props.
struct View {
    const char* id;
    float yaw, pitch;
};
const View kViews[] = {
    {"painted-plate", 16, 12}, {"watering-can", 24, 16}, {"rocking-horse", 38, 16}, {"gear-housing", 20, 16}, {"easel", -24, 16},
    {"nutcracker", 22, 16}, {"sewing-mannequin", 24, 16}, {"rubber-duck", 34, 16}, {"wind-up-key", 18, 16}, {"glass-inkwell", 30, 16},
    {"spinning-top", 24, 16}, {"magnifying-glass", 20, 12}, {"brush-jar", 26, 16}, {"ship-anchor", 26, 16}, {"rum-cask", 56, 16},
    {"rowboat", 46, 16}, {"fishing-crate", 32, 16}, {"deck-cannon", 36, 16}, {"lobster-traps", 34, 16}, {"hemp-rope", 28, 26},
    {"life-buoy", 20, 16}, {"treasure-chest", 30, 16}, {"porthole-lantern", 16, 16}, {"wooden-oar", 16, 16}, {"ice-bucket", 20, 16},
    {"message-bottle", 18, 16}, {"frying-pan", 30, 30}, {"brass-compass", 14, 30}, {"grog-mug", 30, 16}, {"sailors-cap", 24, 22},
    {"glass-float", 20, 16}, {"ship-in-a-bottle", 14, 16},
};
View view_of(const char* id) {
    for (const View& v : kViews)
        if (!std::strcmp(v.id, id)) return v;
    return {id, 28, 16};
}

float3 towards(float yaw, float pitch) {
    const float y = yaw * kPi / 180, p = pitch * kPi / 180;
    return {ph::sin(y) * ph::cos(p), ph::sin(p), ph::cos(y) * ph::cos(p)};
}

// The model as one plain list of triangles, standing as it rests.
void flatten(const Model& model, std::vector<ShotCorner>& corners, std::vector<uint32_t>& material_of) {
    std::vector<float4x4> places;
    Stance::rest(model.nodes).place(model.nodes, places);
    for (const ModelPart& part : model.parts) {
        const float4x4& m = places[size_t(part.node)];
        for (uint32_t i = 0; i < part.mesh.index_count; ++i) {
            const GpuVertex& v = model.vertices[part.mesh.base_vertex + model.indices[part.mesh.first_index + i]];
            const float3 p = (m * float4(v.px, v.py, v.pz, 1)).xyz(), n = normalize((m * float4(unpack_direction(v.normal), 0)).xyz()),
                         t = normalize((m * float4(unpack_direction(v.tangent), 0)).xyz());
            corners.push_back({p.x, p.y, p.z, n.x, n.y, n.z, t.x, t.y, t.z, v.tangent & 1 ? -1.f : 1.f, v.u, v.v});
            if (i % 3 == 0) material_of.push_back(uint32_t(part.material >= 0 ? part.material : int(model.materials.size())));
        }
    }
}

std::vector<RayTriangle> triangles_of(const std::vector<ShotCorner>& corners) {
    std::vector<RayTriangle> all;
    const auto at = [&](size_t i) { return float3(corners[i].px, corners[i].py, corners[i].pz); };
    for (size_t i = 0; i < corners.size(); i += 3) all.push_back({at(i), at(i + 1), at(i + 2), 0, uint32_t(i / 3)});
    return all;
}

// Stands back far enough to see it all, then trims the picture to exactly what is there.
Shot frame(const std::vector<ShotCorner>& corners, const View& view) {
    float3 lo(1e9f), hi(-1e9f);
    for (const ShotCorner& c : corners) lo = min(lo, float3(c.px, c.py, c.pz)), hi = max(hi, float3(c.px, c.py, c.pz));
    const float3 centre = (lo + hi) * 0.5f, back = towards(view.yaw, view.pitch), right = normalize(cross(float3(0, 1, 0), back)), up = cross(back, right);
    const float3 eye = centre + back * (length(hi - lo) * 0.5f / ph::sin(0.2915f));  // A 60 mm lens.
    float2 a(1e9f, 1e9f), b(-1e9f, -1e9f);
    for (const ShotCorner& c : corners) {
        const float3 d = float3(c.px, c.py, c.pz) - eye;
        const float away = -dot(d, back), x = dot(d, right) / away, y = dot(d, up) / away;
        a = {min(a.x, x), min(a.y, y)}, b = {max(b.x, x), max(b.y, y)};
    }
    Shot s = {};
    s.eye = float4(eye, 0);
    s.right = float4(right, (a.x + b.x) * 0.5f);
    s.up = float4(up, (a.y + b.y) * 0.5f);
    s.forward = float4(-back, max(b.x - a.x, b.y - a.y) * 0.5f / kMargin);
    s.to_sun = float4(towards(-40, 34), 0.03f);
    s.sun = {4.6f, 4.6f * 0.745f, 4.6f * 0.558f, 0};
    s.size = kSize;
    return s;
}

class Studio {
public:
    bool open(NSURL* shaders) {
        device_ = MTLCreateSystemDefaultDevice();
        queue_ = [device_ newCommandQueue];
        NSError* e = nil;
        id<MTLLibrary> library = [device_ newLibraryWithURL:shaders error:&e];
        id<MTLFunction> f = [library newFunctionWithName:@"follow_light"];
        if (f) follow_ = [device_ newComputePipelineStateWithFunction:f error:&e];
        if (!follow_) fprintf(stderr, "Could not prepare the drawing: %s\n", e.localizedDescription.UTF8String);
        loader_ = [[MTKTextureLoader alloc] initWithDevice:device_];
        return follow_ != nil;
    }

    bool draw(const Model& model, const View& view, NSURL* out) {
        std::vector<ShotCorner> corners;
        std::vector<uint32_t> material_of;
        flatten(model, corners, material_of);
        if (corners.empty()) return fprintf(stderr, "%s has no shapes\n", view.id), false;
        std::vector<GpuMaterial> materials;
        for (const ModelMaterial& m : model.materials) materials.push_back(m.values);
        GpuMaterial plain = {};
        plain.base_metallic = {0.5f, 0.5f, 0.5f, 0}, plain.rough_coat.x = 0.8f, plain.emissive_alpha.w = 1;
        materials.push_back(plain);

        NSMutableArray<id<MTLTexture>>* textures = [NSMutableArray array];
        id<MTLBuffer> pictures = [device_ newBufferWithLength:std::max<size_t>(1, model.images.size()) * sizeof(MTLResourceID) options:MTLResourceStorageModeShared];
        for (const ImageFile& image : model.images) {
            NSError* e = nil;
            id<MTLTexture> t = [loader_ newTextureWithData:[NSData dataWithBytesNoCopy:const_cast<uint8_t*>(image.file.data()) length:image.file.size() freeWhenDone:NO]
                                                   options:@{MTKTextureLoaderOptionSRGB : @(image.colour), MTKTextureLoaderOptionGenerateMipmaps : @YES}
                                                     error:&e];
            if (!t) return fprintf(stderr, "%s: could not read %s: %s\n", view.id, image.name.c_str(), e.localizedDescription.UTF8String), false;
            static_cast<MTLResourceID*>(pictures.contents)[textures.count] = t.gpuResourceID;
            [textures addObject:t];
        }
        id<MTLBuffer> corner_buffer = buffer(corners), material_of_buffer = buffer(material_of), material_buffer = buffer(materials);
        id<MTLBuffer> sums = [device_ newBufferWithLength:kSize * kSize * sizeof(float4) options:MTLResourceStorageModeShared];
        memset(sums.contents, 0, sums.length);
        id<MTLAccelerationStructure> shape = PH_RAYS_BY_HAND ? nil : make_shape(corner_buffer, material_of.size());
        id<MTLBuffer> tree = PH_RAYS_BY_HAND ? buffer(make_ray_tree(triangles_of(corners))) : nil;

        Shot shot = frame(corners, view);
        id<MTLCommandBuffer> last = nil;
        for (shot.first = 0; shot.first < kRays; shot.first += kAtOnce) {
            shot.count = kAtOnce;
            id<MTLCommandBuffer> commands = [queue_ commandBuffer];
            id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
            [enc setComputePipelineState:follow_];
            [enc setBytes:&shot length:sizeof shot atIndex:0];
            if (tree) [enc setBuffer:tree offset:0 atIndex:1];
            else [enc setAccelerationStructure:shape atBufferIndex:1];
            [enc setBuffer:corner_buffer offset:0 atIndex:2];
            [enc setBuffer:material_of_buffer offset:0 atIndex:3];
            [enc setBuffer:material_buffer offset:0 atIndex:4];
            [enc setBuffer:pictures offset:0 atIndex:5];
            [enc setBuffer:sums offset:0 atIndex:6];
            for (id<MTLTexture> t in textures) [enc useResource:t usage:MTLResourceUsageRead];
            [enc dispatchThreads:MTLSizeMake(kSize, kSize, 1) threadsPerThreadgroup:MTLSizeMake(8, 8, 1)];
            [enc endEncoding];
            [commands commit];
            last = commands;
        }
        [last waitUntilCompleted];
        if (last.error) return fprintf(stderr, "%s: %s\n", view.id, last.error.localizedDescription.UTF8String), false;
        return save(static_cast<const float4*>(sums.contents), out);
    }

private:
    template <typename T>
    id<MTLBuffer> buffer(const std::vector<T>& v) { return [device_ newBufferWithBytes:v.data() length:v.size() * sizeof(T) options:MTLResourceStorageModeShared]; }

    id<MTLAccelerationStructure> make_shape(id<MTLBuffer> corners, NSUInteger triangles) {
        MTLAccelerationStructureTriangleGeometryDescriptor* g = [MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
        g.vertexBuffer = corners;
        g.vertexStride = sizeof(ShotCorner);
        g.vertexFormat = MTLAttributeFormatFloat3;
        g.triangleCount = triangles;
        g.opaque = YES;
        MTLPrimitiveAccelerationStructureDescriptor* d = [MTLPrimitiveAccelerationStructureDescriptor descriptor];
        d.geometryDescriptors = @[ g ];
        const MTLAccelerationStructureSizes sizes = [device_ accelerationStructureSizesWithDescriptor:d];
        id<MTLAccelerationStructure> shape = [device_ newAccelerationStructureWithSize:sizes.accelerationStructureSize];
        id<MTLBuffer> scratch = [device_ newBufferWithLength:sizes.buildScratchBufferSize options:MTLResourceStorageModePrivate];
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        id<MTLAccelerationStructureCommandEncoder> enc = [commands accelerationStructureCommandEncoder];
        [enc buildAccelerationStructure:shape descriptor:d scratchBuffer:scratch scratchBufferOffset:0];
        [enc endEncoding];
        [commands commit];
        return shape;
    }

    static uint8_t encoded(float v) {
        v = saturate(v);
        return uint8_t(std::lround(255 * (v <= 0.0031308f ? v * 12.92f : 1.055f * ph::pow(v, 1 / 2.4f) - 0.055f)));
    }

    static bool save(const float4* sums, NSURL* out) {
        std::vector<uint8_t> pixels(kSize * kSize * 4);
        for (size_t i = 0; i < kSize * kSize; ++i) {
            const float4 s = sums[i];
            const float3 c = s.xyz() * (kExposure / max(s.w, 1.f));
            pixels[i * 4] = encoded(c.x), pixels[i * 4 + 1] = encoded(c.y), pixels[i * 4 + 2] = encoded(c.z);
            pixels[i * 4 + 3] = uint8_t(std::lround(255 * s.w / kRays));
        }
        NSData* data = [NSData dataWithBytes:pixels.data() length:pixels.size()];
        CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGDataProviderRef from = CGDataProviderCreateWithCFData((__bridge CFDataRef)data);
        CGImageRef image = CGImageCreate(kSize, kSize, 8, 32, kSize * 4, space, uint32_t(kCGImageAlphaLast), from, nullptr, false, kCGRenderingIntentDefault);
        CGImageDestinationRef file = CGImageDestinationCreateWithURL((__bridge CFURLRef)out, CFSTR("public.png"), 1, nullptr);
        bool good = false;
        if (file) {
            CGImageDestinationAddImage(file, image, nullptr);
            good = CGImageDestinationFinalize(file);
            CFRelease(file);
        }
        CGImageRelease(image);
        CGDataProviderRelease(from);
        CGColorSpaceRelease(space);
        if (!good) fprintf(stderr, "Could not write %s\n", out.path.UTF8String);
        return good;
    }

    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    id<MTLComputePipelineState> follow_;
    MTKTextureLoader* loader_;
};

}  // namespace

int main(int count, char** arguments) {
    if (count < 4) return fprintf(stderr, "form_pictures CONTENT SHADERS OUT [ID...]\n"), 2;
    const std::string content = arguments[1];
    NSURL* out = [NSURL fileURLWithPath:@(arguments[3])];
    [NSFileManager.defaultManager createDirectoryAtURL:out withIntermediateDirectories:YES attributes:nil error:nil];
    Studio studio;
    if (!studio.open([NSURL fileURLWithPath:@(arguments[2])])) return 1;

    struct Loading {
        const Form* form;
        std::string error;
        std::future<std::shared_ptr<const Model>> model;
    };
    std::vector<Loading> all;
    for (const Form& f : form_table())
        if (count == 4 || std::any_of(arguments + 4, arguments + count, [&](const char* id) { return !std::strcmp(id, f.id); })) all.push_back({&f, "", {}});
    for (Loading& l : all)
        l.model = std::async(std::launch::async, [&l, &content] { return load_model(content + "/props/" + map_folder(l.form->map) + "/" + l.form->id + ".glb", l.error); });
    for (Loading& l : all) {
        @autoreleasepool {
            const auto model = l.model.get();
            if (!model) return fprintf(stderr, "%s\n", l.error.c_str()), 1;
            if (!studio.draw(*model, view_of(l.form->id), [out URLByAppendingPathComponent:[NSString stringWithFormat:@"form-%s.png", l.form->id]])) return 1;
        }
    }
    return 0;
}
