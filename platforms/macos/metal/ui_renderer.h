// Draws the interface's shapes with Metal, on top of the finished picture and in the same pass.
#pragma once
#import <Foundation/Foundation.h>

#include <functional>
#include <memory>
#include <string>

#import "metal/renderer.h"
#include "ui/draw.h"

namespace ph {

class UiRenderer : public Overlay {
public:
    static std::unique_ptr<UiRenderer> create(id<MTLDevice> device, NSURL* shaders, const Atlas& atlas, MTLPixelFormat output, std::string& error);
    // Fills a slot with an image file, in place of what was there. Returns false if it could not be read.
    virtual bool load_picture(PictureId slot, NSURL* file) = 0;
    virtual void set_picture(PictureId slot, id<MTLTexture> texture) = 0;  // Nil empties it.
    virtual id<MTLTexture> picture(PictureId slot) = 0;  // Waits until it is loaded.
    // The shapes the next frame shows. Copied, so the painter can start on the frame after.
    virtual void set_shapes(const Painter& painter) = 0;
    // Draws pictures that are new in every frame. Called before the interface is drawn, for each frame.
    std::function<void(id<MTLCommandBuffer>, uint32_t slot)> draw_pictures;
    void prepare(id<MTLCommandBuffer> commands, uint32_t slot) override { if (draw_pictures) draw_pictures(commands, slot); }
};

}  // namespace ph
