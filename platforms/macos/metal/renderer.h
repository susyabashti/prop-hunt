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

struct FrameTiming {
    double cpu_ms = 0;             // Preparing and submitting the frame.
    double gpu_ms = 0;             // From the GPU starting this frame to finishing it.
    double gpu_end = 0;            // When the GPU finished, in seconds. Used to measure throughput.
    double pass_ms[kPassCount] = {};
    uint32_t draws = 0;            // Main pass only.
    uint64_t triangles = 0;        // Main pass only.
    uint64_t shadow_triangles = 0;
};

// Something drawn over the finished picture, inside the last pass. `blurred` holds the bloom pass's
// small blurred copies of the scene, `frame` the GpuFrame, and `slot` counts frames in flight.
class Overlay {
public:
    virtual ~Overlay() = default;
    // Just before that pass, for what it needs drawn first.
    virtual void prepare(id<MTLCommandBuffer>, uint32_t /*slot*/) {}
    virtual void draw(id<MTLRenderCommandEncoder> pass, id<MTLTexture> blurred, id<MTLBuffer> frame, uint32_t slot) = 0;
};

class Renderer {
public:
    // `output` is the pixel format of the textures passed to draw().
    static std::unique_ptr<Renderer> create(id<MTLDevice> device, NSURL* shaders, const Scene& scene,
                                            MTLPixelFormat output, std::string& error);
    // Builds every shader the way create() does, and stops there. Unlike drawing, this works without ray tracing.
    static bool shaders_fit(id<MTLDevice> device, NSURL* shaders, MTLPixelFormat output, std::string& error);
    virtual ~Renderer() = default;
    virtual void resize(uint32_t width, uint32_t height) = 0;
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
