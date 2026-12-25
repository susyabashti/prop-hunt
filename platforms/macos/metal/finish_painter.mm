#include "metal/finish_painter.h"

#include <algorithm>

#include "scene/scene.h"

namespace ph {
namespace {

constexpr size_t kPainters = 3;       // Paintings on the way at once while loading. Each needs some 150 MB until it is done.
constexpr double kGentle = 0.002;     // Seconds of the graphics chip at a time, while a match is on screen.
constexpr double kRest = 0.006;       // And the pause after that.
constexpr NSUInteger kFewestRows = 32;
constexpr MTLPixelFormat kFormats[3] = {MTLPixelFormatRGBA8Unorm_sRGB, MTLPixelFormatRGBA8Unorm, MTLPixelFormatRGBA8Unorm};

// Leaves `why` alone if all went well.
void complete(id<MTLCommandBuffer> commands, NSError* __strong* why) {
    [commands commit];
    [commands waitUntilCompleted];
    if (commands.error) *why = commands.error;
}

}  // namespace

// What a painting is made from. Loading the next one into it keeps whatever both share.
struct FinishPainter::Sources {
    std::shared_ptr<const ImageFile> marks_file, detail_file, art_file;
    std::shared_ptr<const PaintShape> shape;
    id<MTLTexture> marks, detail, art;
    id<MTLBuffer> vertices, zones, indices;
    NSUInteger corners = 0;
};

bool FinishPainter::start(id<MTLDevice> device, id<MTLLibrary> library, NSError** e) {
    device_ = device;
    queue_ = [device newCommandQueue];
    queue_.label = @"Painting";
    const auto pipeline = [&](NSString* vertex, NSString* fragment) {
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = fragment;
        d.vertexFunction = [library newFunctionWithName:vertex];
        d.fragmentFunction = [library newFunctionWithName:fragment];
        for (NSUInteger i = 0; i < 3; ++i) d.colorAttachments[i].pixelFormat = kFormats[i];
        return [device newRenderPipelineStateWithDescriptor:d error:e];
    };
    paint_ = pipeline(@"paint_vertex", @"paint_fragment");
    if (paint_) fill_ = pipeline(@"paint_fill_vertex", @"paint_fill_fragment");
    return fill_ != nil;
}

bool FinishPainter::load(const Painting& painting, const PictureLoader& pictures, Sources& out, NSError** e) const {
    const auto picture = [&](const std::shared_ptr<const ImageFile>& file, std::shared_ptr<const ImageFile>& known, id<MTLTexture> __strong& texture) {
        if (file != known) texture = file ? pictures.load(*file, e) : nil;
        known = file;
        return !file || texture;
    };
    if (!picture(painting.marks, out.marks_file, out.marks) || !picture(painting.detail, out.detail_file, out.detail) || !picture(painting.art, out.art_file, out.art)) return false;
    if (painting.shape == out.shape) return true;
    out.shape = painting.shape;
    const PaintShape& s = *painting.shape;
    const auto buffer = [&](const auto& v) { return [device_ newBufferWithBytes:v.data() length:v.size() * sizeof v[0] options:MTLResourceStorageModeShared]; };
    out.vertices = buffer(s.vertices);
    out.zones = s.zones.empty() ? out.vertices : buffer(s.zones);  // Gloves have none, and then nobody looks.
    out.indices = buffer(s.indices);
    out.corners = s.indices.size();
    return true;
}

PaintedSheets FinishPainter::blank_sheets(NSUInteger size) const {
    PaintedSheets sheets;
    for (size_t i = 0; i < 3; ++i) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kFormats[i] width:size height:size mipmapped:NO];
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        sheets[i] = [device_ newTextureWithDescriptor:d];
    }
    return sheets;
}

void FinishPainter::paint_rows(id<MTLCommandBuffer> commands, const Painting& painting, const Sources& sources, const PaintedSheets& sheets, NSUInteger first, NSUInteger last) const {
    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    for (NSUInteger i = 0; i < 3; ++i) {
        d.colorAttachments[i].texture = sheets[i];
        d.colorAttachments[i].loadAction = first == 0 ? MTLLoadActionClear : MTLLoadActionLoad;
        d.colorAttachments[i].clearColor = MTLClearColorMake(0, 0, 0, 0);
        d.colorAttachments[i].storeAction = MTLStoreActionStore;
    }
    const float size = float(painting.size);
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Paint";
    [pass setRenderPipelineState:paint_];
    [pass setCullMode:MTLCullModeNone];  // Mirrored islands lie the other way round.
    [pass setScissorRect:{0, first, NSUInteger(painting.size), last - first}];
    [pass setVertexBuffer:sources.vertices offset:0 atIndex:0];
    [pass setVertexBytes:&painting.rules length:sizeof painting.rules atIndex:1];
    [pass setVertexBuffer:sources.zones offset:0 atIndex:2];
    [pass setFragmentBytes:&painting.rules length:sizeof painting.rules atIndex:1];
    [pass setFragmentBytes:&size length:sizeof size atIndex:3];
    [pass setFragmentTexture:sources.marks atIndex:0];
    [pass setFragmentTexture:sources.detail atIndex:1];
    [pass setFragmentTexture:sources.art ?: sources.marks atIndex:2];  // Without artwork nobody looks at the last one.
    [pass drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:sources.corners indexType:MTLIndexTypeUInt32 indexBuffer:sources.indices indexBufferOffset:0];
    [pass endEncoding];
}

PaintedSheets FinishPainter::finish(id<MTLCommandBuffer> commands, const PaintedSheets& sheets) const {
    PaintedSheets out;
    MTLRenderPassDescriptor* p = [MTLRenderPassDescriptor renderPassDescriptor];
    for (size_t i = 0; i < 3; ++i) {
        const NSUInteger size = sheets[i].width;
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kFormats[i] width:size height:size mipmapped:YES];
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        // Halves the memory. finish_painter_test measures how much of the picture that costs. M2 and later can do this.
        if ([device_ supportsFamily:MTLGPUFamilyApple8]) d.compressionType = MTLTextureCompressionTypeLossy;
        out[i] = [device_ newTextureWithDescriptor:d];
        p.colorAttachments[i].texture = out[i];
        p.colorAttachments[i].loadAction = MTLLoadActionDontCare;
        p.colorAttachments[i].storeAction = MTLStoreActionStore;
    }
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:p];
    pass.label = @"Fill the gaps";
    [pass setRenderPipelineState:fill_];
    for (NSUInteger i = 0; i < 3; ++i) [pass setFragmentTexture:sheets[i] atIndex:i];
    [pass drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [pass endEncoding];
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    for (id<MTLTexture> t : out) [blit generateMipmapsForTexture:t];
    [blit endEncoding];
    return out;
}

std::vector<PaintedSheets> FinishPainter::paint_all(std::span<const std::shared_ptr<const Painting>> paintings, const PictureLoader& pictures, NSError** e) const {
    // A weapon in hand and the same one carried are painted from the same pictures, so those are loaded once for both.
    std::map<const PaintShape*, std::vector<size_t>> by_shape;
    for (size_t i = 0; i < paintings.size(); ++i) by_shape[paintings[i]->shape.get()].push_back(i);
    std::vector<std::vector<size_t>> groups;
    for (auto& [shape, members] : by_shape) groups.push_back(std::move(members));

    std::vector<PaintedSheets> out(paintings.size());
    std::vector<NSError*> problems(groups.size());
    std::atomic<size_t> next = 0;
    PaintedSheets* const sheets = out.data();
    NSError* __strong* const problem = problems.data();
    std::atomic<size_t>* const turn = &next;
    const std::vector<size_t>* const all = groups.data();
    const size_t count = groups.size();
    dispatch_apply(std::min(kPainters, count), DISPATCH_APPLY_AUTO, ^(size_t) {
        std::map<int, PaintedSheets> blanks;  // One of each size, used again and again.
        for (size_t g; (g = (*turn)++) < count;)
            @autoreleasepool {
                NSError* why = nil;
                Sources sources;
                id<MTLCommandBuffer> commands = [this->queue_ commandBuffer];
                bool good = true;
                for (size_t i : all[g]) {
                    const Painting& p = *paintings[i];
                    if (!(good = this->load(p, pictures, sources, &why))) break;
                    if (!blanks.contains(p.size)) blanks[p.size] = this->blank_sheets(NSUInteger(p.size));
                    this->paint_rows(commands, p, sources, blanks[p.size], 0, NSUInteger(p.size));
                    sheets[i] = this->finish(commands, blanks[p.size]);
                }
                if (good) complete(commands, &why);
                problem[g] = why;
            }
    });
    for (NSError* why : problems)
        if (why) {
            if (e) *e = why;
            return {};
        }
    return out;
}

PaintedSheets FinishPainter::paint_gently(const Painting& painting, const PictureLoader& pictures, const std::atomic<bool>& stop, NSError** e) const {
    Sources sources;
    if (!load(painting, pictures, sources, e)) return {};
    const PaintedSheets blank = blank_sheets(NSUInteger(painting.size));
    const NSUInteger size = NSUInteger(painting.size);
    NSUInteger rows = kFewestRows;
    NSError* why = nil;
    for (NSUInteger row = 0; row < size && !why;) {
        if (stop) return {};
        const NSUInteger last = std::min(size, row + rows);
        double took = 0;
        @autoreleasepool {
            id<MTLCommandBuffer> commands = [queue_ commandBuffer];
            paint_rows(commands, painting, sources, blank, row, last);
            complete(commands, &why);
            took = commands.GPUEndTime - commands.GPUStartTime;
        }
        row = last;
        rows = std::max(kFewestRows, NSUInteger(double(rows) * std::clamp(kGentle / std::max(took, 1e-5), 0.25, 2.0)));
        [NSThread sleepForTimeInterval:kRest];
    }
    PaintedSheets out;
    if (!why) @autoreleasepool {
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        out = finish(commands, blank);
        complete(commands, &why);
    }
    if (!why) return out;
    if (e) *e = why;
    return {};
}

size_t FinishPainter::size_of(const PaintedSheets& sheets) {
    size_t bytes = 0;
    for (id<MTLTexture> t : sheets) bytes += t.allocatedSize;
    return bytes;
}

// --- While the scene is drawn ---

struct PaintedImages::Work {
    Work(std::shared_ptr<const FinishPainter> p, const PictureLoader& l) : painter(std::move(p)), pictures(l) {}
    const std::shared_ptr<const FinishPainter> painter;
    const PictureLoader pictures;
    std::atomic<bool> drop = false;  // Whatever is being painted now.
    std::mutex mutex;                // For what follows.
    std::vector<Key> waiting;
    Key now;
    std::vector<std::pair<Key, PaintedSheets>> done;
    bool running = false;

    // Paints whatever waits, one after another.
    void run() {
        for (;;) {
            Key next;
            {
                std::lock_guard lock(mutex);
                running = !waiting.empty();
                if (!running) return;
                next = now = waiting.front();
                waiting.erase(waiting.begin());
                drop = false;
            }
            @autoreleasepool {
                NSError* e = nil;
                const PaintedSheets sheets = painter->paint_gently(*next, pictures, drop, &e);
                if (e) NSLog(@"Could not paint a finish: %@", e.localizedDescription);
                std::lock_guard lock(mutex);
                if (sheets[0] && !drop) done.push_back({next, sheets});
                now = nullptr;
            }
        }
    }
};

PaintedImages::~PaintedImages() {
    if (!work_) return;
    std::lock_guard lock(work_->mutex);
    work_->waiting.clear();
    work_->drop = true;
}

bool PaintedImages::start(std::shared_ptr<const FinishPainter> painter, const PictureLoader& pictures, const Scene& scene, std::vector<id<MTLTexture>>& images, NSError** e) {
    work_ = std::make_shared<Work>(std::move(painter), pictures);
    seen_ = scene.repainted;
    for (const ImageFile& i : scene.images) wanted_.push_back(i.painting);
    shown_ = wanted_;
    asked_ = {shown_.begin(), shown_.end()};
    asked_.erase(nullptr);
    const std::vector<Key> all(asked_.begin(), asked_.end());
    const std::vector<PaintedSheets> sheets = work_->painter->paint_all(all, pictures, e);
    if (sheets.size() != all.size()) return false;
    for (size_t i = 0; i < all.size(); ++i) ready_[all[i]] = sheets[i];
    for (size_t i = 0; i < shown_.size(); ++i)
        if (shown_[i]) images[i] = ready_[shown_[i]][size_t(scene.images[i].sheet)];
    return true;
}

PaintedImages::Change PaintedImages::update(const Scene& scene, std::vector<id<MTLTexture>>& images, std::vector<GpuMaterial>& materials) {
    Change change;
    if (!work_) return change;
    if (seen_ != scene.repainted) {
        seen_ = scene.repainted;
        wanted_materials_ = scene.materials;
        for (size_t i = 0; i < wanted_.size(); ++i) wanted_[i] = scene.images[i].painting;
        std::lock_guard lock(work_->mutex);
        // Whatever nobody wants any more is dropped.
        const std::set<Key> wanted(wanted_.begin(), wanted_.end());
        const auto unwanted = [&](const Key& k) { return !wanted.contains(k) && asked_.erase(k); };
        std::erase_if(work_->waiting, unwanted);
        std::erase_if(work_->done, [&](const auto& entry) { return unwanted(entry.first); });
        if (work_->now && unwanted(work_->now)) work_->drop = true;
        for (const Key& k : wanted)
            if (k && asked_.insert(k).second) work_->waiting.push_back(k);
        if (!work_->running && !work_->waiting.empty()) {
            work_->running = true;
            const std::shared_ptr<Work> work = work_;
            dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{ work->run(); });
        }
    }
    if (shown_ == wanted_) return change;
    {
        std::lock_guard lock(work_->mutex);
        for (auto& [painting, sheets] : work_->done) {
            ready_[painting] = sheets;
            change.added.insert(change.added.end(), sheets.begin(), sheets.end());
        }
        work_->done.clear();
    }
    std::vector<bool> fresh(images.size());
    for (size_t i = 0; i < shown_.size(); ++i) {
        const auto at = shown_[i] == wanted_[i] ? ready_.end() : ready_.find(wanted_[i]);
        if (at == ready_.end()) continue;
        images[i] = at->second[size_t(scene.images[i].sheet)];
        shown_[i] = wanted_[i];
        change.shows = fresh[i] = true;
    }
    if (!change.shows) return change;
    for (size_t m = 0; m < materials.size(); ++m)
        if (const uint32_t image = materials[m].colour_image; image && fresh[image - 1])
            std::copy(std::begin(wanted_materials_[m].shift), std::end(wanted_materials_[m].shift), std::begin(materials[m].shift));
    // Let go of what no image uses any more.
    std::set<Key> used(shown_.begin(), shown_.end());
    used.insert(wanted_.begin(), wanted_.end());
    std::erase_if(asked_, [&](const Key& k) { return !used.contains(k); });
    std::erase_if(ready_, [&](const auto& entry) {
        if (used.contains(entry.first)) return false;
        change.removed.insert(change.removed.end(), entry.second.begin(), entry.second.end());
        return true;
    });
    return change;
}

}  // namespace ph
