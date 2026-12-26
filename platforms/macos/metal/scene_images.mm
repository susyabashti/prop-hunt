#include "metal/scene_images.h"

#include <algorithm>
#include <atomic>
#include <mutex>

namespace ph {
namespace {

constexpr int kSmallPainting = 16;  // A small version has this many times fewer texels along each side.

std::shared_ptr<const Painting> in_size(const std::shared_ptr<const Painting>& painting, bool small) {
    if (!small) return painting;
    auto out = std::make_shared<Painting>(*painting);
    out->size = std::max(16, painting->size / kSmallPainting);
    return out;
}

// What images show that have nothing yet.
id<MTLTexture> grey(id<MTLDevice> device) {
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:1 height:1 mipmapped:NO];
    d.usage = MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModeShared;
    id<MTLTexture> t = [device newTextureWithDescriptor:d];
    const uint8_t texel[4] = {128, 128, 255, 255};
    [t replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 withBytes:texel bytesPerRow:4];
    return t;
}

}  // namespace

struct SceneImages::Work {
    Work(std::shared_ptr<const FinishPainter> p, const PictureLoader& l) : painter(std::move(p)), pictures(l) {}
    struct Order {
        Source source;
        ImageFile file;
    };
    const std::shared_ptr<const FinishPainter> painter;
    const PictureLoader pictures;
    std::atomic<bool> drop = false;  // Whatever is being painted now.
    std::mutex mutex;                // For what follows.
    std::vector<Order> waiting;
    Source now;
    std::vector<std::pair<Source, PaintedSheets>> done;
    bool running = false;

    // Gets whatever waits, one after another.
    void run() {
        for (;;) {
            Order next;
            {
                std::lock_guard lock(mutex);
                running = !waiting.empty();
                if (!running) return;
                next = std::move(waiting.front());
                now = next.source;
                waiting.erase(waiting.begin());
                drop = false;
            }
            @autoreleasepool {
                NSError* e = nil;
                PaintedSheets made;
                if (next.source.painting) made = painter->paint_gently(*in_size(next.source.painting, next.source.small), pictures, drop, &e);
                else made[0] = pictures.load(next.file, &e, next.source.small);
                if (e) NSLog(@"Could not get the picture %s: %@", next.file.name.c_str(), e.localizedDescription);
                std::lock_guard lock(mutex);
                if (made[0] && !drop) done.push_back({next.source, made});
                now = {};
            }
        }
    }
};

SceneImages::~SceneImages() {
    if (!work_) return;
    std::lock_guard lock(work_->mutex);
    work_->waiting.clear();
    work_->drop = true;
}

SceneImages::Source SceneImages::wanted_by(const Scene& scene, size_t image) {
    const ImageFile& i = scene.images[image];
    if (i.painting) return {i.painting, 0, i.users == 0};
    if (!i.file.empty()) return {nullptr, uint32_t(image) + 1, i.users == 0};
    return {};
}

bool SceneImages::start(id<MTLDevice> device, std::shared_ptr<const FinishPainter> painter, const PictureLoader& pictures, const Scene& scene, std::vector<id<MTLTexture>>& images, NSError** e) {
    work_ = std::make_shared<Work>(std::move(painter), pictures);
    seen_ = scene.repainted;
    const size_t count = scene.images.size();
    for (size_t i = 0; i < count; ++i) wanted_.push_back(wanted_by(scene, i));
    shown_ = wanted_;
    asked_ = {shown_.begin(), shown_.end()};
    asked_.erase(Source());
    ready_[Source()][0] = grey(device);

    images.assign(count, nil);
    std::vector<NSError*> problems(count);
    id<MTLTexture> __strong* const textures = images.data();
    NSError* __strong* const problem = problems.data();
    const Source* const sources = wanted_.data();
    dispatch_apply(count, DISPATCH_APPLY_AUTO, ^(size_t i) {
        if (!sources[i].file) return;
        @autoreleasepool {
            NSError* why = nil;
            textures[i] = pictures.load(scene.images[i], &why, sources[i].small);
            problem[i] = why;
        }
    });
    std::vector<Source> painted;
    std::vector<std::shared_ptr<const Painting>> paintings;
    for (const Source& s : asked_)
        if (s.painting) painted.push_back(s), paintings.push_back(in_size(s.painting, s.small));
    const std::vector<PaintedSheets> sheets = work_->painter->paint_all(paintings, pictures, e);
    if (sheets.size() != painted.size()) return false;
    for (size_t i = 0; i < painted.size(); ++i) ready_[painted[i]] = sheets[i];
    for (size_t i = 0; i < count; ++i) {
        const Source& s = shown_[i];
        if (s.file) {
            ready_[s][0] = images[i];
        } else {
            images[i] = sheet_of(ready_[s], s, scene.images[i]);
        }
        if (images[i]) continue;
        if (e) *e = problems[i] ?: [NSError errorWithDomain:@"PropHunt" code:1 userInfo:@{NSLocalizedDescriptionKey : [NSString stringWithFormat:@"The picture %s is broken", scene.images[i].name.c_str()]}];
        return false;
    }
    return true;
}

bool SceneImages::in_full(const Scene& scene, uint32_t image) const {
    const Source s = wanted_by(scene, image);
    return !s.nothing() && !s.small && image < shown_.size() && shown_[image] == s;
}

SceneImages::Change SceneImages::update(const Scene& scene, std::vector<id<MTLTexture>>& images, std::vector<GpuMaterial>& materials) {
    Change change;
    if (!work_) return change;
    if (seen_ != scene.repainted) {
        seen_ = scene.repainted;
        wanted_materials_ = scene.materials;
        for (size_t i = 0; i < wanted_.size(); ++i) wanted_[i] = wanted_by(scene, i);
        std::lock_guard lock(work_->mutex);
        // Whatever nobody wants any more is dropped.
        const std::set<Source> wanted(wanted_.begin(), wanted_.end());
        const auto unwanted = [&](const Source& s) { return !wanted.contains(s) && asked_.erase(s); };
        std::erase_if(work_->waiting, [&](const Work::Order& o) { return unwanted(o.source); });
        std::erase_if(work_->done, [&](const auto& entry) { return unwanted(entry.first); });
        if (!work_->now.nothing() && unwanted(work_->now)) work_->drop = true;
        for (size_t i = 0; i < wanted_.size(); ++i)
            if (const Source& s = wanted_[i]; !s.nothing() && asked_.insert(s).second) work_->waiting.push_back({s, scene.images[i]});
        // What somebody sees comes before what makes room, and reading is much quicker than painting.
        const auto rank = [](const Work::Order& o) { return (o.source.small ? 2 : 0) + (o.source.painting ? 1 : 0); };
        std::stable_sort(work_->waiting.begin(), work_->waiting.end(), [&](const Work::Order& a, const Work::Order& b) { return rank(a) < rank(b); });
        if (!work_->running && !work_->waiting.empty()) {
            work_->running = true;
            const std::shared_ptr<Work> work = work_;
            dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{ work->run(); });
        }
    }
    if (shown_ == wanted_) return change;
    {
        std::lock_guard lock(work_->mutex);
        for (auto& [source, sheets] : work_->done) {
            ready_[source] = sheets;
            for (id<MTLTexture> t : sheets)
                if (t) change.added.push_back(t);
        }
        work_->done.clear();
    }
    std::vector<bool> fresh(images.size());
    for (size_t i = 0; i < shown_.size(); ++i) {
        const auto at = shown_[i] == wanted_[i] ? ready_.end() : ready_.find(wanted_[i]);
        if (at == ready_.end()) continue;
        images[i] = sheet_of(at->second, at->first, scene.images[i]);
        shown_[i] = wanted_[i];
        change.shows = fresh[i] = true;
    }
    if (!change.shows) return change;
    for (size_t m = 0; m < materials.size(); ++m)
        if (const uint32_t image = materials[m].colour_image; image && fresh[image - 1] && shown_[image - 1].painting)
            std::copy(std::begin(wanted_materials_[m].shift), std::end(wanted_materials_[m].shift), std::begin(materials[m].shift));
    // Let go of what no image uses any more.
    std::set<Source> used(shown_.begin(), shown_.end());
    used.insert(wanted_.begin(), wanted_.end());
    used.insert(Source());
    std::erase_if(asked_, [&](const Source& s) { return !used.contains(s); });
    std::erase_if(ready_, [&](const auto& entry) {
        if (used.contains(entry.first)) return false;
        for (id<MTLTexture> t : entry.second)
            if (t) change.removed.push_back(t);
        return true;
    });
    return change;
}

}  // namespace ph
