#import "metal/renderer.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <map>

#include "metal/effects_renderer.h"
#include "metal/finish_painter.h"
#include "metal/light_file.h"
#include "metal/motion.h"
#include "metal/pictures.h"
#include "metal/scene_images.h"
#include "metal/together.h"
#include "metal/upscaling.h"
#include "render/arrange.h"
#include "render/display.h"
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
constexpr int kBloomLevels = 6;
constexpr NSUInteger kSamplesPerPass = 4;
constexpr NSUInteger kTimedPasses = kCameraView + kPassCount - 1;

constexpr float kShutter = 1 / 120.f;  // Seconds. How long the shutter is open for motion blur.
constexpr float kJump = 2;             // Metres. Whatever moves farther from one picture to the next was put there, and did not move.
constexpr float kPause = 0.25f;        // Seconds without a picture after which nothing is known about how things moved.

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
    std::vector<DrawCall> moving;  // Those of the first three that move by themselves, once more. Only if anyone asks how.
    MTLScissorRect area = {};  // For moving shadows, the part of the map they can touch.
    uint64_t triangles = 0;

    // Keeps the room, so that no frame asks for memory once the lists have been as long as they get.
    void start_over() {
        for (auto* list : {&solid, &holes, &hand, &clear, &fading, &fading_holes, &moving}) list->clear();
        area = {};
        triangles = 0;
    }
};

class MetalRenderer final : public Renderer {
public:
    // Everything that does not depend on the scene: loads the shaders and builds them into what the GPU runs.
    bool prepare(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error) {
        device_ = device;
        output_ = output;
        queue_ = [device newCommandQueue];
        in_flight_ = dispatch_semaphore_create(kFramesInFlight);
        showing_ = dispatch_semaphore_create(kFramesInFlight);
        NSError* e = nil;
        library_ = [device newLibraryWithURL:shaders error:&e];
        if (!library_) return fail(error, @"Could not load the shaders", e);
        make_depth_states();
        // The first time ever, and after an update, macOS has to turn every shader into what this chip runs. One after another
        // that takes 2.4 seconds.
        device.shouldMaximizeConcurrentCompilation = YES;
        Together all;
        add_pipelines(all);
        all.add([=, this](NSError** why) { return effects_.start(device, library_, queue_, MTLPixelFormatRG11B10Float, MTLPixelFormatDepth32Float, 4, kFramesInFlight, why); });
        all.add([=, this](NSError** why) { return painter_->start(device, library_, why); });
        all.add([=, this](NSError** why) { return motion_.start(device, library_, why); });
        if (!all.run(&e)) return fail(error, @"Could not build the shaders", e);
        use_detail();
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
        fabrics_ = load_fabrics(device, [resources URLByAppendingPathComponent:@"content/fabrics/fabrics.jpg"]);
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
        if (width == full_width_ && height == full_height_) return;
        wait_until_idle();
        full_width_ = width;
        full_height_ = height;
        make_sized_textures();
        frame_number_ = 0;
    }

    void rest() override {
        wait_until_idle();
        full_width_ = full_height_ = 0;
        canvas_ = other_canvas_ = {};
        halved_ = false;
        bloom_ = nil;
        for (auto& level : bloom_levels_) level = nil;
        effects_.let_go();
        shadow_ = kept_shadow_ = nil;
        small_ = kept_[0] = kept_[1] = between_ = blurred_picture_ = nil;
        kept_count_ = 0;
        between_next_ = enlarges_ = maker_ready_ = false;
        maker_.forget();
        motion_.drop();
        have_previous_ = false;
    }

    void set_options(const DrawOptions& options) override {
        const DrawOptions was = options_;
        options_ = options;
        options_.scale = clamp(options.scale, 0.25f, 1.f);
        if (options_ == was) return;
        if (options_.frames_between != was.frames_between) wait_until_idle();  // The interface counts its frames another way then.
        if (options_.quality != was.quality || options_.scale != was.scale) use_detail();
        // The old textures stay for as long as the frames on their way need them.
        if (full_width_ && (options_.scale != was.scale || options_.motion_blur != was.motion_blur || options_.frames_between != was.frames_between)) make_sized_textures();
    }
    bool wants_scene() const override { return !makes_frames_between() || !between_next_; }
    bool makes_frames_between() const override { return options_.frames_between && maker_ready_; }
    id<MTLTexture> motion() const override { return motion_.motion(); }

    // Everything that depends on the size of the picture. The scene can be drawn smaller than it is shown.
    void make_sized_textures() {
        const uint32_t width = std::max(16u, uint32_t(std::lround(float(full_width_) * options_.scale)));
        const uint32_t height = std::max(16u, uint32_t(std::lround(float(full_height_) * options_.scale)));
        NSUInteger hw = (width + 1) / 2, hh = (height + 1) / 2;
        effects_.resize(width, height);
        if (!shadow_) make_shadow_maps();
        canvas_ = make_canvas(width, height);
        other_canvas_ = {};
        halved_ = false;
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:hw height:hh mipmapped:YES];
        d.mipmapLevelCount = kBloomLevels;
        d.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        d.storageMode = MTLStorageModePrivate;
        bloom_ = [device_ newTextureWithDescriptor:d];
        for (int i = 0; i < kBloomLevels; ++i)
            bloom_levels_[i] = [bloom_ newTextureViewWithPixelFormat:bloom_.pixelFormat textureType:MTLTextureType2D levels:NSMakeRange(NSUInteger(i), 1) slices:NSMakeRange(0, 1)];

        // Pictures that are not drawn straight onto the screen.
        const bool smaller = width < full_width_ || height < full_height_;
        enlarges_ = smaller && upscaler_.fit(device_, width, height, full_width_, full_height_);
        maker_ready_ = options_.frames_between && enlarges_ == smaller && maker_.fit(device_, width, height, full_width_, full_height_);
        if (!maker_ready_) maker_.forget();
        if (options_.frames_between && !maker_ready_) NSLog(@"This Mac cannot make frames in between.");
        MTLTextureUsage use = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        small_ = smaller ? texture(kPictureFormat, width, height, use | (enlarges_ ? upscaler_.needs_from() : 0)) : nil;
        if (enlarges_) use |= upscaler_.needs_to();
        if (maker_ready_) use |= maker_.needs_picture();
        kept_[0] = enlarges_ || maker_ready_ ? texture(kPictureFormat, full_width_, full_height_, use) : nil;
        kept_[1] = maker_ready_ ? texture(kPictureFormat, full_width_, full_height_, use) : nil;
        between_ = maker_ready_ ? texture(kPictureFormat, full_width_, full_height_, MTLTextureUsageShaderRead | maker_.needs_result()) : nil;
        kept_count_ = 0;
        between_next_ = false;
        if (options_.motion_blur || maker_ready_) motion_.resize(width, height, options_.motion_blur, canvas_.lit.pixelFormat, maker_ready_ ? maker_.needs_depth() : 0, maker_ready_ ? maker_.needs_motion() : 0);
        else motion_.drop();
        blurred_picture_ = nil;
    }

    void draw(const Scene& scene, const CameraPose& pose, float seconds, id<MTLTexture> target, id<CAMetalDrawable> drawable,
              std::function<void(const FrameTiming&)> done) override {
        if (!makes_frames_between()) return draw_scene(scene, pose, seconds, target, drawable, std::move(done));
        if (blurred_picture_) wait_until_idle();  // The last one counted in the ordinary way.
        const bool bright = target.pixelFormat == kBrightFormat;
        if (bright != kept_bright_) kept_count_ = 0, between_next_ = false, kept_bright_ = bright;
        // The picture that was drawn last time is on time, whatever this one takes. It has until the picture after next.
        if (between_next_) return show_kept(true, target, drawable, std::move(done));
        const bool first = kept_count_ == 0;
        if (!first) show_kept(false, target, drawable, done);
        draw_scene(scene, pose, seconds, nil, nil, done);
        if (first) show_kept(false, target, drawable, std::move(done));
        between_next_ = kept_count_ >= 2;
    }

    // Without a target it keeps the picture, for frames in between.
    void draw_scene(const Scene& scene, const CameraPose& pose, float seconds, id<MTLTexture> target, id<CAMetalDrawable> drawable,
                    std::function<void(const FrameTiming&)> done) {
        dispatch_semaphore_wait(in_flight_, DISPATCH_TIME_FOREVER);
        auto started = Clock::now();
        const uint32_t slot = slot_;
        slot_ = (slot_ + 1) % kFramesInFlight;
        PerFrame& mine = frames_[slot];
        draw_halved(options_.less_when_blurred && target && overlay_ && !makes_frames_between() && overlay_->least_blur() >= 2);
        change_pictures(scene);

        GpuFrame f = make_frame(scene, scene.daylight.look(), pose, canvas_.width, canvas_.height, seconds, frame_number_, have_previous_ ? &previous_ : nullptr, detail_.shadow_points);
        const float passed = seconds - before_;
        const bool cut = !have_previous_ || passed <= 0 || passed > kPause || length(pose.position - eye_was_) > kJump;
        eye_was_ = pose.position;
        moves_ = motion_.depth() && !halved_;
        const GpuMotion motion = moves_ ? motion_since(f, passed, cut) : GpuMotion{};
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
        const float eye = eye_.adjust(around, f.open_average.w, pose.position, passed);
        f.post.x *= eye;
        f.rim_colour.w = 1 / eye;
        // A flash is as bright on the screen in a dark room as in the open, and a shot right at a wall lights it no more
        // than the sun would. Otherwise each shot indoors would fill the screen with white.
        for (GpuFlash& flash : f.flashes) flash.colour = float4(flash.colour.xyz(), flash.colour.w * 0.6f * luminance(f.sun_colour.xyz())) / eye;
        before_ = seconds;
        previous_ = f.view_projection;
        hand_previous_ = f.hand_view_projection;
        have_previous_ = true;
        memcpy(mine.frame.contents, &f, sizeof f);
        update_moving(scene, mine);
        if (moves_) remember_places(scene, mine, cut);
        effects_.update(scene, f, eye, slot);
        ViewDraws (&views)[kViews] = views_;
        for (ViewDraws& v : views) v.start_over();
        std::array<bool, kCameraView> drawn = {};
        for (int i = 0; i < PH_CASCADES; ++i) drawn[size_t(i)] = redraw >> i & 1;
        choose_visible(scene, f, drawn, mine, views);

        FrameTiming timing;
        const ViewDraws& camera = views[kCameraView];
        timing.draws = uint32_t(camera.solid.size() + camera.holes.size() + camera.hand.size() + camera.clear.size() + camera.fading.size() + camera.fading_holes.size());
        timing.triangles = camera.triangles;
        for (int i = 0; i < kCameraView; ++i) timing.shadow_triangles += views[i].triangles;

        run_bend(commands, scene, views, mine);
        mine.number = drawn_;
        draw_shadows(commands, views, drawn, mine);
        draw_depth(commands, camera, mine);
        run_occlusion(commands, mine);
        run_air(commands, mine);
        effects_.draw_smoke(commands, slot, light_for_effects(mine));
        draw_main(commands, camera, mine, slot);
        id<MTLTexture> seen = canvas_.lit;
        if (moves_) {
            motion_.find_still(commands, motion);
            if (!camera.moving.empty()) draw_moving(commands, camera, mine, slot, motion);
            if (options_.motion_blur && !cut) seen = motion_.blur(commands, canvas_.lit, mine.frame, motion);
        }
        run_bloom(commands, seen, mine);
        blurred_picture_ = nil;
        if (!target) {
            kept_newest_ = kept_newest_ ^ 1;
            ++kept_count_;
            kept_slot_ = slot, kept_seconds_ = passed, kept_cut_ = cut;
            kept_view_ = f.view, kept_projection_ = f.projection;
            keep_picture(commands, seen, mine, kept_bright_, kept_[kept_newest_]);
        } else {
            if (overlay_) overlay_->prepare(commands, slot);
            if (small_ && !halved_) {
                keep_picture(commands, seen, mine, target.pixelFormat == kBrightFormat, enlarges_ ? kept_[0] : nil);
                show_picture(commands, enlarges_ ? kept_[0] : small_, !enlarges_, target, mine, slot);
            } else {
                draw_final(commands, seen, target, mine, slot);
            }
            if (drawable) [commands presentDrawable:drawable];
        }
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

    // Shows the newest picture that was kept, or the one halfway between the last two.
    void show_kept(bool between, id<MTLTexture> target, id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) {
        dispatch_semaphore_wait(showing_, DISPATCH_TIME_FOREVER);
        const auto started = Clock::now();
        const uint32_t slot = show_slot_;
        show_slot_ = (show_slot_ + 1) % kFramesInFlight;
        between_next_ = false;
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        commands.label = between ? @"Frame in between" : @"Show a frame";
        id<MTLTexture> picture = kept_[kept_newest_];
        if (between) {
            // After a cut there is nothing in between. Then the new picture is shown twice.
            maker_.make(commands, {.before = kept_[kept_newest_ ^ 1], .after = picture, .depth = motion_.depth(), .motion = motion_.motion(), .seconds = kept_seconds_,
                                   .view = kept_view_, .projection = kept_projection_, .near_plane = kNearPlane, .fresh = kept_cut_ || kept_count_ <= 2}, between_);
            if (!kept_cut_) picture = between_;
        }
        if (overlay_) overlay_->prepare(commands, slot);
        show_picture(commands, picture, false, target, frames_[kept_slot_], slot);
        if (drawable) [commands presentDrawable:drawable];
        dispatch_semaphore_t showing = showing_;
        FrameTiming timing;
        timing.only_shown = true;
        timing.cpu_ms = ms_since(started);
        [commands addCompletedHandler:^(id<MTLCommandBuffer> c) {
            FrameTiming t = timing;
            t.gpu_ms = (c.GPUEndTime - c.GPUStartTime) * 1000;
            t.gpu_end = c.GPUEndTime;
            if (c.error) NSLog(@"A frame was not shown: %@", c.error.localizedDescription);
            dispatch_semaphore_signal(showing);
            if (done) done(t);
        }];
        [commands commit];
    }

    void draw_picture(id<MTLTexture> picture, float4 part, id<MTLTexture> target, id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) override {
        // Nothing moves, so there is nothing in between either. Those frames count in another way.
        if (kept_count_ > 0) wait_until_idle(), kept_count_ = 0, between_next_ = false;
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
            draw_halved(false);
            blurred_picture_ = picture;
            blurred_part_ = part;
            id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
            [enc setTexture:picture atIndex:0];
            [enc setTexture:canvas_.lit atIndex:1];
            [enc setBytes:&part length:sizeof part atIndex:0];
            dispatch(enc, "picture_behind", MTLSizeMake(canvas_.lit.width, canvas_.lit.height, 1));
            [enc endEncoding];
            run_bloom(commands, canvas_.lit, mine);
        }
        if (overlay_) overlay_->prepare(commands, slot);
        const bool bright = target.pixelFormat == kBrightFormat;
        id<MTLRenderCommandEncoder> enc = finish_pass(commands, target, bright, false, &mine);
        enc.label = @"A finished picture";
        [enc setRenderPipelineState:picture_pipeline_[bright]];
        [enc setFragmentBytes:&part length:sizeof part atIndex:0];
        [enc setFragmentTexture:picture atIndex:0];
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
        if (overlay_) overlay_->draw(enc, bloom_, mine.frame, slot, target.pixelFormat);
        [enc endEncoding];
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
        for (dispatch_semaphore_t all : {in_flight_, showing_}) {
            for (int i = 0; i < kFramesInFlight; ++i) dispatch_semaphore_wait(all, DISPATCH_TIME_FOREVER);
            for (int i = 0; i < kFramesInFlight; ++i) dispatch_semaphore_signal(all);
        }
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
        id<MTLBuffer> places;        // Where the moving things were in the picture before. Nil until anyone asks.
        std::vector<bool> has_bent;  // Which of the shapes that bend are in `bent`,
        uint64_t number = 0;         // and for which picture.
        id<MTLCounterSampleBuffer> samples;
    };

    // What the scene is drawn on, before it becomes the picture on the screen.
    struct Canvas {
        uint32_t width = 0, height = 0;
        id<MTLTexture> colour4, depth4, lit, half_depth, half_normal, occlusion_raw, occlusion;
    };

    Canvas make_canvas(uint32_t width, uint32_t height) {
        const NSUInteger hw = (width + 1) / 2, hh = (height + 1) / 2;
        Canvas c;
        c.width = width, c.height = height;
        c.colour4 = texture(MTLPixelFormatRG11B10Float, width, height, MTLTextureUsageRenderTarget, 4, MTLStorageModeMemoryless);
        c.depth4 = texture(MTLPixelFormatDepth32Float, width, height, MTLTextureUsageRenderTarget, 4, MTLStorageModeMemoryless);
        c.lit = texture(MTLPixelFormatRG11B10Float, width, height, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        c.half_depth = texture(MTLPixelFormatDepth32Float, hw, hh, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead);
        c.half_normal = texture(MTLPixelFormatRG16Snorm, hw, hh, MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead);
        c.occlusion_raw = texture(MTLPixelFormatRG16Float, hw, hh, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        c.occlusion = texture(MTLPixelFormatRG16Float, hw, hh, MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite);
        return c;
    }

    // Where only blurred copies of the scene show, half the width and the height is enough to make the same ones from.
    void draw_halved(bool halved) {
        if (halved == halved_) return;
        halved_ = halved;
        std::swap(canvas_, other_canvas_);  // Both stay, so that going from screen to screen costs nothing.
        if (canvas_.width == 0) canvas_ = make_canvas((other_canvas_.width + 1) / 2, (other_canvas_.height + 1) / 2);
        effects_.use_size(canvas_.width, canvas_.height);
    }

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
                                               NSUInteger samples, bool blend, NSError** e, MTLFunctionConstantValues* values = nil) {
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = fragment ?: vertex;
        d.vertexFunction = [library_ newFunctionWithName:vertex];
        if (values) d.fragmentFunction = [library_ newFunctionWithName:fragment constantValues:values error:e];
        else if (fragment) d.fragmentFunction = [library_ newFunctionWithName:fragment];
        d.colorAttachments[0].pixelFormat = colour;
        d.depthAttachmentPixelFormat = depth;
        d.rasterSampleCount = samples;
        d.alphaToCoverageEnabled = [fragment isEqualToString:@"hole_fragment"];
        if ([fragment isEqualToString:@"fading_first_fragment"]) d.colorAttachments[0].writeMask = MTLColorWriteMaskNone;
        if (blend) {
            d.colorAttachments[0].blendingEnabled = YES;
            d.colorAttachments[0].sourceRGBBlendFactor = MTLBlendFactorSourceAlpha;
            d.colorAttachments[0].destinationRGBBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
        }
        return [device_ newRenderPipelineStateWithDescriptor:d error:e];
    }

    // Each is a job of its own.
    void add_pipelines(Together& all) {
        const MTLPixelFormat none = MTLPixelFormatInvalid, d32 = MTLPixelFormatDepth32Float, hdr = MTLPixelFormatRG11B10Float;
        const auto add = [&](id<MTLRenderPipelineState> __strong& to, NSString* vertex, NSString* fragment, MTLPixelFormat colour, MTLPixelFormat depth, NSUInteger samples, bool blend) {
            all.add([=, this, &to](NSError** e) { return (to = render_pipeline(vertex, fragment, colour, depth, samples, blend, e)) != nil; });
        };
        add(shadow_pipeline_, @"shadow_vertex", nil, none, d32, 1, false);
        add(kept_shadow_pipeline_, @"final_vertex", @"kept_shadow_fragment", none, d32, 1, false);
        add(depth_pipeline_, @"depth_vertex", @"depth_fragment", MTLPixelFormatRG16Snorm, d32, 1, false);
        add(surface_pipeline_, @"surface_vertex", @"surface_fragment", hdr, d32, 4, false);
        add(glass_pipeline_, @"surface_vertex", @"glass_fragment", hdr, d32, 4, true);
        add(hand_pipeline_, @"surface_vertex", @"hand_fragment", hdr, d32, 4, false);
        add(hole_shadow_pipeline_, @"hole_shadow_vertex", @"hole_shadow_fragment", none, d32, 1, false);
        add(hole_depth_pipeline_, @"depth_vertex", @"hole_depth_fragment", MTLPixelFormatRG16Snorm, d32, 1, false);
        add(hole_pipeline_, @"surface_vertex", @"hole_fragment", hdr, d32, 4, false);
        add(fading_first_pipeline_, @"surface_vertex", @"fading_first_fragment", hdr, d32, 4, false);
        add(fading_pipeline_, @"surface_vertex", @"fading_fragment", hdr, d32, 4, false);
        add(sky_pipeline_, @"sky_vertex", @"sky_fragment", hdr, d32, 4, false);
        for (int bright = 0; bright < 2; ++bright) {
            const MTLPixelFormat screen = bright ? kBrightFormat : output_;
            const auto finish = [&](id<MTLRenderPipelineState> __strong& to, bool kept, MTLPixelFormat format) {
                all.add([=, this, &to](NSError** e) {
                    const bool is_bright = bright;
                    MTLFunctionConstantValues* values = [MTLFunctionConstantValues new];
                    [values setConstantValue:&is_bright type:MTLDataTypeBool atIndex:4];
                    [values setConstantValue:&kept type:MTLDataTypeBool atIndex:5];
                    return (to = render_pipeline(@"final_vertex", @"final_fragment", format, none, 1, false, e, values)) != nil;
                });
            };
            finish(final_pipeline_[bright], false, screen);
            finish(keep_pipeline_[bright], true, kPictureFormat);
            add(show_pipeline_[bright], @"final_vertex", @"show_fragment", screen, none, 1, false);
            add(picture_pipeline_[bright], @"final_vertex", @"picture_fragment", screen, none, 1, false);
        }
        all.add([=, this](NSError** e) {
            MTLTileRenderPipelineDescriptor* tile = [MTLTileRenderPipelineDescriptor new];
            tile.label = @"resolve_tile";
            tile.tileFunction = [library_ newFunctionWithName:@"resolve_tile"];
            tile.rasterSampleCount = 4;
            tile.colorAttachments[0].pixelFormat = hdr;
            tile.threadgroupSizeMatchesTileSize = YES;
            return (resolve_pipeline_ = [device_ newRenderPipelineStateWithTileDescriptor:tile options:0 reflection:nil error:e]) != nil;
        });

        // Its place in the list has to be there before the jobs begin, as they only fill it in.
        const auto compute = [&](const std::string& as, std::function<id<MTLFunction>(NSError**)> function) {
            id<MTLComputePipelineState> __strong& to = compute_[as];
            all.add([=, this, &to](NSError** e) {
                id<MTLFunction> f = function(e);
                return f && (to = [device_ newComputePipelineStateWithFunction:f error:e]) != nil;
            });
        };
        for (Quality q : {Quality::kBalanced, Quality::kHigh, Quality::kUltra}) {
            compute(occlusion_for(q), [this, detail = detail_for(q)](NSError** e) {
                MTLFunctionConstantValues* values = [MTLFunctionConstantValues new];
                [values setConstantValue:&detail.occlusion_slices type:MTLDataTypeInt atIndex:2];
                [values setConstantValue:&detail.occlusion_steps type:MTLDataTypeInt atIndex:3];
                return [library_ newFunctionWithName:@"occlusion" constantValues:values error:e];
            });
        }
        for (NSString* name in @[ @"occlusion_smooth", @"air_light", @"air_gather", @"bloom_shrink", @"bloom_grow",
                                  @"bake_points", @"bake_finish", @"bake_brightness", @"bake_brightness_map", @"bake_reflection", @"blur_reflection", @"blend_volume", @"blend_cube", @"bend", @"picture_behind" ])
            compute(name.UTF8String, [this, name](NSError**) { return [library_ newFunctionWithName:name]; });
    }

    void make_depth_states() {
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
        d.depthCompareFunction = MTLCompareFunctionEqual;
        same_depth_ = [device_ newDepthStencilStateWithDescriptor:d];
    }

    static const char* occlusion_for(Quality q) { return q == Quality::kBalanced ? "occlusion, balanced" : q == Quality::kUltra ? "occlusion, ultra" : "occlusion"; }

    // What the quality and the scale decide, apart from the size of the picture.
    void use_detail() {
        const Detail was = detail_;
        detail_ = detail_for(options_.quality);
        effects_.set_most_smoke(detail_.most_smoke);
        MTLSamplerDescriptor* d = [MTLSamplerDescriptor new];
        d.minFilter = d.magFilter = MTLSamplerMinMagFilterLinear;
        d.mipFilter = MTLSamplerMipFilterLinear;
        d.sAddressMode = d.tAddressMode = MTLSamplerAddressModeRepeat;
        d.maxAnisotropy = NSUInteger(detail_.slanted);
        // A smaller picture would pick smaller versions of the pictures on surfaces, and they would look soft once it is enlarged.
        d.lodBias = std::log2(options_.scale);
        sampler_ = [device_ newSamplerStateWithDescriptor:d];
        if (shadow_ && detail_.shadow_points != was.shadow_points) make_shadow_maps();
    }

    void make_shadow_maps() {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatDepth32Float width:NSUInteger(detail_.shadow_points) height:NSUInteger(detail_.shadow_points) mipmapped:NO];
        d.textureType = MTLTextureType2DArray;
        d.arrayLength = PH_CASCADES;
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        shadow_ = [device_ newTextureWithDescriptor:d];
        kept_shadow_ = [device_ newTextureWithDescriptor:d];
        still_shadows_ = StillShadows(detail_.shadow_points);  // Which draws them all in the next frame.
        for (int i = 0; i < PH_CASCADES; ++i) had_moving_[i] = false, had_area_[i] = {};
    }

    template <typename List>
    id<MTLBuffer> buffer_of(const List& v) {
        if (v.empty()) return [device_ newBufferWithLength:16 options:MTLResourceStorageModeShared];
        return [device_ newBufferWithBytes:v.data() length:v.size() * sizeof v[0] options:MTLResourceStorageModeShared];
    }

    void make_buffers(const Scene& scene) {
        vertices_ = buffer_of(scene.vertices);
        indices_ = buffer_of(arranged_indices(scene));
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
            p.visible = [device_ newBufferWithLength:std::max<size_t>(16, instances.size() * (kViews + 1) * 4) options:MTLResourceStorageModeShared];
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
        make_shadow_maps();
        for (auto& a : air_) a = volume(MTLPixelFormatRGBA16Float, 160, 96, 64);
        air_total_ = volume(MTLPixelFormatRGBA16Float, 160, 96, 64);
        float3 e = scene.bounds.hi - scene.bounds.lo;
        NSUInteger w = NSUInteger(e.x / scene.light_spacing) + 1, h = NSUInteger(e.y / scene.light_spacing) + 1, z = NSUInteger(e.z / scene.light_spacing) + 1;
        MTLTextureDescriptor* d = [MTLTextureDescriptor textureCubeDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float size:kReflectionSize mipmapped:YES];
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
            // The shaders look up what a ray met in the arranged list, so the triangles need the numbers they have there.
            tree_ = buffer_of(make_ray_tree(still_triangles(scene, static_cast<const uint32_t*>(indices_.contents))));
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
            const uint32_t batches = step + 1 < kBakeBounces ? kEarlyBatches : kLastBatches;
            for (uint32_t batch = 0; batch < batches; ++batch) {
                commands = [queue_ commandBuffer];
                id<MTLComputeCommandEncoder> enc = [commands computeCommandEncoder];
                bind_world(enc, {batch, kBakeRays, step * kEarlyBatches + batch, 0});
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

    // What the picture before was, for everything that wants to know how things moved since.
    GpuMotion motion_since(const GpuFrame& f, float passed, bool cut) const {
        GpuMotion m;
        m.before = cut ? f.view_projection : previous_;
        m.hand_before = cut ? f.hand_view_projection : hand_previous_;
        // With a camera at rest this is exactly nothing, and not nearly nothing.
        if (memcmp(&m.before, &f.view_projection, sizeof m.before) != 0) m.still = m.before * f.inverse_view_projection;
        m.blur = {min(1.f, kShutter / max(passed, 1e-4f)), motion_.longest_streak(), 0, 0};
        return m;
    }

    // Writes where each moving thing was in the picture before, and remembers where it is now.
    void remember_places(const Scene& scene, PerFrame& mine, bool cut) {
        if (!mine.places) mine.places = [device_ newBufferWithLength:std::max<size_t>(1, scene.instances.size()) * sizeof(float4x4) options:MTLResourceStorageModeShared];
        auto* out = static_cast<float4x4*>(mine.places.contents);
        places_.resize(scene.instances.size());
        for (uint32_t i : moving_order_) {
            const float4x4& now = scene.instances[i].transform;
            Place& was = places_[i];
            const bool known = !cut && was.number + 1 == drawn_ && length((now.c[3] - was.transform.c[3]).xyz()) < kJump;
            out[i] = known ? was.transform : now;
            was = {now, drawn_};
        }
    }

    // Where whatever moves by itself was in the picture before.
    void draw_moving(id<MTLCommandBuffer> commands, const ViewDraws& draws, PerFrame& mine, uint32_t slot, const GpuMotion& m) {
        id<MTLRenderCommandEncoder> enc = motion_.begin_moving(commands, m);
        bind_geometry(enc, mine);
        [enc setCullMode:MTLCullModeNone];
        [enc setVertexBuffer:mine.places offset:0 atIndex:5];
        // The buffers of the last frame are not used again before the one after next.
        const PerFrame& last = frames_[(slot + kFramesInFlight - 1) % kFramesInFlight];
        for (const DrawCall& c : draws.moving) {
            const Mesh& mesh = (*scene_meshes_)[c.mesh];
            const bool bends = mesh.bend >= 0, known = bends && last.number + 1 == mine.number && size_t(mesh.bend) < last.has_bent.size() && last.has_bent[size_t(mesh.bend)];
            [enc setVertexBuffer:bends ? mine.bent : vertices_ offset:0 atIndex:0];
            [enc setVertexBuffer:known ? last.bent : bends ? mine.bent : vertices_ offset:0 atIndex:4];
            [enc drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:mesh.gpu.index_count indexType:MTLIndexTypeUInt32 indexBuffer:indices_
                     indexBufferOffset:mesh.gpu.first_index * 4 instanceCount:c.count baseVertex:NSInteger(mesh.gpu.base_vertex) baseInstance:c.first];
        }
        [enc endEncoding];
    }

    static MTLScissorRect area_of(const float4x4& shadow, float points, float texel, float4 sphere) {
        const float3 q = (shadow * float4(sphere.xyz(), 1)).xyz();
        const float x = (q.x * 0.5f + 0.5f) * points, y = (0.5f - q.y * 0.5f) * points, r = sphere.w / texel + 2;
        const float x0 = clamp(x - r, 0.f, points - 1), x1 = clamp(x + r, x0 + 1, points);
        const float y0 = clamp(y - r, 0.f, points - 1), y1 = clamp(y + r, y0 + 1, points);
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
            // Pixels of the whole picture. A halved one keeps its shapes, or the sun would glint on other parts of them.
            const float rows = f.screen.y * (halved_ ? 2 : 1);
            const float pixel = 2 / (f.projection.c[1].y * rows), held_pixel = 2 / (length(float3(held.c[0].y, held.c[1].y, held.c[2].y)) * rows);
            const Culler held_culler = Culler::for_camera(held);
            Culler culler = camera ? Culler::for_camera(f.view_projection) : Culler::for_shadow(f.shadow_matrix[cascade]);
            uint32_t shape = 0;
            int kind = 0;
            // Lists the objects picked so far, which all have the same shape, one version of it at a time.
            auto list_picked = [&] {
                std::vector<DrawCall>* lists[] = {&views[v].solid, &views[v].holes, &views[v].hand, &views[v].clear, &views[v].fading, &views[v].fading_holes};
                std::vector<DrawCall>& list = *lists[kind];
                const auto by_mesh = [](const auto& a, const auto& b) { return a.first < b.first; };
                if (!std::is_sorted(picked_.begin(), picked_.end(), by_mesh)) std::stable_sort(picked_.begin(), picked_.end(), by_mesh);  // Which asks for memory.
                for (size_t p = 0; p < picked_.size(); ++p) {
                    const auto [mesh, instance] = picked_[p];
                    if (p == 0 || scene.separate_draws || mesh != picked_[p - 1].first) list.push_back({mesh, next, 0});
                    ++list.back().count;
                    visible[next++] = instance;
                    views[v].triangles += scene.meshes[mesh].gpu.index_count / 3;
                }
                if (camera && kind < 3 && moves_) {
                    uint32_t last = PH_NOTHING;
                    for (const auto [mesh, instance] : picked_) {
                        if (!scene.instances[instance].moves) continue;
                        if (mesh != last) views[v].moving.push_back({last = mesh, next, 0});
                        ++views[v].moving.back().count;
                        visible[next++] = instance;
                    }
                }
                picked_.clear();
            };
            const auto add = [&](uint32_t i) {
                const Instance& s = scene.instances[i];
                if (camera && s.fade <= 0) return;
                if (!camera && (s.transparent || !s.casts_shadow || spheres_[i].w < smallest)) return;
                if (!(s.in_hand ? held_culler : culler).sees(spheres_[i].xyz(), spheres_[i].w)) return;
                if (moving) views[v].area = both(views[v].area, area_of(f.shadow_matrix[cascade], float(detail_.shadow_points), (&f.cascade_texel.x)[cascade], spheres_[i]));
                int its_kind = kind_of(s);
                if (camera && s.fade < 1 && its_kind < 2) its_kind += 4;
                if (shape != s.mesh || kind != its_kind) list_picked();
                shape = s.mesh, kind = its_kind;
                const float away = max(0.f, length(spheres_[i].xyz() - eye) - spheres_[i].w), scale = spheres_[i].w / max(scene.meshes[s.mesh].radius, 1e-6f);
                const float unseen = camera ? away * (s.in_hand ? held_pixel : pixel) * detail_.unseen : (&f.cascade_texel.x)[cascade];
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
        mine.has_bent.clear();
        if (scene.bends.empty()) return;
        memcpy(mine.bones.contents, scene.bones.data(), scene.bones.size() * sizeof(float4x4));
        std::vector<bool>& needed = mine.has_bent;
        needed.assign(scene.bends.size(), false);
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
        const MTLScissorRect whole = {0, 0, shadow_.width, shadow_.height};
        for (int i = 0; i < PH_CASCADES; ++i)
            if (drawn[size_t(i)]) draw_shadow(commands, i, views[i], mine, whole);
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
            if (stale) draw_shadow(commands, int(v), views[v], mine, all ? whole : both(now, before));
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
        const auto fading = [&](id<MTLRenderPipelineState> solid, id<MTLRenderPipelineState> with_holes) {
            if (!draws.fading.empty()) {
                [enc setRenderPipelineState:solid];
                issue(enc, draws.fading, mine);
            }
            if (!draws.fading_holes.empty()) {
                [enc setCullMode:MTLCullModeNone];
                [enc setRenderPipelineState:with_holes];
                issue(enc, draws.fading_holes, mine);
                [enc setCullMode:MTLCullModeBack];
            }
        };
        if (!draws.holes.empty()) {
            [enc setCullMode:MTLCullModeNone];
            [enc setRenderPipelineState:pipeline];
            issue(enc, draws.holes, mine);
            [enc setCullMode:MTLCullModeBack];
        }
        if (pipeline != hole_pipeline_) return fading(depth_pipeline_, pipeline);
        if (draws.fading.empty() && draws.fading_holes.empty()) return;
        fading(fading_first_pipeline_, fading_first_pipeline_);
        [enc setDepthStencilState:same_depth_];
        fading(fading_pipeline_, fading_pipeline_);
        [enc setDepthStencilState:solid_depth_];
    }

    void draw_depth(id<MTLCommandBuffer> commands, const ViewDraws& draws, PerFrame& mine) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = canvas_.half_normal;
        d.colorAttachments[0].loadAction = MTLLoadActionClear;
        d.colorAttachments[0].storeAction = MTLStoreActionStore;
        d.depthAttachment.texture = canvas_.half_depth;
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
        MTLSize size = MTLSizeMake(canvas_.occlusion.width, canvas_.occlusion.height, 1);
        [enc setBuffer:mine.frame offset:0 atIndex:0];
        [enc setTexture:canvas_.half_depth atIndex:0];
        [enc setTexture:canvas_.half_normal atIndex:1];
        [enc setTexture:canvas_.occlusion_raw atIndex:2];
        dispatch(enc, occlusion_for(options_.quality), size);
        [enc setTexture:canvas_.occlusion_raw atIndex:0];
        [enc setTexture:canvas_.occlusion atIndex:1];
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
        return {mine.frame, lights_, shadow_, air_total_, {light_->bounce[0], light_->bounce[1], light_->bounce[2]}, canvas_.half_depth};
    }

    void draw_main(id<MTLCommandBuffer> commands, const ViewDraws& draws, PerFrame& mine, uint32_t slot) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = canvas_.colour4;
        d.colorAttachments[0].loadAction = MTLLoadActionClear;
        d.colorAttachments[0].storeAction = MTLStoreActionDontCare;  // The tile resolve has already saved it.
        d.depthAttachment.texture = canvas_.depth4;
        d.depthAttachment.loadAction = MTLLoadActionClear;
        d.depthAttachment.clearDepth = 0;
        d.depthAttachment.storeAction = MTLStoreActionDontCare;
        if (moves_) {
            d.depthAttachment.resolveTexture = motion_.depth();
            d.depthAttachment.depthResolveFilter = MTLMultisampleDepthResolveFilterMax;  // 1 is near.
            d.depthAttachment.storeAction = MTLStoreActionMultisampleResolve;
        }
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
        [enc setFragmentTexture:canvas_.occlusion atIndex:1];
        [enc setFragmentTexture:air_total_ atIndex:2];
        for (NSUInteger i = 0; i < 3; ++i) [enc setFragmentTexture:light_->bounce[i] atIndex:3 + i];
        [enc setFragmentTexture:light_->reflection atIndex:6];
        [enc setFragmentTexture:fabrics_ atIndex:14];
        [enc setFragmentSamplerState:sampler_ atIndex:0];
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
        [enc setTileTexture:canvas_.lit atIndex:0];
        [enc dispatchThreadsPerTile:MTLSizeMake(enc.tileWidth, enc.tileHeight, 1)];
        [enc endEncoding];
    }

    void run_bloom(id<MTLCommandBuffer> commands, id<MTLTexture> picture, PerFrame& mine) {
        id<MTLComputeCommandEncoder> enc = compute_pass(commands, mine, kPassBloom);
        const int from = halved_ ? 1 : 0;  // A halved scene is as large as the first copy, which nothing reads then.
        for (int i = from; i < kBloomLevels; ++i) {
            const uint32_t first = i == from;
            [enc setTexture:i == from ? picture : bloom_levels_[i - 1] atIndex:0];
            [enc setTexture:bloom_levels_[i] atIndex:1];
            [enc setBytes:&first length:4 atIndex:0];
            dispatch(enc, "bloom_shrink", MTLSizeMake(bloom_levels_[i].width, bloom_levels_[i].height, 1));
        }
        for (int i = kBloomLevels - 1; i > from; --i) {
            [enc setTexture:bloom_levels_[i] atIndex:0];
            [enc setTexture:bloom_levels_[i - 1] atIndex:1];
            dispatch(enc, "bloom_grow", MTLSizeMake(bloom_levels_[i - 1].width, bloom_levels_[i - 1].height, 1));
        }
        [enc endEncoding];
    }

    // A pass that fills all of `target`.
    id<MTLRenderCommandEncoder> finish_pass(id<MTLCommandBuffer> commands, id<MTLTexture> target, bool bright, bool larger, PerFrame* timed) {
        MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
        d.colorAttachments[0].texture = target;
        d.colorAttachments[0].loadAction = MTLLoadActionDontCare;
        d.colorAttachments[0].storeAction = MTLStoreActionStore;
        if (timed) time_pass(d, *timed, kCameraView - 1 + kPassFinal);
        id<MTLRenderCommandEncoder> enc = [commands renderCommandEncoderWithDescriptor:d];
        const GpuDisplay display = {{bright ? clamp(options_.headroom, 1.f, PH_MOST_HEADROOM) : 1, bright ? 1 / encode_srgb(float3(PH_MOST_HEADROOM)).x : 1, larger ? 1.f : 0.f, 0}};
        [enc setFragmentBytes:&display length:sizeof display atIndex:1];
        return enc;
    }
    void draw_light(id<MTLRenderCommandEncoder> enc, id<MTLRenderPipelineState> pipeline, id<MTLTexture> seen, PerFrame& mine) {
        [enc setRenderPipelineState:pipeline];
        [enc setFragmentBuffer:mine.frame offset:0 atIndex:0];
        [enc setFragmentTexture:seen atIndex:0];
        [enc setFragmentTexture:bloom_levels_[halved_ ? 1 : 0] atIndex:1];
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    }

    // Straight onto the screen.
    void draw_final(id<MTLCommandBuffer> commands, id<MTLTexture> seen, id<MTLTexture> target, PerFrame& mine, uint32_t slot) {
        const bool bright = target.pixelFormat == kBrightFormat;
        id<MTLRenderCommandEncoder> enc = finish_pass(commands, target, bright, false, &mine);
        enc.label = @"Tone mapping";
        draw_light(enc, final_pipeline_[bright], seen, mine);
        if (overlay_) overlay_->draw(enc, bloom_, mine.frame, slot, target.pixelFormat);
        [enc endEncoding];
    }

    // The same without the interface, into a picture for later. Where the scene is drawn smaller that is the small one, and
    // then `into`, unless it is nil, gets it as large as the screen.
    void keep_picture(id<MTLCommandBuffer> commands, id<MTLTexture> seen, PerFrame& mine, bool bright, id<MTLTexture> into) {
        id<MTLRenderCommandEncoder> enc = finish_pass(commands, small_ ?: into, bright, false, &mine);
        enc.label = @"Tone mapping";
        draw_light(enc, keep_pipeline_[bright], seen, mine);
        [enc endEncoding];
        if (small_ && into) upscaler_.enlarge(commands, small_, into);
    }

    // Such a picture, and the interface over it. `mine` is the frame it was drawn in.
    void show_picture(id<MTLCommandBuffer> commands, id<MTLTexture> picture, bool larger, id<MTLTexture> target, PerFrame& mine, uint32_t slot) {
        const bool bright = target.pixelFormat == kBrightFormat;
        id<MTLRenderCommandEncoder> enc = finish_pass(commands, target, bright, larger, nullptr);
        enc.label = @"Show the picture";
        [enc setRenderPipelineState:show_pipeline_[bright]];
        [enc setFragmentTexture:picture atIndex:0];
        [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
        if (overlay_) overlay_->draw(enc, bloom_, mine.frame, slot, target.pixelFormat);
        [enc endEncoding];
    }

    Overlay* overlay_ = nullptr;
    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    id<MTLLibrary> library_;
    MTLPixelFormat output_ = MTLPixelFormatInvalid;
    id<MTLRenderPipelineState> shadow_pipeline_, kept_shadow_pipeline_, depth_pipeline_, surface_pipeline_, glass_pipeline_, hand_pipeline_, hole_shadow_pipeline_, hole_depth_pipeline_, hole_pipeline_, fading_first_pipeline_, fading_pipeline_, sky_pipeline_, resolve_pipeline_;
    id<MTLRenderPipelineState> final_pipeline_[2], keep_pipeline_[2], show_pipeline_[2], picture_pipeline_[2];  // For ordinary displays and for brighter ones.
    id<MTLDepthStencilState> shadow_depth_, any_depth_, solid_depth_, clear_depth_, same_depth_;
    std::map<std::string, id<MTLComputePipelineState>> compute_;
    id<MTLBuffer> vertices_, indices_, materials_, lights_, meshes_, influences_, morphs_, pictures_;
    id<MTLTexture> shadow_, kept_shadow_, air_[2], air_total_;
    Canvas canvas_, other_canvas_;     // The one in use, and the one of the other size: all of the picture, or halved. That is made once it is needed.
    bool halved_ = false, moves_ = false;  // Whether this frame is, and whether it works out how things moved.
    id<MTLTexture> bloom_, bloom_levels_[kBloomLevels];
    id<MTLTexture> blurred_picture_;   // The finished picture that is in canvas_.lit and bloom_ now, if any.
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
    ViewDraws views_[kViews];  // What the frame that is being made draws.
    StillShadows still_shadows_;
    RestingShadows resting_;
    bool had_moving_[PH_CASCADES] = {};
    MTLScissorRect had_area_[PH_CASCADES] = {};  // Where moving things were last drawn in each map.
    const std::vector<Mesh>* scene_meshes_ = nullptr;
    size_t still_ = 0;
    std::vector<std::pair<uint32_t, uint32_t>> picked_;  // While listing: a mesh and the instance to draw with it.
    uint32_t arranged_ = 0;
    DrawOptions options_;
    Detail detail_;
    id<MTLTexture> fabrics_;                          // Close-ups of cloth and leather, a layer for each.
    id<MTLSamplerState> sampler_;                     // For the pictures on surfaces.
    uint32_t full_width_ = 0, full_height_ = 0;       // Of what is shown.
    uint32_t slot_ = 0, frame_number_ = 0;
    float4x4 previous_, hand_previous_;
    float3 eye_was_;
    bool have_previous_ = false;

    // For a picture that is smaller than the screen, for motion blur and for frames in between.
    Upscaler upscaler_;
    FrameMaker maker_;
    MotionRenderer motion_;                           // Has its textures only when anyone needs them.
    bool enlarges_ = false, maker_ready_ = false;     // Whether those two can do it at this size.
    id<MTLTexture> small_, kept_[2], between_;        // As drawn, as large as the screen, and what the maker made.
    struct Place {
        float4x4 transform;
        uint64_t number = 0;                          // The picture it was there in, counted by `drawn_`.
    };
    std::vector<Place> places_;                       // Of the moving things.
    int kept_newest_ = 0, kept_count_ = 0;
    bool between_next_ = false, kept_bright_ = false, kept_cut_ = false;
    uint32_t kept_slot_ = 0, show_slot_ = 0;
    float kept_seconds_ = 0;
    float4x4 kept_view_, kept_projection_;
    dispatch_semaphore_t showing_;
    EyeAdjustment eye_;
    float before_ = 0;  // When the last picture was drawn.
    double tick_ms_ = 1e-6, bake_seconds_ = 0;
    bool light_was_stored_ = false;
    id<MTLBuffer> tree_;  // While tracing by hand: what the rays meet.
};

}  // namespace

bool Renderer::can_upscale(id<MTLDevice> device) { return Upscaler::works_on(device); }
bool Renderer::can_make_frames_between(id<MTLDevice> device) { return FrameMaker::works_on(device); }

std::unique_ptr<Renderer> Renderer::create(id<MTLDevice> device, NSURL* shaders, const Scene& scene, MTLPixelFormat output, std::string& error) {
    auto r = std::make_unique<MetalRenderer>();
    if (!r->start(device, shaders, scene, output, error)) return nullptr;
    return r;
}

bool Renderer::shaders_fit(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error) {
    return std::make_unique<MetalRenderer>()->prepare(device, shaders, output, error);
}

}  // namespace ph
