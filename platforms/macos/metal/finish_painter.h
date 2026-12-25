// Paints finished weapons and gloves on the graphics chip, by the rules in render/paint.h.
#pragma once
#import <Metal/Metal.h>

#include <array>
#include <atomic>
#include <map>
#include <memory>
#include <span>
#include <vector>

#include "assets/painting.h"
#include "metal/pictures.h"

namespace ph {

// Colour, surface and normal, laid out as Painted in render/paint.h says, with all their smaller versions.
using PaintedSheets = std::array<id<MTLTexture>, 3>;

class FinishPainter {
public:
    // `library` holds the game's shaders. False if they cannot paint.
    bool start(id<MTLDevice> device, id<MTLLibrary> library, NSError** e);
    id<MTLDevice> device() const { return device_; }

    // Both return when the pictures are finished. Call them on a loading thread, and on several if you like.
    // All of these as fast as possible, in the same order. Empty on failure.
    std::vector<PaintedSheets> paint_all(std::span<const std::shared_ptr<const Painting>> paintings, const PictureLoader& pictures, NSError** e) const;
    // One, a little at a time, so that no frame drawn meanwhile is late. It takes well under a second. The sheets are nil
    // on failure, and when `stop` becomes true.
    PaintedSheets paint_gently(const Painting& painting, const PictureLoader& pictures, const std::atomic<bool>& stop, NSError** e) const;

    // How much memory the sheets of a painting take, in bytes.
    static size_t size_of(const PaintedSheets& sheets);

private:
    struct Sources;
    bool load(const Painting& painting, const PictureLoader& pictures, Sources& out, NSError** e) const;
    PaintedSheets blank_sheets(NSUInteger size) const;
    void paint_rows(id<MTLCommandBuffer> commands, const Painting& painting, const Sources& sources, const PaintedSheets& sheets, NSUInteger first, NSUInteger last) const;
    PaintedSheets finish(id<MTLCommandBuffer> commands, const PaintedSheets& sheets) const;

    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;
    id<MTLRenderPipelineState> paint_, fill_;
};

}  // namespace ph
