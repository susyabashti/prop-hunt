// The pictures of a scene on the graphics chip. Those that something on show uses are kept in full, and the others in a
// small version that takes next to no memory. Whatever changes is read or painted in the background while the old
// picture stays, so no frame waits for it.
#pragma once
#import <Metal/Metal.h>

#include <map>
#include <memory>
#include <set>
#include <tuple>
#include <vector>

#include "metal/finish_painter.h"
#include "metal/pictures.h"
#include "scene/scene.h"

namespace ph {

class SceneImages {
public:
    ~SceneImages();
    // Gets everything as the scene wants it now. `images` gets a place for each of the scene's.
    bool start(id<MTLDevice> device, std::shared_ptr<const FinishPainter> painter, const PictureLoader& pictures, const Scene& scene, std::vector<id<MTLTexture>>& images, NSError** e);
    struct Change {
        bool shows = false;                          // `images` or `materials` have changed.
        std::vector<id<MTLTexture>> added, removed;  // Pictures that are new here, and those that nothing shows any more.
    };
    // Once a frame. Asks for what the scene wants since Scene::repainted went up. When something has come, puts it in
    // `images`, and the colours of a finish in `materials`.
    Change update(const Scene& scene, std::vector<id<MTLTexture>>& images, std::vector<GpuMaterial>& materials);
    // Whether this image is what the scene wants now, and not an earlier or a small version.
    bool in_full(const Scene& scene, uint32_t image) const;
    // Whether every image is.
    bool settled(const Scene& scene) const { return seen_ == scene.repainted && shown_ == wanted_; }

private:
    // What an image can show: a painting, a file or nothing.
    struct Source {
        std::shared_ptr<const Painting> painting;
        uint32_t file = 0;  // One more than its place in the scene. 0 for none.
        bool small = false;
        bool nothing() const { return !painting && !file; }
        bool operator==(const Source& o) const { return painting == o.painting && file == o.file && small == o.small; }
        bool operator<(const Source& o) const { return std::tie(painting, file, small) < std::tie(o.painting, o.file, o.small); }
    };
    static Source wanted_by(const Scene& scene, size_t image);
    // Only a painting has more than one, by its sheets.
    static id<MTLTexture> sheet_of(const PaintedSheets& made, const Source& source, const ImageFile& image) { return made[source.painting ? size_t(image.sheet) : 0]; }

    struct Work;
    std::shared_ptr<Work> work_;  // Shared with the thread that does it.
    std::vector<Source> shown_, wanted_;
    std::vector<GpuMaterial> wanted_materials_;
    std::map<Source, PaintedSheets> ready_;
    std::set<Source> asked_;
    uint32_t seen_ = 0;
};

}  // namespace ph
