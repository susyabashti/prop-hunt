// Draws a Scene with Metal.
#pragma once
#import <Metal/Metal.h>
#import <QuartzCore/QuartzCore.h>

#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "render/view.h"

namespace ph {

enum Pass { kPassShadows, kPassDepth, kPassOcclusion, kPassAir, kPassMain, kPassBloom, kPassFinal, kPassBend, kPassCount };
extern const char* const kPassNames[kPassCount];

// How to draw, as the player chose. What it starts with is the approved look.
struct DrawOptions {
    Quality quality = Quality::kHigh;  // Automatic is as High here. See SteadyPicture in render/detail.h.
    float scale = 1;                   // How much of the width and the height is drawn. MetalFX makes the rest.
    bool motion_blur = false;
    bool frames_between = false;       // Draw only every other picture and have MetalFX make those in between.
    bool less_when_blurred = false;    // Draw fewer pixels while the overlay shows only blurred copies of the scene.
    float headroom = 1;                // How many times brighter than white the display can go. Only matters with kBrightFormat.

    bool operator==(const DrawOptions&) const = default;
};
// The format of a texture that can hold more than white. Its colours are extended sRGB. draw() takes one at any time.
constexpr MTLPixelFormat kBrightFormat = MTLPixelFormatRGBA16Float;

struct FrameTiming {
    double cpu_ms = 0;             // Preparing and submitting the frame.
    double gpu_ms = 0;             // From the GPU starting this frame to finishing it.
    double gpu_end = 0;            // When the GPU finished, in seconds. Used to measure throughput.
    double pass_ms[kPassCount] = {};
    uint32_t draws = 0;            // Main pass only.
    uint64_t triangles = 0;        // Main pass only.
    uint64_t shadow_triangles = 0;
    bool only_shown = false;       // With frames in between: this was the work of showing a picture, not of drawing the scene.
};

// Something drawn over the finished picture, inside the last pass. `blurred` holds the bloom pass's
// small blurred copies of the scene, `frame` the GpuFrame, `slot` counts frames in flight, and `target` is the format of
// what it draws on.
class Overlay {
public:
    virtual ~Overlay() = default;
    // Just before that pass, for what it needs drawn first.
    virtual void prepare(id<MTLCommandBuffer>, uint32_t /*slot*/) {}
    // Which of those copies is the largest one it reads, if it hides everything else of the scene. 0 if it does not, or
    // does not know.
    virtual int least_blur() const { return 0; }
    virtual void draw(id<MTLRenderCommandEncoder> pass, id<MTLTexture> blurred, id<MTLBuffer> frame, uint32_t slot, MTLPixelFormat target) = 0;
};

class Renderer {
public:
    // `output` is the pixel format of the textures passed to draw(), which also takes kBrightFormat.
    static std::unique_ptr<Renderer> create(id<MTLDevice> device, NSURL* shaders, const Scene& scene,
                                            MTLPixelFormat output, std::string& error);
    // Builds every shader the way create() does, and stops there. Unlike drawing, this works without ray tracing.
    static bool shaders_fit(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error);
    virtual ~Renderer() = default;
    virtual void resize(uint32_t width, uint32_t height) = 0;
    // For when nobody sees this scene for a while: waits, and lets go of all that is as large as the picture, and of the
    // shadows. resize() has to be called before the next draw(), and makes them anew.
    virtual void rest() = 0;
    // For the next frame and those after it. The same options again cost nothing, and `headroom` never costs anything.
    virtual void set_options(const DrawOptions& options) = 0;
    // Whether the next draw() looks at the scene. With frames in between only every other one does, so the scene can
    // stay as it was until then. draw() has to be called for every picture on the display all the same.
    virtual bool wants_scene() const = 0;
    virtual bool makes_frames_between() const = 0;  // Asked for, and this Mac can.
    // For the tests: from each point of the last picture to where that was in the one before, in screens. Nil unless
    // motion blur or frames in between need it.
    virtual id<MTLTexture> motion() const = 0;
    static bool can_make_frames_between(id<MTLDevice> device);
    static bool can_upscale(id<MTLDevice> device);  // With MetalFX. Without it, a larger picture is less sharp.
    // Draws one frame. `drawable` is shown when the frame is ready, or pass nil to only draw.
    virtual void draw(const Scene& scene, const CameraPose& pose, float seconds, id<MTLTexture> target,
                      id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) = 0;
    // The same with a finished picture in place of the world, which takes next to no work. `part` is the
    // piece of it that fills the screen: left, top, right and bottom, 0 to 1.
    virtual void draw_picture(id<MTLTexture> picture, float4 part, id<MTLTexture> target, id<CAMetalDrawable> drawable,
                              std::function<void(const FrameTiming&)> done) = 0;
    // Whether it shows this image of the scene as the scene has it now, and not in an earlier or a small version.
    virtual bool in_full(const Scene& scene, uint32_t image) const = 0;
    // Waits until it shows all of them like that, for taking pictures. A game goes on without them.
    virtual void catch_up(const Scene& scene) = 0;
    virtual void set_overlay(Overlay* overlay) = 0;  // Must outlive the renderer. Null for none.
    virtual void wait_until_idle() = 0;
    // How long it took to work out the bounced light, or to read it.
    virtual double bake_seconds() const = 0;
    virtual bool light_was_stored() const = 0;
    // Writes the bounced light to a file. See light_file.h.
    virtual bool keep_light(NSURL* file, std::string& error) = 0;
};

}  // namespace ph
