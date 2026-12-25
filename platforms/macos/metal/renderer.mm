#import "metal/renderer.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <map>

#include "metal/effects_renderer.h"
#include "metal/finish_painter.h"
#include "metal/light_file.h"
#include "metal/pictures.h"
#include "metal/scene_images.h"
#include "render/shading.h"
#include "render/ray_tree.h"

namespace ph {

const char* const kPassNames[kPassCount] = {"Sun shadows", "Depth and normals", "Ambient occlusion", "Sunlit air",
                                            "Main pass", "Bloom", "Tone mapping", "Bending shapes"};
namespace {

constexpr int kFramesInFlight = 3;
// What to draw is chosen for each view: still things in each shadow cascade, moving things in each
// shadow cascade, then the camera.
constexpr int kMovingViews = PH_CASCADES, kCameraView = 2 * PH_CASCADES, kViews = kCameraView + 1;
constexpr float kUnseen = 0.6f;  // Pixels. A simpler shape is used once its surface is off by less than this.
constexpr int kBloomLevels = 6;
constexpr NSUInteger kSamplesPerPass = 4;
constexpr NSUInteger kTimedPasses = kCameraView + kPassCount - 1;

using Clock = std::chrono::steady_clock;
double ms_since(Clock::time_point t) { return std::chrono::duration<double, std::milli>(Clock::now() - t).count(); }

struct BakePass {
    uint32_t pass, rays, seed, mirror_level;
};

struct DrawCall {
    uint32_t mesh, first, count;
};
struct ViewDraws {
    std::vector<DrawCall> solid, holes, hand, clear, fading, fading_holes;
    MTLScissorRect area = {};  // For moving shadows, the part of the map they can touch.
    uint64_t triangles = 0;
};

class MetalRenderer final : public Renderer {
public:
    // Everything that does not depend on the scene: loads the shaders and builds them into what the GPU runs.
    bool prepare(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error) {
        device_ = device;
        output_ = output;
        queue_ = [device newCommandQueue];
        in_flight_ = dispatch_semaphore_create(kFramesInFlight);
        NSError* e = nil;
        library_ = [device newLibraryWithURL:shaders error:&e];
        if (!library_) return fail(error, @"Could not load the shaders", e);
        if (!make_pipelines(error)) return false;
        if (!effects_.start(device, library_, queue_, MTLPixelFormatRG11B10Float, MTLPixelFormatDepth32Float, 4, kFramesInFlight, &e))
            return fail(error, @"Could not build the effects", e);
        if (!painter_->start(device, library_, &e)) return fail(error, @"Could not build the painter of finishes", e);
        return true;
    }

    bool start(id<MTLDevice> device, NSURL* shaders, const Scene& scene, MTLPixelFormat output, std::string& error) {
        if (!PH_RAYS_BY_HAND && !device.supportsRaytracing) return fail(error, @"This GPU cannot trace rays", nil);
        if (!prepare(device, shaders, output, error)) return false;
        if (PH_RAYS_BY_HAND && !trace_by_hand([shaders URLByDeletingLastPathComponent], error)) return false;
        make_buffers(scene);
        NSURL* resources = shaders.URLByDeletingLastPathComponent;
        @autoreleasepool {  // Lets go of everything that was only needed for loading.
            if (!load_images(scene, [resources URLByAppendingPathComponent:@"packed-pictures"], error)) return false;
        }
        make_fixed_textures(scene);
        make_timers();
        auto t = Clock::now();
        const std::array<GpuFrame, kPhaseCount> frames = bake_frames(scene);
        light_was_stored_ = read_light(queue_, light_file([resources URLByAppendingPathComponent:@"packed-light"], scene, frames), scene, stored_);
        if (!light_was_stored_) bake(scene, frames);
        bake_seconds_ = ms_since(t) / 1000;
        return true;
    }

    void resize(uint32_t width, uint32_t height) override {
        if (width == width_ && height == height_) return;
        wait_until_idle();
        width_ = width;
        height_ = height;
        NSUInteger hw = (width + 1) / 2, hh = (height + 1) / 2;
        effects_.resize(width, height);
        colour4_ = texture(MTLPixelFormatRG11B10Float, width, height, MTLTextureUsageRenderTarget, 4, MTLStorageModeMemoryless);
        depth4_ = texture(MTLPixelFormatDepth32Float, width, height, MTLTextureUsageRenderTarget, 4, MTLStorageModeMemoryless);
        lit_ = texture(MTLPixelFormatRG11B10Float, width, height, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        half_depth_ = texture(MTLPixelFormatDepth32Float, hw, hh, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead);
        half_normal_ = texture(MTLPixelFormatRG16Snorm, hw, hh, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead);
        occlusion_raw_ = texture(MTLPixelFormatRG16Float, hw, hh, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        occlusion_ = texture(MTLPixelFormatRG16Float, hw, hh, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:hw height:hh mipmapped:YES];
        d.mipmapLevelCount = kBloomLevels;
        d.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        d.storageMode = MTLStorageModePrivate;
        bloom_ = [device_ newTextureWithDescriptor:d];
        for (int i = 0; i < kBloomLevels; ++i)
            bloom_levels_[i] = [bloom_ newTextureViewWithPixelFormat:bloom_.pixelFormat textureType:MTLTextureType2D levels:NSMakeRange(NSUInteger(i), 1) slices:NSMakeRange(0, 1)];
        frame_number_ = 0;
        blurred_picture_ = nil;
    }

    void draw(const Scene& scene, const CameraPose& pose, float seconds, id<MTLTexture> target, id<CAMetalDrawable> drawable,
              std::function<void(const FrameTiming&)> done) override {
        dispatch_semaphore_wait(in_flight_, DISPATCH_TIME_FOREVER);
        auto started = Clock::now();
        const uint32_t slot = slot_;
        slot_ = (slot_ + 1) % kFramesInFlight;
        PerFrame& mine = frames_[slot];
        change_pictures(scene);

        GpuFrame f = make_frame(scene, scene.daylight.look(), pose, width_, height_, seconds, frame_number_, have_previous_ ? &previous_ : nullptr);
        resting_.watch(scene);
        const uint32_t redraw = still_shadows_.update(f, frame_number_, resting_.wrong(), resting_.missing());
        for (int i = 0; i < PH_CASCADES; ++i)
            if (redraw >> i & 1) resting_.redrawn(i);
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        commands.label = @"Frame";
        choose_light(commands, scene.daylight);
        f.reflection_centre.w = light_->brightness;
        float around = 0;
        for (int i = 0; i < kPhaseCount; ++i)
            if (const float share = scene.daylight.weight(Phase(i))) around += share * stored_[i].map.at(pose.position);
        const float eye = eye_.adjust(around, f.open_average.w, pose.position, seconds - before_);
        f.post.x *= eye;
        // A flash is as bright on the screen in a dark room as in the open, and a shot right at a wall lights it no more
        // than the sun would. Otherwise each shot indoors would fill the screen with white.
        for (GpuFlash& flash : f.flashes) flash.colour = float4(flash.colour.xyz(), flash.colour.w * 0.6f * luminance(f.sun_colour.xyz())) / eye;
        before_ = seconds;
        previous_ = f.view_projection;
        have_previous_ = true;
        memcpy(mine.frame.contents, &f, sizeof f);
        update_moving(scene, mine);
        effects_.update(scene, f, eye, slot);
        ViewDraws views[kViews];
        std::array<bool, kCameraView> drawn = {};
        for (int i = 0; i < PH_CASCADES; ++i) drawn[size_t(i)] = redraw >> i & 1;
        choose_visible(scene, f, drawn, mine, views);

        FrameTiming timing;
        const ViewDraws& camera = views[kCameraView];
        timing.draws = uint32_t(camera.solid.size() + camera.holes.size() + camera.hand.size() + camera.clear.size() + camera.fading.size() + camera.fading_holes.size());
        timing.triangles = camera.triangles;
        for (int i = 0; i < kCameraView; ++i) timing.shadow_triangles += views[i].triangles;

        run_bend(commands, scene, views, mine);
        draw_shadows(commands, views, drawn, mine);
        draw_depth(commands, camera, mine);
        run_occlusion(commands, mine);
        run_air(commands, mine);
        effects_.draw_smoke(commands, slot, light_for_effects(mine));
        draw_main(commands, camera, mine, slot);
        run_bloom(commands, mine);
        blurred_picture_ = nil;
        if (overlay_) overlay_->prepare(commands, slot);
        draw_final(commands, target, mine, slot);
        if (drawable) [commands presentDrawable:drawable];
        dispatch_semaphore_t in_flight = in_flight_;
        id<MTLCounterSampleBuffer> samples = mine.samples;
        double tick_ms = tick_ms_;
        const bool bends = !scene.bends.empty();
        timing.cpu_ms = ms_since(started);
        [commands addCompletedHandler:^(id<MTLCommandBuffer> c) {
            FrameTiming t = timing;
            t.gpu_ms = (c.GPUEndTime - c.GPUStartTime) * 1000;
            t.gpu_end = c.GPUEndTime;
            read_timers(samples, tick_ms, bends, drawn, t);
            if (c.error) NSLog(@"A frame was not drawn: %@", c.error.localizedDescription);
            dispatch_semaphore_signal(in_flight);
            if (done) done(t);
        }];
        [commands commit];
        ++frame_number_;
    }

    void draw_picture(id<MTLTexture> picture, float4 part, id<MTLTexture> target, id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) override {
        dispatch_semaphore_wait(in_flight_, DISPATCH_TIME_FOREVER);
        const auto started = Clock::now();
        const uint32_t slot = slot_;
        slot_ = (slot_ + 1) % kFramesInFlight;
        PerFrame& mine = frames_[slot];
        const GpuFrame f = {};  // Tells the interface that the colours behind it are finished.
        memcpy(mine.frame.contents, &f, sizeof f);
        have_previous_ = false;

        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        commands.label = @"Frame with a picture";
        if (picture != blurred_picture_ || memcmp(&part, &blurred_part_, sizeof part)) {  // It stays the same from frame to frame.
            blurred_picture_ = picture;
            blurred_part_ = part;
            id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
            [enc setTexture:picture atIndex:0];
            [enc setTexture:lit_ atIndex:1];
            [enc setBytes:&part length:sizeof part atIndex:0];
            dispatch(enc, "picture_behind", MTLSizeMake(lit_.width, lit_.height, 1));
            [enc endEncoding];
            run_bloom(commands, mine);
        }
        if (overlay_) overlay_->prepare(commands, slot);
        draw_final(commands, target, mine, slot, picture, part);
        if (drawable) [commands presentDrawable:drawable];
        dispatch_semaphore_t in_flight = in_flight_;
        FrameTiming timing;
        timing.cpu_ms = ms_since(started);
        [commands addCompletedHandler:^(id<MTLCommandBuffer> c) {
            FrameTiming t = timing;
            t.gpu_ms = (c.GPUEndTime - c.GPUStartTime) * 1000;
            t.gpu_end = c.GPUEndTime;
            dispatch_semaphore_signal(in_flight);
            if (done) done(t);
        }];
        [commands commit];
    }

    void wait_until_idle() override {
        for (int i = 0; i < kFramesInFlight; ++i) dispatch_semaphore_wait(in_flight_, DISPATCH_TIME_FOREVER);
        for (int i = 0; i < kFramesInFlight; ++i) dispatch_semaphore_signal(in_flight_);
    }
    double bake_seconds() const override { return bake_seconds_; }
    bool light_was_stored() const override { return light_was_stored_; }
    bool keep_light(NSURL* file, std::string& error) override { return write_light(queue_, file, stored_, error); }
    bool in_full(const Scene& scene, uint32_t image) const override { return wanted_.in_full(scene, image); }
    void catch_up(const Scene& scene) override {
        if (wanted_.settled(scene)) return;
        wait_until_idle();
        for (const auto began = Clock::now(); !wanted_.settled(scene) && ms_since(began) < 20000; [NSThread sleepForTimeInterval:0.002]) change_pictures(scene);
    }
    void set_overlay(Overlay* overlay) override { overlay_ = overlay; }

private:
    struct PerFrame {
        id<MTLBuffer> frame, instances, visible, bones, bent;
        id<MTLCounterSampleBuffer> samples;
    };

    static bool fail(std::string& error, NSString* what, NSError* e) {
        error = [NSString stringWithFormat:@"%@%@%@", what, e ? @": " : @"", e ? e.localizedDescription : @""].UTF8String;
        return false;
    }

    // --- Setup ---
    id<MTLTexture> texture(MTLPixelFormat format, NSUInteger w, NSUInteger h, MTLTextureUsage usage, NSUInteger samples = 1,
                           MTLStorageMode mode = MTLStorageModePrivate) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:w height:h mipmapped:NO];
        d.usage = usage;
        d.storageMode = mode;
        if (samples > 1) {
            d.textureType = MTLTextureType2DMultisample;
            d.sampleCount = samples;
        }
        return [device_ newTextureWithDescriptor:d];
    }
    id<MTLTexture> volume(MTLPixelFormat format, NSUInteger w, NSUInteger h, NSUInteger depth) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor new];
        d.textureType = MTLTextureType3D;
        d.pixelFormat = format;
        d.width = w;
        d.height = h;
        d.depth = depth;
        d.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        d.storageMode = MTLStorageModePrivate;
        return [device_ newTextureWithDescriptor:d];
    }

    id<MTLRenderPipelineState> render_pipeline(NSString* vertex, NSString* fragment, MTLPixelFormat colour, MTLPixelFormat depth,
                                               NSUInteger samples, bool blend, NSError** e) {
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = fragment ?: vertex;
        d.vertexFunction = [library_ newFunctionWithName:vertex];
        if (fragment) d.fragmentFunction = [library_ newFunctionWithName:fragment];
        d.colorAttachments[0].pixelFormat = colour;
        d.depthAttachmentPixelFormat = depth;
        d.rasterSampleCount = samples;
        d.alphaToCoverageEnabled = [fragment isEqualToString:@"hole_fragment"];
        if (blend) {
            d.colorAttachments[0].blendingEnabled = YES;
            d.colorAttachments[0].sourceRGBBlendFactor = MTLBlendFactorSourceAlpha;
            d.colorAttachments[0].destinationRGBBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
        }
        return [device_ newRenderPipelineStateWithDescriptor:d error:e];
    }

    bool make_pipelines(std::string& error) {
        NSError* e = nil;
        const MTLPixelFormat none = MTLPixelFormatInvalid, d32 = MTLPixelFormatDepth32Float, hdr = MTLPixelFormatRG11B10Float;
        if (!(shadow_pipeline_ = render_pipeline(@"shadow_vertex", nil, none, d32, 1, false, &e)) ||
            !(kept_shadow_pipeline_ = render_pipeline(@"final_vertex", @"kept_shadow_fragment", none, d32, 1, false, &e)) ||
            !(depth_pipeline_ = render_pipeline(@"depth_vertex", @"depth_fragment", MTLPixelFormatRG16Snorm, d32, 1, false, &e)) ||
            !(surface_pipeline_ = render_pipeline(@"surface_vertex", @"surface_fragment", hdr, d32, 4, false, &e)) ||
            !(glass_pipeline_ = render_pipeline(@"surface_vertex", @"glass_fragment", hdr, d32, 4, true, &e)) ||
            !(hand_pipeline_ = render_pipeline(@"surface_vertex", @"hand_fragment", hdr, d32, 4, false, &e)) ||
            !(hole_shadow_pipeline_ = render_pipeline(@"hole_shadow_vertex", @"hole_shadow_fragment", none, d32, 1, false, &e)) ||
            !(hole_depth_pipeline_ = render_pipeline(@"depth_vertex", @"hole_depth_fragment", MTLPixelFormatRG16Snorm, d32, 1, false, &e)) ||
            !(hole_pipeline_ = render_pipeline(@"surface_vertex", @"hole_fragment", hdr, d32, 4, false, &e)) ||
            !(fading_pipeline_ = render_pipeline(@"surface_vertex", @"fading_fragment", hdr, d32, 4, false, &e)) ||
            !(sky_pipeline_ = render_pipeline(@"sky_vertex", @"sky_fragment", hdr, d32, 4, false, &e)) ||
            !(final_pipeline_ = render_pipeline(@"final_vertex", @"final_fragment", output_, none, 1, false, &e)) ||
            !(picture_pipeline_ = render_pipeline(@"final_vertex", @"picture_fragment", output_, none, 1, false, &e)))
            return fail(error, @"Could not build a drawing pipeline", e);

        MTLTileRenderPipelineDescriptor* tile = [MTLTileRenderPipelineDescriptor new];
        tile.label = @"resolve_tile";
        tile.tileFunction = [library_ newFunctionWithName:@"resolve_tile"];
        tile.rasterSampleCount = 4;
        tile.colorAttachments[0].pixelFormat = hdr;
        tile.threadgroupSizeMatchesTileSize = YES;
        resolve_pipeline_ = [device_ newRenderPipelineStateWithTileDescriptor:tile options:0 reflection:nil error:&e];
        if (!resolve_pipeline_) return fail(error, @"Could not build the tile pipeline", e);

        for (NSString* name in @[ @"occlusion", @"occlusion_smooth", @"air_light", @"air_gather", @"bloom_shrink", @"bloom_grow",
                                  @"bake_points", @"bake_finish", @"bake_brightness", @"bake_brightness_map", @"bake_reflection", @"blur_reflection", @"blend_volume", @"blend_cube", @"bend", @"picture_behind" ]) {
            id<MTLComputePipelineState> p = [device_ newComputePipelineStateWithFunction:[library_ newFunctionWithName:name] error:&e];
            if (!p) return fail(error, [@"Could not build " stringByAppendingString:name], e);
            compute_[name.UTF8String] = p;
        }

        MTLDepthStencilDescriptor* d = [MTLDepthStencilDescriptor new];
        d.depthCompareFunction = MTLCompareFunctionLess;
        d.depthWriteEnabled = YES;
        shadow_depth_ = [device_ newDepthStencilStateWithDescriptor:d];
        d.depthCompareFunction = MTLCompareFunctionAlways;
        any_depth_ = [device_ newDepthStencilStateWithDescriptor:d];
        d.depthCompareFunction = MTLCompareFunctionGreater;  // 1 is near and 0 is far.
        solid_depth_ = [device_ newDepthStencilStateWithDescriptor:d];
        d.depthCompareFunction = MTLCompareFunctionGreaterEqual;
        d.depthWriteEnabled = NO;
        clear_depth_ = [device_ newDepthStencilStateWithDescriptor:d];
        return true;
    }

    template <typename T>
    id<MTLBuffer> buffer_of(const std::vector<T>& v) {
        if (v.empty()) return [device_ newBufferWithLength:16 options:MTLResourceStorageModeShared];
        return [device_ newBufferWithBytes:v.data() length:v.size() * sizeof(T) options:MTLResourceStorageModeShared];
    }

    void make_buffers(const Scene& scene) {
        vertices_ = buffer_of(scene.vertices);
        indices_ = buffer_of(scene.indices);
        shown_materials_ = scene.materials;
        materials_ = buffer_of(shown_materials_);
        std::vector<GpuLight> lights = scene.lights;
        if (lights.empty()) lights.push_back({});
        lights_ = buffer_of(lights);
        std::vector<GpuMesh> meshes;
        for (const Mesh& m : scene.meshes) meshes.push_back(m.gpu);
        meshes_ = buffer_of(meshes);
        influences_ = buffer_of(scene.influences);
        morphs_ = buffer_of(scene.morphs);

        std::vector<GpuInstance> instances(scene.instances.size());
        spheres_.resize(scene.instances.size());
        for (size_t i = 0; i < instances.size(); ++i) {
            spheres_[i] = sphere_of(scene, scene.instances[i]);
            instances[i] = gpu_instance(scene, scene.instances[i]);
        }
        still_ = scene.still_count();
        arrange(scene);
        for (PerFrame& p : frames_) {
            p.frame = [device_ newBufferWithLength:sizeof(GpuFrame) options:MTLResourceStorageModeShared];
            p.instances = buffer_of(instances);
            p.bones = [device_ newBufferWithLength:std::max<size_t>(1, scene.bones.size()) * sizeof(float4x4) options:MTLResourceStorageModeShared];
            p.bent = [device_ newBufferWithLength:std::max<size_t>(1, scene.bent_vertices) * sizeof(GpuVertex) options:MTLResourceStorageModePrivate];
            p.visible = [device_ newBufferWithLength:std::max<size_t>(16, instances.size() * kViews * 4) options:MTLResourceStorageModeShared];
        }
    }

    static GpuInstance gpu_instance(const Scene& scene, const Instance& s) {
        const uint32_t struck = uint32_t(clamp(s.struck, 0.f, 1.f) * 255 + 0.5f);
        return {s.transform, s.mesh, s.material, lamps_reaching(scene, s),
                (s.hunter ? PH_HUNTER : 0u) | (s.in_hand ? PH_IN_HAND : 0u) | (s.grass ? PH_GRASS : 0u) | (s.cloth ? PH_CLOTH : 0u) | struck << PH_STRUCK_SHIFT};
    }

    // Objects that share a shape sit together, so they can be drawn in one go.
    void arrange(const Scene& scene) {
        arranged_ = scene.rearranged;
        order_.clear(), still_order_.clear(), moving_order_.clear(), cloth_order_.clear();
        for (size_t i = 0; i < scene.instances.size(); ++i)
            if (scene.instances[i].shown) order_.push_back(uint32_t(i));
        std::stable_sort(order_.begin(), order_.end(), [&](uint32_t a, uint32_t b) {
            const Instance &x = scene.instances[a], &y = scene.instances[b];
            return kind_of(x) != kind_of(y) ? kind_of(x) < kind_of(y) : x.mesh < y.mesh;
        });
        for (uint32_t i : order_) (scene.instances[i].cloth ? cloth_order_ : scene.instances[i].moves ? moving_order_ : still_order_).push_back(i);
    }

    // Things drawn in the same way sit together.
    static int kind_of(const Instance& i) { return i.transparent ? 3 : i.in_hand ? 2 : i.cutout ? 1 : 0; }

    // A list of pictures that any surface can pick from.
    void list_images() {
        std::vector<MTLResourceID> list;
        for (id<MTLTexture> t : images_) list.push_back(t.gpuResourceID);
        pictures_ = buffer_of(list);
    }

    // Gets every picture, small or in full.
    bool load_images(const Scene& scene, NSURL* packed, std::string& error) {
        list_images();
        if (scene.images.empty()) return true;
        NSError* e = nil;
        const PictureLoader pictures(device_, packed);
        MTLResidencySetDescriptor* d = [MTLResidencySetDescriptor new];
        d.label = @"Pictures";
        d.initialCapacity = scene.images.size();
        resident_ = [device_ newResidencySetWithDescriptor:d error:&e];
        if (!resident_ && !PH_RAYS_BY_HAND) return fail(error, @"Could not keep the pictures in memory", e);
        if (!wanted_.start(device_, painter_, pictures, scene, images_, &e)) return fail(error, @"Could not get the pictures", e);
        for (id<MTLTexture> t : images_) [resident_ addAllocation:t];
        [resident_ commit];
        if (resident_) [queue_ addResidencySet:resident_];
        list_images();
        return true;
    }

    // Shows the pictures that came since the last frame. New lists are made instead of changing the old ones,
    // which the frames on their way still read. The old pictures stay for as long as those need them.
    void change_pictures(const Scene& scene) {
        ++drawn_;
        const auto gone = std::find_if(replaced_.begin(), replaced_.end(), [&](const auto& r) { return drawn_ - r.first < uint64_t(kFramesInFlight); });
        for (auto r = replaced_.begin(); r != gone; ++r) [resident_ removeAllocation:r->second];
        const bool fewer = gone != replaced_.begin();
        replaced_.erase(replaced_.begin(), gone);

        const SceneImages::Change change = wanted_.update(scene, images_, shown_materials_);
        for (id<MTLTexture> t : change.added) [resident_ addAllocation:t];
        for (id<MTLTexture> t : change.removed) replaced_.push_back({drawn_, t});
        if (change.shows) {
            list_images();
            materials_ = buffer_of(shown_materials_);
        }
        if (fewer || !change.added.empty()) [resident_ commit];
    }

    static float4 sphere_of(const Scene& scene, const Instance& i) {
        const Mesh& m = scene.meshes[i.mesh];
        return float4((i.transform * float4(m.centre, 1)).xyz(), m.radius * max(length(i.transform.c[0].xyz()), max(length(i.transform.c[1].xyz()), length(i.transform.c[2].xyz()))));
    }

    void make_fixed_textures(const Scene& scene) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatDepth32Float width:kShadowSize height:kShadowSize mipmapped:NO];
        d.textureType = MTLTextureType2DArray;
        d.arrayLength = PH_CASCADES;
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        shadow_ = [device_ newTextureWithDescriptor:d];
        kept_shadow_ = [device_ newTextureWithDescriptor:d];
        for (auto& a : air_) a = volume(MTLPixelFormatRGBA16Float, 160, 96, 64);
        air_total_ = volume(MTLPixelFormatRGBA16Float, 160, 96, 64);
        float3 e = scene.bounds.hi - scene.bounds.lo;
        NSUInteger w = NSUInteger(e.x / scene.light_spacing) + 1, h = NSUInteger(e.y / scene.light_spacing) + 1, z = NSUInteger(e.z / scene.light_spacing) + 1;
        d = [MTLTextureDescriptor textureCubeDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float size:kReflectionSize mipmapped:YES];
        d.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        d.storageMode = MTLStorageModePrivate;
        d.mipmapLevelCount = kReflectionLevels;
        auto make = [&](StoredLight& light) {
            for (auto& b : light.bounce) b = volume(MTLPixelFormatRGBA16Float, w, h, z);
            light.reflection = [device_ newTextureWithDescriptor:d];
        };
        for (StoredLight& light : stored_) make(light);
        make(blended_);
    }

    void make_timers() {
        if (![device_ supportsCounterSampling:MTLCounterSamplingPointAtStageBoundary]) return;
        id<MTLCounterSet> set = nil;
        for (id<MTLCounterSet> s in device_.counterSets)
            if ([s.name isEqualToString:MTLCommonCounterSetTimestamp]) set = s;
        if (!set) return;
        for (PerFrame& p : frames_) {
            MTLCounterSampleBufferDescriptor* d = [MTLCounterSampleBufferDescriptor new];
            d.counterSet = set;
            d.storageMode = MTLStorageModeShared;
            d.sampleCount = kTimedPasses * kSamplesPerPass;
            p.samples = [device_ newCounterSampleBufferWithDescriptor:d error:nil];
        }
        // Work out how long one GPU clock tick is.
        MTLTimestamp c0, g0, c1, g1;
        [device_ sampleTimestamps:&c0 gpuTimestamp:&g0];
        [NSThread sleepForTimeInterval:0.02];
        [device_ sampleTimestamps:&c1 gpuTimestamp:&g1];
        if (g1 > g0) tick_ms_ = double(c1 - c0) / double(g1 - g0) * 1e-6;
    }

    // Takes the tracing shaders that need no hardware for it. Only builds with PH_RAY_TRACING off have them.
    bool trace_by_hand(NSURL* resources, std::string& error) {
        NSError* e = nil;
        id<MTLLibrary> library = [device_ newLibraryWithURL:[resources URLByAppendingPathComponent:@"bake-by-hand.metallib"] error:&e];
        for (NSString* name in @[ @"bake_points", @"bake_reflection" ]) {
            id<MTLComputePipelineState> p = library ? [device_ newComputePipelineStateWithFunction:[library newFunctionWithName:name] error:&e] : nil;
            if (!p) return fail(error, @"Could not prepare the light", e);
            compute_[name.UTF8String] = p;
        }
        return true;
    }

    // --- Bounced light, worked out once ---
    void bake(const Scene& scene, const std::array<GpuFrame, kPhaseCount>& frames) {
        if (PH_RAYS_BY_HAND) {
            tree_ = buffer_of(make_ray_tree(still_triangles(scene)));
            for (int i = 0; i < kPhaseCount; ++i) bake_phase(scene, frames[size_t(i)], nil, nil, stored_[i]);
            tree_ = nil;
            return;
        }
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        id<MTLAccelerationStructureCommandEncoder> build = [commands accelerationStructureCommandEncoder];
        std::map<uint32_t, uint32_t> slot_of;
        NSMutableArray<id<MTLAccelerationStructure>>* shapes = [NSMutableArray array];
        for (size_t i = 0; i < still_; ++i) {
            uint32_t mesh = scene.instances[i].mesh;
            if (slot_of.count(mesh)) continue;
            const GpuMesh& m = scene.meshes[mesh].gpu;
            MTLAccelerationStructureTriangleGeometryDescriptor* g = [MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
            g.vertexBuffer = vertices_;
            g.vertexBufferOffset = m.base_vertex * sizeof(GpuVertex);
            g.vertexStride = sizeof(GpuVertex);
            g.vertexFormat = MTLAttributeFormatFloat3;
            g.indexBuffer = indices_;
            g.indexBufferOffset = m.first_index * 4;
            g.indexType = MTLIndexTypeUInt32;
            g.triangleCount = m.index_count / 3;
            MTLPrimitiveAccelerationStructureDescriptor* d = [MTLPrimitiveAccelerationStructureDescriptor descriptor];
            d.geometryDescriptors = @[ g ];
            slot_of[mesh] = uint32_t(shapes.count);
            [shapes addObject:build_structure(build, d)];
        }
        id<MTLBuffer> list = [device_ newBufferWithLength:std::max<size_t>(1, still_) * sizeof(MTLAccelerationStructureInstanceDescriptor) options:MTLResourceStorageModeShared];
        auto* out = static_cast<MTLAccelerationStructureInstanceDescriptor*>(list.contents);
        for (size_t i = 0; i < still_; ++i) {
            const Instance& s = scene.instances[i];
            MTLAccelerationStructureInstanceDescriptor d = {};
            for (int c = 0; c < 4; ++c) d.transformationMatrix.columns[c] = MTLPackedFloat3Make(s.transform.c[c].x, s.transform.c[c].y, s.transform.c[c].z);
            d.options = MTLAccelerationStructureInstanceOptionOpaque;
            d.mask = s.transparent ? 0 : 0xFF;
            d.accelerationStructureIndex = slot_of[s.mesh];
            out[i] = d;
        }
        MTLInstanceAccelerationStructureDescriptor* d = [MTLInstanceAccelerationStructureDescriptor descriptor];
        d.instancedAccelerationStructures = shapes;
        d.instanceCount = still_;
        d.instanceDescriptorBuffer = list;
        id<MTLAccelerationStructure> world = build_structure(build, d);
        [build endEncoding];
        [commands commit];
        for (int i = 0; i < kPhaseCount; ++i) bake_phase(scene, frames[size_t(i)], world, shapes, stored_[i]);
    }

    void bake_phase(const Scene& scene, const GpuFrame& f, id<MTLAccelerationStructure> world, NSArray<id<MTLAccelerationStructure>>* shapes, StoredLight& light) {
        id<MTLCommandBuffer> commands;
        id<MTLTexture> __strong* bounce = light.bounce;
        id<MTLTexture> reflection = light.reflection;
        id<MTLBuffer> frame = [device_ newBufferWithBytes:&f length:sizeof f options:MTLResourceStorageModeShared];
        NSUInteger w = bounce[0].width, h = bounce[0].height, z = bounce[0].depth;
        id<MTLTexture> sums[4];
        for (auto& s : sums) s = volume(MTLPixelFormatRGBA32Float, w, h, z);

        auto bind_world = [&](id<MTLComputeCommandEncoder> enc, const BakePass& pass) {
            [enc setBuffer:frame offset:0 atIndex:0];
            [enc setBytes:&pass length:sizeof pass atIndex:1];
            if (tree_) [enc setBuffer:tree_ offset:0 atIndex:2];
            else [enc setAccelerationStructure:world atBufferIndex:2];
            [enc setBuffer:vertices_ offset:0 atIndex:3];
            [enc setBuffer:indices_ offset:0 atIndex:4];
            [enc setBuffer:frames_[0].instances offset:0 atIndex:5];
            [enc setBuffer:meshes_ offset:0 atIndex:6];
            [enc setBuffer:materials_ offset:0 atIndex:7];
            [enc setBuffer:lights_ offset:0 atIndex:8];
            [enc setBuffer:pictures_ offset:0 atIndex:9];
            for (id<MTLAccelerationStructure> s in shapes) [enc useResource:s usage:MTLResourceUsageRead];
            if (!resident_ && !images_.empty()) [enc useResources:images_.data() count:images_.size() usage:MTLResourceUsageRead];
            for (NSUInteger i = 0; i < 3; ++i) [enc setTexture:bounce[i] atIndex:i];
        };
        for (uint32_t step = 0; step < kBakeBounces; ++step) {
            for (uint32_t batch = 0; batch < kBakeBatches; ++batch) {
                commands = [queue_ commandBuffer];
                id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
                bind_world(enc, {batch, kBakeRays, step * kBakeBatches + batch, 0});
                for (NSUInteger i = 0; i < 4; ++i) [enc setTexture:sums[i] atIndex:3 + i];
                dispatch(enc, "bake_points", MTLSizeMake(w, h, z));
                [enc endEncoding];
                [commands commit];
            }
            commands = [queue_ commandBuffer];
            id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
            for (NSUInteger i = 0; i < 4; ++i) [enc setTexture:sums[i] atIndex:i];
            for (NSUInteger i = 0; i < 3; ++i) [enc setTexture:bounce[i] atIndex:4 + i];
            dispatch(enc, "bake_finish", MTLSizeMake(w, h, z));
            [enc endEncoding];
            [commands commit];
        }

        MTLTextureDescriptor* cube = [MTLTextureDescriptor textureCubeDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float size:kReflectionSize mipmapped:YES];
        cube.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        cube.storageMode = MTLStorageModePrivate;
        id<MTLTexture> sharp = [device_ newTextureWithDescriptor:cube];
        commands = [queue_ commandBuffer];
        id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
        bind_world(enc, {0, 8, 0, 0});
        [enc setTexture:sharp atIndex:3];
        dispatch(enc, "bake_reflection", MTLSizeMake(kReflectionSize, kReflectionSize, 6));
        [enc endEncoding];
        id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
        [blit generateMipmapsForTexture:sharp];
        [blit endEncoding];
        enc = [commands computeCommandEncoder];
        for (uint32_t level = 0; level < kReflectionLevels; ++level) {
            BakePass pass = {0, 0, 0, level};
            NSUInteger size = kReflectionSize >> level;
            [enc setTexture:sharp atIndex:0];
            [enc setTexture:[reflection newTextureViewWithPixelFormat:reflection.pixelFormat textureType:MTLTextureTypeCube levels:NSMakeRange(level, 1) slices:NSMakeRange(0, 6)] atIndex:1];
            [enc setBytes:&pass length:sizeof pass atIndex:0];
            dispatch(enc, "blur_reflection", MTLSizeMake(size, size, 6));
        }
        id<MTLBuffer> brightness = [device_ newBufferWithLength:16 options:MTLResourceStorageModeShared];
        [enc setBuffer:frame offset:0 atIndex:0];
        [enc setBuffer:brightness offset:0 atIndex:1];
        for (NSUInteger i = 0; i < 3; ++i) [enc setTexture:bounce[i] atIndex:i];
        dispatch(enc, "bake_brightness", MTLSizeMake(1, 1, 1));
        id<MTLBuffer> map = [device_ newBufferWithLength:w * h * z * sizeof(float) options:MTLResourceStorageModeShared];
        const uint32_t size[4] = {uint32_t(w), uint32_t(h), uint32_t(z), 0};
        [enc setBytes:size length:sizeof size atIndex:0];
        [enc setBuffer:map offset:0 atIndex:1];
        dispatch(enc, "bake_brightness_map", MTLSizeMake(w, h, z));
        [enc endEncoding];
        [commands commit];
        [commands waitUntilCompleted];
        light.brightness = *static_cast<const float*>(brightness.contents);
        const float* values = static_cast<const float*>(map.contents);
        light.map = {scene.bounds.lo, scene.light_spacing, int(w), int(h), int(z), {values, values + w * h * z}};
        if (commands.error) NSLog(@"Light bake failed: %@", commands.error);
    }

    id<MTLAccelerationStructure> build_structure(id<MTLAccelerationStructureCommandEncoder> enc, MTLAccelerationStructureDescriptor* d) {
        MTLAccelerationStructureSizes sizes = [device_ accelerationStructureSizesWithDescriptor:d];
        id<MTLAccelerationStructure> s = [device_ newAccelerationStructureWithSize:sizes.accelerationStructureSize];
        id<MTLBuffer> scratch = [device_ newBufferWithLength:std::max<NSUInteger>(sizes.buildScratchBufferSize, 16) options:MTLResourceStorageModePrivate];
        [enc buildAccelerationStructure:s descriptor:d scratchBuffer:scratch scratchBufferOffset:0];
        return s;
    }

    void dispatch(id<MTLComputeCommandEncoder> enc, const char* name, MTLSize size) {
        id<MTLComputePipelineState> p = compute_.at(name);
        [enc setComputePipelineState:p];
        NSUInteger w = p.threadExecutionWidth;
        MTLSize group = size.depth > 1 ? MTLSizeMake(w / 8, 8, 1) : size.height == 1 ? MTLSizeMake(w, 1, 1) : MTLSizeMake(w, p.maxTotalThreadsPerThreadgroup / w, 1);
        [enc dispatchThreads:size threadsPerThreadgroup:group];
    }

    // --- Each frame ---
    // Uses the stored light as it is, or mixes it while the time of day is changing.
    void choose_light(id<MTLCommandBuffer> commands, const Daylight& daylight) {
        float4 amount;
        for (int i = 0; i < kPhaseCount; ++i) {
            const float w = (&amount.x)[i] = daylight.weight(Phase(i));
            if (w == 1) {
                light_ = &stored_[i];
                return;
            }
        }
        light_ = &blended_;
        blended_.brightness = 0;
        for (int i = 0; i < kPhaseCount; ++i) blended_.brightness += stored_[i].brightness * (&amount.x)[i];
        id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
        enc.label = @"Change time of day";
        [enc setBytes:&amount length:sizeof amount atIndex:0];
        for (int c = 0; c < 3; ++c) {
            for (NSUInteger i = 0; i < kPhaseCount; ++i) [enc setTexture:stored_[i].bounce[c] atIndex:i];
            id<MTLTexture> out = blended_.bounce[c];
            [enc setTexture:out atIndex:kPhaseCount];
            dispatch(enc, "blend_volume", MTLSizeMake(out.width, out.height, out.depth));
        }
        for (NSUInteger level = 0; level < kReflectionLevels; ++level) {
            auto view = [&](const StoredLight& light) {
                return [light.reflection newTextureViewWithPixelFormat:light.reflection.pixelFormat textureType:MTLTextureTypeCube levels:NSMakeRange(level, 1) slices:NSMakeRange(0, 6)];
            };
            for (NSUInteger i = 0; i < kPhaseCount; ++i) [enc setTexture:view(stored_[i]) atIndex:i];
            [enc setTexture:view(blended_) atIndex:kPhaseCount];
            dispatch(enc, "blend_cube", MTLSizeMake(kReflectionSize >> level, kReflectionSize >> level, 6));
        }
        [enc endEncoding];
    }

    void update_moving(const Scene& scene, PerFrame& mine) {
        auto* out = static_cast<GpuInstance*>(mine.instances.contents);
        if (arranged_ != scene.rearranged) arrange(scene);
        for (uint32_t i : moving_order_) {
            out[i] = gpu_instance(scene, scene.instances[i]);
            out[i].flags |= uint32_t((1 - saturate(scene.instances[i].fade)) * 255 + 0.5f) << PH_GONE_SHIFT;
            spheres_[i] = sphere_of(scene, scene.instances[i]);
        }
    }

    static MTLScissorRect area_of(const float4x4& shadow, float texel, float4 sphere) {
        const float3 q = (shadow * float4(sphere.xyz(), 1)).xyz();
        const float x = (q.x * 0.5f + 0.5f) * kShadowSize, y = (0.5f - q.y * 0.5f) * kShadowSize, r = sphere.w / texel + 2;
        const float x0 = clamp(x - r, 0.f, kShadowSize - 1.f), x1 = clamp(x + r, x0 + 1, float(kShadowSize));
        const float y0 = clamp(y - r, 0.f, kShadowSize - 1.f), y1 = clamp(y + r, y0 + 1, float(kShadowSize));
        return {NSUInteger(x0), NSUInteger(y0), NSUInteger(std::ceil(x1)) - NSUInteger(x0), NSUInteger(std::ceil(y1)) - NSUInteger(y0)};
    }

    // The lightest version of an object's shape that nobody can tell from the full one, `metres` being how far its
    // surface may be off. The same for everything that looks alike, so it never gives a disguised player away.
    static uint32_t version_of(const Scene& scene, uint32_t mesh, float scale, float metres, bool shadow) {
        for (;;) {
            const uint32_t next = shadow ? scene.meshes[mesh].shadow : scene.meshes[mesh].simpler;
            if (next == mesh || scene.meshes[next].error * scale > metres) return mesh;
            mesh = next;
        }
    }

    // Lists what each view draws. `drawn` says which still shadows to draw, and gets the same for moving ones.
    void choose_visible(const Scene& scene, const GpuFrame& f, std::array<bool, kCameraView>& drawn, PerFrame& mine, ViewDraws (&views)[kViews]) {
        auto* visible = static_cast<uint32_t*>(mine.visible.contents);
        uint32_t next = 0;
        for (int v = 0; v < kViews; ++v) {
            const bool camera = v == kCameraView, moving = !camera && v >= kMovingViews;
            const int cascade = v % PH_CASCADES;
            // Moving shadows far away are drawn every other frame, unless what is under them has changed.
            if (moving) drawn[size_t(v)] = drawn[size_t(cascade)] || cascade < 2 || (frame_number_ & 1) == uint32_t(cascade & 1);
            if (!camera && !drawn[size_t(v)]) continue;
            const float smallest = camera ? 0 : (&f.cascade_texel.x)[cascade] * 1.5f;  // Shadows thinner than this do not show.
            const float3 eye = f.camera_near.xyz();
            // Things in the player's hands are drawn with a view of their own. The size of a pixel is that one metre away.
            const float4x4& held = f.hand_view_projection;
            const float pixel = 2 / (f.projection.c[1].y * f.screen.y), held_pixel = 2 / (length(float3(held.c[0].y, held.c[1].y, held.c[2].y)) * f.screen.y);
            const Culler held_culler = Culler::for_camera(held);
            Culler culler = camera ? Culler::for_camera(f.view_projection) : Culler::for_shadow(f.shadow_matrix[cascade]);
            uint32_t shape = 0;
            int kind = 0;
            // Lists the objects picked so far, which all have the same shape, one version of it at a time.
            auto list_picked = [&] {
                std::vector<DrawCall>* lists[] = {&views[v].solid, &views[v].holes, &views[v].hand, &views[v].clear, &views[v].fading, &views[v].fading_holes};
                std::vector<DrawCall>& list = *lists[kind];
                std::stable_sort(picked_.begin(), picked_.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
                for (size_t p = 0; p < picked_.size(); ++p) {
                    const auto [mesh, instance] = picked_[p];
                    if (p == 0 || scene.separate_draws || mesh != picked_[p - 1].first) list.push_back({mesh, next, 0});
                    ++list.back().count;
                    visible[next++] = instance;
                    views[v].triangles += scene.meshes[mesh].gpu.index_count / 3;
                }
                picked_.clear();
            };
            const auto add = [&](uint32_t i) {
                const Instance& s = scene.instances[i];
                if (camera && s.fade <= 0) return;
                if (!camera && (s.transparent || !s.casts_shadow || spheres_[i].w < smallest)) return;
                if (!(s.in_hand ? held_culler : culler).sees(spheres_[i].xyz(), spheres_[i].w)) return;
                if (moving) views[v].area = both(views[v].area, area_of(f.shadow_matrix[cascade], (&f.cascade_texel.x)[cascade], spheres_[i]));
                int its_kind = kind_of(s);
                if (camera && s.fade < 1 && its_kind < 2) its_kind += 4;
                if (shape != s.mesh || kind != its_kind) list_picked();
                shape = s.mesh, kind = its_kind;
                const float away = max(0.f, length(spheres_[i].xyz() - eye) - spheres_[i].w), scale = spheres_[i].w / max(scene.meshes[s.mesh].radius, 1e-6f);
                const float unseen = camera ? away * (s.in_hand ? held_pixel : pixel) * kUnseen : (&f.cascade_texel.x)[cascade];
                picked_.push_back({version_of(scene, s.mesh, scale, scene.full_shapes ? -1 : unseen, !camera), i});
            };
            if (camera) {
                for (uint32_t i : order_) add(i);
            } else {
                for (uint32_t i : moving ? cloth_order_ : still_order_) add(i);  // Cloth is never at rest.
                // A kept map also has everything that is at rest. The rest is added to it each frame.
                for (uint32_t i : moving_order_)
                    if (resting_.kept(i, cascade) != moving) add(i);
            }
            list_picked();
        }
        scene_meshes_ = &scene.meshes;
    }

    // Works out this frame's shape for everything that bends and is about to be drawn.
    void run_bend(id<MTLCommandBuffer> commands, const Scene& scene, const ViewDraws (&views)[kViews], PerFrame& mine) {
        if (scene.bends.empty()) return;
        memcpy(mine.bones.contents, scene.bones.data(), scene.bones.size() * sizeof(float4x4));
        std::vector<bool> needed(scene.bends.size());
        for (const ViewDraws& view : views)
            for (const auto* list : {&view.solid, &view.holes, &view.hand, &view.clear, &view.fading, &view.fading_holes})
                for (const DrawCall& c : *list)
                    if (scene.meshes[c.mesh].bend >= 0) needed[size_t(scene.meshes[c.mesh].bend)] = true;
        id<MTLComputeCommandEncoder> enc = compute_pass(commands, mine, kPassBend);
        [enc setBuffer:vertices_ offset:0 atIndex:0];
        [enc setBuffer:influences_ offset:0 atIndex:1];
        [enc setBuffer:morphs_ offset:0 atIndex:2];
        [enc setBuffer:mine.bones offset:0 atIndex:3];
        [enc setBuffer:mine.bent offset:0 atIndex:5];
        for (size_t i = 0; i < scene.bends.size(); ++i) {
            if (!needed[i]) continue;
            [enc setBytes:&scene.bends[i] length:sizeof(GpuBend) atIndex:4];
            dispatch(enc, "bend", MTLSizeMake(scene.bends[i].vertex_count, 1, 1));
        }
        [enc endEncoding];
    }

    void issue(id<MTLRenderCommandEncoder> enc, const std::vector<DrawCall>& calls, PerFrame& mine) {
        bool bent = false;
        for (const DrawCall& c : calls) {
            const GpuMesh& m = (*scene_meshes_)[c.mesh].gpu;
            if (bent != ((*scene_meshes_)[c.mesh].bend >= 0)) {
                bent = !bent;
                [enc setVertexBuffer:bent ? mine.bent : vertices_ offset:0 atIndex:0];
            }
            [enc drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:m.index_count indexType:MTLIndexTypeUInt32 indexBuffer:indices_
                     indexBufferOffset:m.first_index * 4 instanceCount:c.count baseVertex:NSInteger(m.base_vertex) baseInstance:c.first];
        }
        if (bent) [enc setVertexBuffer:vertices_ offset:0 atIndex:0];
    }

    void time_pass(MTLRenderPassDescriptor* d, PerFrame& mine, NSUInteger index) {
        if (!mine.samples) return;
        d.sampleBufferAttachments[0].sampleBuffer = mine.samples;
        d.sampleBufferAttachments[0].startOfVertexSampleIndex = index * kSamplesPerPass;
        d.sampleBufferAttachments[0].endOfVertexSampleIndex = index * kSamplesPerPass + 1;
        d.sampleBufferAttachments[0].startOfFragmentSampleIndex = index * kSamplesPerPass + 2;
        d.sampleBufferAttachments[0].endOfFragmentSampleIndex = index * kSamplesPerPass + 3;
    }
    id<MTLComputeCommandEncoder> compute_pass(id<MTLCommandBuffer> commands, PerFrame& mine, Pass pass) {
        MTLComputePassDescriptor* d = [MTLComputePassDescriptor computePassDescriptor];
        if (mine.samples) {
            NSUInteger index = kCameraView - 1 + NSUInteger(pass);
            d.sampleBufferAttachments[0].sampleBuffer = mine.samples;
            d.sampleBufferAttachments[0].startOfEncoderSampleIndex = index * kSamplesPerPass;
            d.sampleBufferAttachments[0].endOfEncoderSampleIndex = index * kSamplesPerPass + 1;
        }
        id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoderWithDescriptor:d];
        enc.label = @(kPassNames[pass]);
        return enc;
    }
    static bool is_drawing(int pass) { return pass == kPassDepth || pass == kPassMain || pass == kPassFinal; }

    static void read_timers(id<MTLCounterSampleBuffer> samples, double tick_ms, bool bends, const std::array<bool, kCameraView>& drawn, FrameTiming& t) {
        if (!samples) return;
        NSData* data = [samples resolveCounterRange:NSMakeRange(0, kTimedPasses * kSamplesPerPass)];
        if (data.length < kTimedPasses * kSamplesPerPass * sizeof(MTLCounterResultTimestamp)) return;
        auto* s = static_cast<const MTLCounterResultTimestamp*>(data.bytes);
        auto span = [&](NSUInteger a) {
            uint64_t from = s[a].timestamp, to = s[a + 1].timestamp;
            return from == MTLCounterErrorValue || to == MTLCounterErrorValue || to < from ? 0.0 : double(to - from) * tick_ms;
        };
        for (NSUInteger i = 0; i < kCameraView; ++i)
            if (drawn[i]) t.pass_ms[kPassShadows] += span(i * kSamplesPerPass) + span(i * kSamplesPerPass + 2);
        for (int p = kPassDepth; p < kPassCount; ++p) {
            if (p == kPassBend && !bends) continue;
            NSUInteger at = (kCameraView - 1 + NSUInteger(p)) * kSamplesPerPass;
            t.pass_ms[p] = span(at) + (is_drawing(p) ? span(at + 2) : 0);
        }
    }

    void bind_geometry(id<MTLRenderCommandEncoder> enc, PerFrame& mine) {
        [enc setVertexBuffer:vertices_ offset:0 atIndex:0];
        [enc setVertexBuffer:mine.instances offset:0 atIndex:1];
        [enc setVertexBuffer:mine.visible offset:0 atIndex:2];
        [enc setVertexBuffer:mine.frame offset:0 atIndex:3];
        [enc setFrontFacingWinding:MTLWindingCounterClockwise];
        [enc setCullMode:MTLCullModeBack];
    }

    void bind_pictures(id<MTLRenderCommandEncoder> enc) {
        [enc setFragmentBuffer:pictures_ offset:0 atIndex:3];
        // GitHub's virtual chip has no residency sets, so there every pass names the pictures it may read.
        if (!resident_ && !images_.empty()) [enc useResources:images_.data() count:images_.size() usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
    }

    // Still things go into maps that are kept. Each frame starts from a copy of those and adds what moves.
    void draw_shadows(id<MTLCommandBuffer> commands, const ViewDraws (&views)[kViews], std::array<bool, kCameraView>& drawn, PerFrame& mine) {
        for (int i = 0; i < PH_CASCADES; ++i)
            if (drawn[size_t(i)]) draw_shadow(commands, i, views[i], mine, {0, 0, kShadowSize, kShadowSize});
        for (int i = 0; i < PH_CASCADES; ++i) {
            const size_t v = size_t(kMovingViews + i);
            const bool something = !views[v].solid.empty() || !views[v].holes.empty();
            const MTLScissorRect now = views[v].area, before = had_area_[i];
            // With nothing moving in it now or last time, the map is already right.
            const bool stale = drawn[v] && (drawn[size_t(i)] || something || had_moving_[i]);
            if (drawn[v]) {
                had_moving_[i] = something;
                had_area_[i] = now;
            }
            drawn[v] = stale;
            const bool all = drawn[size_t(i)];
            if (stale) draw_shadow(commands, int(v), views[v], mine, all ? MTLScissorRect{0, 0, kShadowSize, kShadowSize} : both(now, before));
        }
    }

    static MTLScissorRect both(MTLScissorRect a, MTLScissorRect b) {
        if (!a.width) return b;
        if (!b.width) return a;
        const NSUInteger x = std::min(a.x, b.x), y = std::min(a.y, b.y);
        return {x, y, std::max(a.x + a.width, b.x + b.width) - x, std::max(a.y + a.height, b.y + b.height) - y};
    }

    // `area` is the part of the map to draw. The rest keeps what it had.
    void draw_shadow(id<MTLCommandBuffer> commands, int view, const ViewDraws& draws, PerFrame& mine, MTLScissorRect area) {
        const bool moving = view >= kMovingViews;
        const int cascade = view % PH_CASCADES;
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.depthAttachment.texture = moving ? shadow_ : kept_shadow_;
        d.depthAttachment.slice = NSUInteger(cascade);
        d.depthAttachment.loadAction = moving ? MTLLoadActionLoad : MTLLoadActionClear;
        d.depthAttachment.clearDepth = 1;
        d.depthAttachment.storeAction = MTLStoreActionStore;
        time_pass(d, mine, NSUInteger(view));
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:d];
        enc.label = moving ? @"Moving shadows" : @"Still shadows";
        if (moving) {
            [enc setScissorRect:area];
            [enc setRenderPipelineState:kept_shadow_pipeline_];
            [enc setDepthStencilState:any_depth_];
            [enc setFragmentTexture:kept_shadow_ atIndex:0];
            const uint32_t slice = uint32_t(cascade);
            [enc setFragmentBytes:&slice length:sizeof slice atIndex:0];
            [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
        }
        [enc setRenderPipelineState:shadow_pipeline_];
        [enc setDepthStencilState:shadow_depth_];
        [enc setDepthClipMode:MTLDepthClipModeClamp];
        bind_geometry(enc, mine);
        [enc setVertexBuffer:mine.frame offset:offsetof(GpuFrame, shadow_matrix) + sizeof(float4x4) * size_t(cascade) atIndex:3];
        [enc setVertexBuffer:mine.frame offset:0 atIndex:4];
        issue(enc, draws.solid, mine);
        issue_holes(enc, hole_shadow_pipeline_, draws, mine);
        [enc endEncoding];
    }

    // Hair and other things with holes, which are seen from both sides. In the camera's own passes also whatever is
    // fading out of the picture or back, which has holes for as long as that takes.
    void issue_holes(id<MTLRenderCommandEncoder> enc, id<MTLRenderPipelineState> pipeline, const ViewDraws& draws, PerFrame& mine) {
        if (draws.holes.empty() && draws.fading.empty() && draws.fading_holes.empty()) return;
        [enc setFragmentBuffer:materials_ offset:0 atIndex:0];
        bind_pictures(enc);
        const bool main = pipeline == hole_pipeline_;
        if (!draws.fading.empty()) {
            [enc setRenderPipelineState:main ? fading_pipeline_ : depth_pipeline_];
            issue(enc, draws.fading, mine);
        }
        [enc setCullMode:MTLCullModeNone];
        [enc setRenderPipelineState:pipeline];
        issue(enc, draws.holes, mine);
        if (main) [enc setRenderPipelineState:fading_pipeline_];
        issue(enc, draws.fading_holes, mine);
        [enc setCullMode:MTLCullModeBack];
    }

    void draw_depth(id<MTLCommandBuffer> commands, const ViewDraws& draws, PerFrame& mine) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = half_normal_;
        d.colorAttachments[0].loadAction = MTLLoadActionClear;
        d.colorAttachments[0].storeAction = MTLStoreActionStore;
        d.depthAttachment.texture = half_depth_;
        d.depthAttachment.loadAction = MTLLoadActionClear;
        d.depthAttachment.clearDepth = 0;
        d.depthAttachment.storeAction = MTLStoreActionStore;
        time_pass(d, mine, kCameraView - 1 + kPassDepth);
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:d];
        enc.label = @"Depth and normals";
        [enc setRenderPipelineState:depth_pipeline_];
        [enc setDepthStencilState:solid_depth_];
        bind_geometry(enc, mine);
        issue(enc, draws.solid, mine);
        issue_holes(enc, hole_depth_pipeline_, draws, mine);
        [enc endEncoding];
    }

    void run_occlusion(id<MTLCommandBuffer> commands, PerFrame& mine) {
        id<MTLComputeCommandEncoder> enc = compute_pass(commands, mine, kPassOcclusion);
        MTLSize size = MTLSizeMake(occlusion_.width, occlusion_.height, 1);
        [enc setBuffer:mine.frame offset:0 atIndex:0];
        [enc setTexture:half_depth_ atIndex:0];
        [enc setTexture:half_normal_ atIndex:1];
        [enc setTexture:occlusion_raw_ atIndex:2];
        dispatch(enc, "occlusion", size);
        [enc setTexture:occlusion_raw_ atIndex:0];
        [enc setTexture:occlusion_ atIndex:1];
        dispatch(enc, "occlusion_smooth", size);
        [enc endEncoding];
    }

    void run_air(id<MTLCommandBuffer> commands, PerFrame& mine) {
        id<MTLComputeCommandEncoder> enc = compute_pass(commands, mine, kPassAir);
        id<MTLTexture> now = air_[frame_number_ & 1], before = air_[(frame_number_ + 1) & 1];
        [enc setBuffer:mine.frame offset:0 atIndex:0];
        [enc setTexture:now atIndex:0];
        [enc setTexture:before atIndex:1];
        [enc setTexture:shadow_ atIndex:2];
        for (NSUInteger i = 0; i < 3; ++i) [enc setTexture:light_->bounce[i] atIndex:3 + i];
        dispatch(enc, "air_light", MTLSizeMake(now.width, now.height, now.depth));
        [enc setTexture:now atIndex:0];
        [enc setTexture:air_total_ atIndex:1];
        dispatch(enc, "air_gather", MTLSizeMake(now.width, now.height, 1));
        [enc endEncoding];
    }

    EffectsRenderer::Light light_for_effects(const PerFrame& mine) const {
        return {mine.frame, lights_, shadow_, air_total_, {light_->bounce[0], light_->bounce[1], light_->bounce[2]}, half_depth_};
    }

    void draw_main(id<MTLCommandBuffer> commands, const ViewDraws& draws, PerFrame& mine, uint32_t slot) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = colour4_;
        d.colorAttachments[0].loadAction = MTLLoadActionClear;
        d.colorAttachments[0].storeAction = MTLStoreActionDontCare;  // The tile resolve has already saved it.
        d.depthAttachment.texture = depth4_;
        d.depthAttachment.loadAction = MTLLoadActionClear;
        d.depthAttachment.clearDepth = 0;
        d.depthAttachment.storeAction = MTLStoreActionDontCare;
        time_pass(d, mine, kCameraView - 1 + kPassMain);
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:d];
        enc.label = @"Main pass";
        [enc setDepthStencilState:solid_depth_];
        effects_.draw_wall(enc, slot, light_for_effects(mine));
        bind_geometry(enc, mine);
        [enc setFragmentBuffer:materials_ offset:0 atIndex:0];
        [enc setFragmentBuffer:lights_ offset:0 atIndex:1];
        [enc setFragmentBuffer:mine.frame offset:0 atIndex:2];
        bind_pictures(enc);
        [enc setFragmentTexture:shadow_ atIndex:0];
        [enc setFragmentTexture:occlusion_ atIndex:1];
        [enc setFragmentTexture:air_total_ atIndex:2];
        for (NSUInteger i = 0; i < 3; ++i) [enc setFragmentTexture:light_->bounce[i] atIndex:3 + i];
        [enc setFragmentTexture:light_->reflection atIndex:6];
        // The player's own hands come first, because they hide what is behind them.
        [enc setCullMode:MTLCullModeNone];
        [enc setRenderPipelineState:hand_pipeline_];
        issue(enc, draws.hand, mine);
        [enc setCullMode:MTLCullModeBack];
        [enc setRenderPipelineState:surface_pipeline_];
        issue(enc, draws.solid, mine);
        issue_holes(enc, hole_pipeline_, draws, mine);
        [enc setCullMode:MTLCullModeNone];
        [enc setRenderPipelineState:sky_pipeline_];
        [enc setDepthStencilState:clear_depth_];
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
        if (!draws.clear.empty()) {
            [enc setCullMode:MTLCullModeBack];
            [enc setRenderPipelineState:glass_pipeline_];
            issue(enc, draws.clear, mine);
        }
        effects_.draw(enc, slot, light_for_effects(mine));
        [enc setRenderPipelineState:resolve_pipeline_];
        [enc setTileTexture:lit_ atIndex:0];
        [enc dispatchThreadsPerTile:MTLSizeMake(enc.tileWidth, enc.tileHeight, 1)];
        [enc endEncoding];
    }

    void run_bloom(id<MTLCommandBuffer> commands, PerFrame& mine) {
        id<MTLComputeCommandEncoder> enc = compute_pass(commands, mine, kPassBloom);
        for (int i = 0; i < kBloomLevels; ++i) {
            uint32_t first = i == 0;
            [enc setTexture:i == 0 ? lit_ : bloom_levels_[i - 1] atIndex:0];
            [enc setTexture:bloom_levels_[i] atIndex:1];
            [enc setBytes:&first length:4 atIndex:0];
            dispatch(enc, "bloom_shrink", MTLSizeMake(bloom_levels_[i].width, bloom_levels_[i].height, 1));
        }
        for (int i = kBloomLevels - 1; i > 0; --i) {
            [enc setTexture:bloom_levels_[i] atIndex:0];
            [enc setTexture:bloom_levels_[i - 1] atIndex:1];
            dispatch(enc, "bloom_grow", MTLSizeMake(bloom_levels_[i - 1].width, bloom_levels_[i - 1].height, 1));
        }
        [enc endEncoding];
    }

    void draw_final(id<MTLCommandBuffer> commands, id<MTLTexture> target, PerFrame& mine, uint32_t slot, id<MTLTexture> picture = nil, float4 part = {}) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = target;
        d.colorAttachments[0].loadAction = MTLLoadActionDontCare;
        d.colorAttachments[0].storeAction = MTLStoreActionStore;
        time_pass(d, mine, kCameraView - 1 + kPassFinal);
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:d];
        enc.label = @"Tone mapping";
        if (picture) {
            [enc setRenderPipelineState:picture_pipeline_];
            [enc setFragmentBytes:&part length:sizeof part atIndex:0];
            [enc setFragmentTexture:picture atIndex:0];
        } else {
            [enc setRenderPipelineState:final_pipeline_];
            [enc setFragmentBuffer:mine.frame offset:0 atIndex:0];
            [enc setFragmentTexture:lit_ atIndex:0];
            [enc setFragmentTexture:bloom_levels_[0] atIndex:1];
        }
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
        if (overlay_) overlay_->draw(enc, bloom_, mine.frame, slot);
        [enc endEncoding];
    }

    Overlay* overlay_ = nullptr;
    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    id<MTLLibrary> library_;
    MTLPixelFormat output_ = MTLPixelFormatInvalid;
    id<MTLRenderPipelineState> shadow_pipeline_, kept_shadow_pipeline_, depth_pipeline_, surface_pipeline_, glass_pipeline_, hand_pipeline_, hole_shadow_pipeline_, hole_depth_pipeline_, hole_pipeline_, fading_pipeline_, sky_pipeline_, resolve_pipeline_, final_pipeline_, picture_pipeline_;
    id<MTLDepthStencilState> shadow_depth_, any_depth_, solid_depth_, clear_depth_;
    std::map<std::string, id<MTLComputePipelineState>> compute_;
    id<MTLBuffer> vertices_, indices_, materials_, lights_, meshes_, influences_, morphs_, pictures_;
    id<MTLTexture> shadow_, kept_shadow_, air_[2], air_total_;
    id<MTLTexture> colour4_, depth4_, lit_, half_depth_, half_normal_, occlusion_raw_, occlusion_, bloom_, bloom_levels_[kBloomLevels];
    id<MTLTexture> blurred_picture_;   // The finished picture that is in lit_ and bloom_ now, if any.
    float4 blurred_part_ = {};
    StoredLight stored_[kPhaseCount], blended_, *light_ = nullptr;
    EffectsRenderer effects_;
    std::vector<id<MTLTexture>> images_;  // One for each of the scene's.
    id<MTLResidencySet> resident_;        // Keeps those where the graphics chip can reach them.
    std::shared_ptr<FinishPainter> painter_ = std::make_shared<FinishPainter>();
    SceneImages wanted_;                  // What those should be.
    std::vector<GpuMaterial> shown_materials_;
    std::vector<std::pair<uint64_t, id<MTLTexture>>> replaced_;  // Pictures no longer shown, and since which frame.
    uint64_t drawn_ = 0;
    PerFrame frames_[kFramesInFlight];
    dispatch_semaphore_t in_flight_;
    std::vector<float4> spheres_;
    std::vector<uint32_t> order_, still_order_, moving_order_, cloth_order_;
    StillShadows still_shadows_;
    RestingShadows resting_;
    bool had_moving_[PH_CASCADES] = {};
    MTLScissorRect had_area_[PH_CASCADES] = {};  // Where moving things were last drawn in each map.
    const std::vector<Mesh>* scene_meshes_ = nullptr;
    size_t still_ = 0;
    std::vector<std::pair<uint32_t, uint32_t>> picked_;  // While listing: a mesh and the instance to draw with it.
    uint32_t arranged_ = 0;
    uint32_t width_ = 0, height_ = 0, slot_ = 0, frame_number_ = 0;
    float4x4 previous_;
    bool have_previous_ = false;
    EyeAdjustment eye_;
    float before_ = 0;  // When the last picture was drawn.
    double tick_ms_ = 1e-6, bake_seconds_ = 0;
    bool light_was_stored_ = false;
    id<MTLBuffer> tree_;  // While tracing by hand: what the rays meet.
};

}  // namespace

std::unique_ptr<Renderer> Renderer::create(id<MTLDevice> device, NSURL* shaders, const Scene& scene, MTLPixelFormat output, std::string& error) {
    auto r = std::make_unique<MetalRenderer>();
    if (!r->start(device, shaders, scene, output, error)) return nullptr;
    return r;
}

bool Renderer::shaders_fit(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error) {
    return std::make_unique<MetalRenderer>()->prepare(device, shaders, output, error);
}

}  // namespace ph
