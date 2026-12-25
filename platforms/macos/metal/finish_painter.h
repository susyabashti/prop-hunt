// Paints finished weapons and gloves on the graphics chip, by the rules in render/paint.h.
#pragma once
#import <Metal/Metal.h>

#include <array>
#include <atomic>
#include <map>
#include <memory>
#include <mutex>
#include <set>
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

// Keeps the painted pictures of a scene in step with it while it is drawn.
class PaintedImages {
public:
    ~PaintedImages();
    // Paints everything in the scene. `images` has a place for each of the scene's.
    bool start(std::shared_ptr<const FinishPainter> painter, const PictureLoader& pictures, const Scene& scene, std::vector<id<MTLTexture>>& images, NSError** e);
    struct Change {
        bool shows = false;                          // `images` and `materials` have changed.
        std::vector<id<MTLTexture>> added, removed;  // Pictures that are new here, and those that nothing shows any more.
    };
    // Once a frame. Starts to paint what has another painting now, in the background. When that is finished, puts it in
    // `images`, and its colours in `materials`.
    Change update(const Scene& scene, std::vector<id<MTLTexture>>& images, std::vector<GpuMaterial>& materials);

private:
    struct Work;
    std::shared_ptr<Work> work_;  // Shared with the thread that paints.
    using Key = std::shared_ptr<const Painting>;
    std::vector<Key> shown_, wanted_;               // One for each image, or null where the game does not paint.
    std::vector<GpuMaterial> wanted_materials_;
    std::map<Key, PaintedSheets> ready_;
    std::set<Key> asked_;
    uint32_t seen_ = 0;
};

}  // namespace ph
