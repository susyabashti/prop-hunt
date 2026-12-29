// Paints weapons and gloves on the graphics chip, and compares them with the same rules worked out on the processor.
//   finish_painter_test SHADERS CONTENT [--match] [--pictures FOLDER]
// --match also times everything that a match needs. --pictures saves what was painted.
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <string>
#include <thread>

#include "metal/finish_painter.h"
#include "metal/scene_images.h"
#include "play/armory.h"
#include "scene/puppet.h"
#include "sim/weapons.h"
#include "tests/slow_paint.h"

using namespace ph;

namespace {

int failures = 0;
#define CHECK(condition, ...) ((condition) ? void() : (++failures, printf("FAILED: "), printf(__VA_ARGS__), printf("\n"), void()))

using Clock = std::chrono::steady_clock;
double seconds_since(Clock::time_point t) { return std::chrono::duration<double>(Clock::now() - t).count(); }

// The bytes of one version of a picture, red first.
std::vector<uint8_t> read_back(id<MTLCommandQueue> queue, id<MTLTexture> t, NSUInteger level) {
    const NSUInteger w = std::max<NSUInteger>(1, t.width >> level), h = std::max<NSUInteger>(1, t.height >> level);
    id<MTLBuffer> bytes = [queue.device newBufferWithLength:w * h * 4 options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    id<MTLBlitCommandEncoder> copy = [commands blitCommandEncoder];
    [copy copyFromTexture:t sourceSlice:0 sourceLevel:level sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1) toBuffer:bytes destinationOffset:0
        destinationBytesPerRow:w * 4 destinationBytesPerImage:w * h * 4];
    [copy endEncoding];
    [commands commit];
    [commands waitUntilCompleted];
    const auto* from = static_cast<const uint8_t*>(bytes.contents);
    std::vector<uint8_t> out(from, from + w * h * 4);
    if (t.pixelFormat == MTLPixelFormatBGRA8Unorm || t.pixelFormat == MTLPixelFormatBGRA8Unorm_sRGB)
        for (size_t i = 0; i < out.size(); i += 4) std::swap(out[i], out[i + 2]);
    return out;
}

// A picture as the graphics chip has it, for painting on the processor.
TestPicture same_picture(id<MTLCommandQueue> queue, const PictureLoader& pictures, const std::shared_ptr<const ImageFile>& file) {
    TestPicture out;
    if (!file) return out;
    NSError* e = nil;
    id<MTLTexture> t = pictures.load(*file, &e);
    CHECK(t, "could not read %s", file->name.c_str());
    for (NSUInteger level = 0; t && level < std::min<NSUInteger>(t.mipmapLevelCount, 5); ++level) {
        const std::vector<uint8_t> bytes = read_back(queue, t, level);
        TestPicture p;
        p.width = int(t.width >> level), p.height = int(t.height >> level);
        p.colour = file->colour;
        p.texels.clear();
        for (size_t i = 0; i < bytes.size(); i += 4) p.texels.insert(p.texels.end(), {bytes[i], bytes[i + 1], bytes[i + 2]});
        if (level) out.smaller.push_back(std::move(p));
        else out = std::move(p);
    }
    return out;
}

void save(const std::string& path, const std::vector<uint8_t>& bytes, size_t size) {
    std::vector<uint8_t> opaque = bytes;
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef context = CGBitmapContextCreate(opaque.data(), size, size, 8, size * 4, space, uint32_t(kCGImageAlphaNoneSkipLast));
    CGImageRef image = CGBitmapContextCreateImage(context);
    CGImageDestinationRef out = CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:@(path.c_str())], (__bridge CFStringRef)UTTypePNG.identifier, 1, nullptr);
    CHECK(out, "could not write %s", path.c_str());
    if (out) {
        CGImageDestinationAddImage(out, image, nullptr);
        CHECK(CGImageDestinationFinalize(out), "could not write %s", path.c_str());
        CFRelease(out);
    }
    CGImageRelease(image);
    CGContextRelease(context);
    CGColorSpaceRelease(space);
}

struct Example {
    const char* weapon;
    SkinChoice skin;
    bool gloves = false;
    const char* hunter = "marshal";
};
// Every kind of finish and of glove, from new to worn out.
const Example kExamples[] = {
    {"mp5", {}}, {"ak-47", {"krakens-toll", 0.05f}}, {"m4a1-s", {"sapphire", 0.02f}}, {"karambit", {"sea-opal", 0.1f}}, {"desert-eagle", {"clockmaker", 0.25f}},
    {"mallet", {"harbor-copper", 0.1f, 137}}, {"remington-870", {"shard", 0.86f}}, {"karambit", {"quench-blue", 0.02f, 412}}, {"ak-47", {"plaza-tile", 0.4f}},
    {"mp5", {"", 0.1f}, true, "nonna"}, {"mp5", {"kraken-gloves", 0.05f}, true}, {"mp5", {"maestro-gloves", 0.3f}, true},
};

std::shared_ptr<const Painting> painting_of(const std::string& content, const Example& look) {
    std::string error;
    const auto model = first_person_weapon(content, find_weapon(look.weapon), look.gloves ? SkinChoice{} : look.skin, look.gloves ? look.skin : SkinChoice{}, look.hunter, error);
    CHECK(model, "%s", error.c_str());
    if (!model) return nullptr;
    for (const ModelPart& p : model->parts)
        if (p.material >= 0 && (p.name == "left-glove") == look.gloves)
            if (const uint32_t image = model->materials[size_t(p.material)].values.colour_image; image && model->images[image - 1].painting) return model->images[image - 1].painting;
    CHECK(false, "%s has nothing painted", look.weapon);
    return nullptr;
}

// Compares a few rows, because the processor is slow. Returns how long the graphics chip took.
void compare(id<MTLCommandQueue> queue, const FinishPainter& painter, const PictureLoader& pictures, const std::string& content, const Example& look, const std::string& folder) {
    const auto painting = painting_of(content, look);
    if (!painting) return;
    const std::string name = std::string(look.gloves ? "gloves" : look.weapon) + " " + (look.skin.id.empty() ? "plain" : look.skin.id);
    NSError* e = nil;
    const auto began = Clock::now();
    const std::vector<PaintedSheets> made = painter.paint_all({&painting, 1}, pictures, &e);
    const double took = seconds_since(began);
    CHECK(made.size() == 1, "%s: %s", name.c_str(), e.localizedDescription.UTF8String);
    if (made.size() != 1) return;
    std::vector<uint8_t> sheets[3];
    const char* const kinds[3] = {"colour", "surface", "normal"};
    for (size_t i = 0; i < 3; ++i) {
        sheets[i] = read_back(queue, made[0][i], 0);
        std::string path = folder + "/" + name + " " + kinds[i] + ".png";
        std::replace(path.begin() + long(folder.size()), path.end(), ' ', '-');
        if (!folder.empty()) save(path, sheets[i], size_t(painting->size));
    }

    constexpr int kThreads = 4, kEach = 12;
    const TestPicture marks = same_picture(queue, pictures, painting->marks), detail = same_picture(queue, pictures, painting->detail), art = same_picture(queue, pictures, painting->art);
    TestPainting strips[kThreads];
    std::vector<std::thread> workers;
    const size_t size = size_t(painting->size);
    for (int t = 0; t < kThreads; ++t)
        workers.emplace_back([&, t] {
            TestPainting& s = strips[t];
            s.size = painting->size;
            s.first = painting->size * (2 * t + 1) / (2 * kThreads);  // Spread over the picture.
            s.texels.resize(size * kEach), s.normals.resize(size * kEach), s.covered.resize(size * kEach);
            paint_slowly(painting->rules, *painting->shape, marks, detail, art, s, s.first, s.first + kEach);
        });
    for (std::thread& w : workers) w.join();

    size_t texels = 0, far = 0;
    double off[3] = {};
    const auto byte = [](float v) { return saturate(v) * 255; };
    const auto srgb = [&](float v) { return byte(v <= 0.0031308f ? v * 12.92f : 1.055f * pow(v, 1 / 2.4f) - 0.055f); };
    for (const TestPainting& s : strips)
        for (size_t i = 0; i < s.texels.size(); ++i) {
            // Along the edge of an island either side may be right about which triangle a texel belongs to.
            if (i % size == 0 || i % size == size - 1 || !s.covered[i] || !s.covered[i - 1] || !s.covered[i + 1]) continue;
            const Painted& p = s.texels[i];
            const float3 n = s.normals[i] * 0.5f + float3(0.5f);
            const float right[3][4] = {{srgb(p.colour.x), srgb(p.colour.y), srgb(p.colour.z), byte(p.shift)}, {byte(p.open), byte(p.rough), byte(p.metal), byte(p.coat)},
                                       {byte(n.x), byte(n.y), byte(n.z), byte(p.coat_rough)}};
            float worst = 0;
            for (size_t k = 0; k < 3; ++k)
                for (size_t c = 0; c < 4; ++c) {
                    const float d = abs(float(sheets[k][(size_t(s.first) * size + i) * 4 + c]) - right[k][c]);
                    off[k] += double(d) / 4;
                    worst = max(worst, d);
                }
            ++texels;
            far += worst > 24;
        }
    const double n = double(std::max<size_t>(texels, 1)), far_share = double(far) / n;
    printf("%-28s painted and loaded in %4.0f ms, %3.0f MB. Off by %.2f %.2f %.2f of 255 in colour, surface and normal, %.2f%% far off, of %zu texels\n", name.c_str(), took * 1000,
           double(FinishPainter::size_of(made[0])) / 1048576, off[0] / n, off[1] / n, off[2] / n, far_share * 100, texels);
    CHECK(texels > 2000, "%s: only %zu texels were compared", name.c_str(), texels);
    CHECK(off[0] / n < 1.5 && off[1] / n < 1.5 && off[2] / n < 2 && far_share < 0.02, "%s does not look the way the rules say", name.c_str());
}

// Changes finishes as a match does while it is drawn.
void finishes_change_later(const std::shared_ptr<FinishPainter>& painter, const PictureLoader& pictures, const std::string& content) {
    Scene scene;
    std::string error;
    const auto small = [&](const char* finish) {  // Small, because only the order of things matters here.
        const auto known = painting_of(content, {"karambit", {finish, 0.1f}});
        auto p = std::make_shared<Painting>(known ? *known : Painting());
        p->size = 128;
        return p;
    };
    const std::shared_ptr<const Painting> plain = small(""), ruby = small("ruby"), pearl = small("sea-opal"), shard = small("shard");
    if (failures) return;
    const auto wear = [&](size_t set, const std::shared_ptr<const Painting>& p, float shift) {
        for (size_t i = 0; i < 3; ++i) scene.images[set * 3 + i].painting = p;
        scene.materials[set].shift[0] = {0, 0, 0, shift};
    };
    for (uint32_t set = 0; set < 2; ++set) {
        for (int sheet = 0; sheet < 3; ++sheet) scene.images.push_back({"", {}, sheet == 0, plain, sheet});
        GpuMaterial m = {};
        m.colour_image = set * 3 + 1, m.surface_image = set * 3 + 2, m.normal_image = set * 3 + 3;
        scene.materials.push_back(m);
    }
    std::vector<id<MTLTexture>> images(6);
    std::vector<GpuMaterial> materials = scene.materials;
    SceneImages painted;
    NSError* e = nil;
    CHECK(painted.start(painter->device(), painter, pictures, scene, images, &e), "the first finishes were not painted: %s", e.localizedDescription.UTF8String);
    CHECK(images[0] && images[0] == images[3] && images[0] != images[1], "two equal finishes were painted twice");
    CHECK(!painted.update(scene, images, materials).shows, "something changed by itself");

    const std::vector<id<MTLTexture>> before = images;
    const auto wait = [&] {
        for (const auto began = Clock::now(); seconds_since(began) < 60; [NSThread sleepForTimeInterval:0.002])
            if (SceneImages::Change c = painted.update(scene, images, materials); c.shows) return c;
        CHECK(false, "a new finish never came");
        return SceneImages::Change();
    };
    wear(1, ruby, PH_SHIFT_CANDY);
    ++scene.repainted;
    CHECK(!painted.update(scene, images, materials).shows && images == before && materials[1].shift[0].w == 0, "the old finish did not stay until the new one was ready");
    SceneImages::Change c = wait();
    CHECK(images[0] == before[0] && images[3] != before[3] && images[4] != before[4] && images[5] != before[5], "the wrong pictures changed");
    CHECK(materials[1].shift[0].w == PH_SHIFT_CANDY && materials[0].shift[0].w == 0, "the colours did not come with the pictures");
    CHECK(c.added.size() == 3 && c.removed.empty(), "%zu pictures came and %zu went", c.added.size(), c.removed.size());

    // One that is there already is shared at once.
    wear(0, ruby, PH_SHIFT_CANDY);
    ++scene.repainted;
    c = painted.update(scene, images, materials);
    CHECK(c.shows && images[0] == images[3] && c.added.empty() && c.removed.size() == 3 && materials[0].shift[0].w == PH_SHIFT_CANDY, "a finish that was there was not shared");

    // Of two changes in a row, only the last one shows. And one taken back changes nothing.
    wear(1, shard, 0);
    ++scene.repainted;
    painted.update(scene, images, materials);
    wear(1, pearl, PH_SHIFT_PEARL);
    ++scene.repainted;
    c = wait();
    CHECK(materials[1].shift[0].w == PH_SHIFT_PEARL && images[0] != images[3], "the last choice did not win");
    wear(0, shard, 0);
    ++scene.repainted;
    painted.update(scene, images, materials);
    wear(0, ruby, PH_SHIFT_CANDY);
    ++scene.repainted;
    for (int i = 0; i < 100; ++i, [NSThread sleepForTimeInterval:0.002]) CHECK(!painted.update(scene, images, materials).shows, "a finish that was taken back came anyway");
    wear(0, shard, 0);
    ++scene.repainted;
    wait();
    CHECK(materials[0].shift[0].w == 0 && images[0] != images[3], "a finish that was taken back cannot be chosen again");
    printf("Finishes change while the scene is drawn\n");
}

// What nobody sees is only kept small, whether it comes from a file or is painted.
void pictures_rest(const std::shared_ptr<FinishPainter>& painter, const std::string& content) {
    NSFileManager* files = NSFileManager.defaultManager;
    NSURL* folder = [[NSURL fileURLWithPath:NSTemporaryDirectory()] URLByAppendingPathComponent:NSUUID.UUID.UUIDString];
    NSURL *models = [folder URLByAppendingPathComponent:@"models"], *packed = [folder URLByAppendingPathComponent:@"packed"];
    [files createDirectoryAtURL:models withIntermediateDirectories:YES attributes:nil error:nil];
    [files copyItemAtURL:[NSURL fileURLWithPath:@((content + "/props/village/hand-bell.glb").c_str())] toURL:[models URLByAppendingPathComponent:@"bell.glb"] error:nil];
    CHECK(pack_pictures(models, nil, packed), "the pictures were not compressed");
    const PictureLoader pictures(painter->device(), packed);
    std::string error;
    const std::shared_ptr<const Model> bell = load_model(content + "/props/village/hand-bell.glb", error), knife = carried_weapon(content, 5, {}, error);
    CHECK(bell && knife, "%s", error.c_str());
    if (failures) return;
    Scene scene;
    const uint32_t all[] = {add_model(scene, bell), add_model(scene, knife)};
    const uint32_t blank = uint32_t(scene.images.size());
    scene.images.push_back({});  // For a painting that comes later.
    const auto rest = [&](bool resting) {
        for (uint32_t m : all) rest_model(scene, m, resting);
    };
    rest(true);
    std::vector<id<MTLTexture>> images;
    std::vector<GpuMaterial> materials = scene.materials;
    SceneImages shown;
    NSError* e = nil;
    CHECK(shown.start(painter->device(), painter, pictures, scene, images, &e), "no pictures: %s", e.localizedDescription.UTF8String);
    const auto widest = [&] {
        NSUInteger w = 0;
        for (id<MTLTexture> t : images) w = std::max(w, t.width);
        return int(w);
    };
    const auto wait = [&] {
        std::pair<size_t, size_t> moved;
        for (const auto began = Clock::now(); seconds_since(began) < 60; [NSThread sleepForTimeInterval:0.002]) {
            const SceneImages::Change c = shown.update(scene, images, materials);
            moved.first += c.added.size(), moved.second += c.removed.size();
            if (shown.settled(scene)) return moved;
        }
        CHECK(false, "the pictures never came");
        return moved;
    };
    CHECK(widest() <= 128 && images[blank].width == 1 && !shown.in_full(scene, 0) && !shown.in_full(scene, blank), "pictures of %d texels that nobody sees", widest());
    rest(false);
    CHECK(!shown.in_full(scene, 0), "a small picture counts as a full one");
    auto [came, went] = wait();
    CHECK(widest() == 1024 && came == blank && went == blank, "%d texels, %zu pictures came and %zu went", widest(), came, went);
    for (uint32_t i = 0; i < blank; ++i) CHECK(shown.in_full(scene, i), "picture %u is still small", i);
    rest(true), rest(false);
    std::tie(came, went) = wait();
    CHECK(came == 0 && went == 0 && widest() == 1024, "a rest too short to notice moved %zu pictures", came);
    rest(true);
    std::tie(came, went) = wait();
    CHECK(widest() <= 128 && came == blank && went == blank, "%d texels while everything rests", widest());
    scene.images[blank].painting = scene.images[blank - 1].painting;
    ++scene.repainted;
    wait();
    CHECK(shown.in_full(scene, blank) && images[blank].width == 1024 && widest() == 1024 && !shown.in_full(scene, blank - 1), "a painting that came later does not show");
    [files removeItemAtURL:folder error:nil];
    printf("Pictures that nobody sees are kept small\n");
}

// The seven weapons in the player's hands with their gloves, and the seven that others carry.
void time_a_match(const FinishPainter& painter, const PictureLoader& pictures, const std::string& content) {
    const char* const finishes[] = {"krakens-toll", "sapphire", "sea-opal", "clockmaker", "harbor-copper", "shard", "quench-blue"};
    std::vector<std::shared_ptr<const Painting>> all;
    std::string error;
    for (int w = 0; w < int(weapon_table().size()); ++w)
        for (const auto& model : {first_person_weapon(content, w, {finishes[w], 0.1f}, {"kraken-gloves", 0.1f}, "marshal", error), carried_weapon(content, w, {}, error)})
            for (const ImageFile& i : model ? model->images : std::vector<ImageFile>())
                if (i.painting && std::find(all.begin(), all.end(), i.painting) == all.end()) all.push_back(i.painting);
    NSError* e = nil;
    auto began = Clock::now();
    const std::vector<PaintedSheets> made = painter.paint_all(all, pictures, &e);
    CHECK(made.size() == all.size(), "a match could not be painted: %s", e.localizedDescription.UTF8String);
    size_t bytes = 0;
    for (const PaintedSheets& s : made) bytes += FinishPainter::size_of(s);
    printf("A match: %zu paintings in %.2f s, %.0f MB\n", all.size(), seconds_since(began), double(bytes) / 1048576);
    began = Clock::now();
    const std::atomic<bool> never = false;
    CHECK(!all.empty() && painter.paint_gently(*all[0], pictures, never, &e)[0], "one could not be painted during a match: %s", e.localizedDescription.UTF8String);
    printf("One more during the match: %.2f s\n", seconds_since(began));
}

}  // namespace

int main(int argc, char** argv) {
    @autoreleasepool {
        std::string folder;
        bool match = false;
        for (int i = 3; i < argc; ++i) {
            if (std::string(argv[i]) == "--match") match = true;
            if (std::string(argv[i]) == "--pictures" && i + 1 < argc) folder = argv[i + 1];
        }
        if (argc < 3) return fprintf(stderr, "finish_painter_test SHADERS CONTENT [--match] [--pictures FOLDER]\n"), 2;
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (![device supportsFamily:MTLGPUFamilyApple5]) {
            printf("Nothing was painted, because this machine has no Apple GPU.\n");
            return 77;  // ctest calls this skipped.
        }
        NSError* e = nil;
        id<MTLLibrary> library = [device newLibraryWithURL:[NSURL fileURLWithPath:@(argv[1])] error:&e];
        const auto painter = std::make_shared<FinishPainter>();
        if (!library || !painter->start(device, library, &e)) return printf("FAILED: %s\n", e.localizedDescription.UTF8String), 1;
        const std::string content = argv[2];
        const PictureLoader pictures(device, [NSURL fileURLWithPath:NSTemporaryDirectory()]);
        id<MTLCommandQueue> queue = [device newCommandQueue];
        printf("On %s\n", device.name.UTF8String);
        for (const Example& look : kExamples)
            @autoreleasepool { compare(queue, *painter, pictures, content, look, folder); }
        @autoreleasepool { finishes_change_later(painter, pictures, content); }
        @autoreleasepool { pictures_rest(painter, content); }
        if (match) @autoreleasepool { time_a_match(*painter, pictures, content); }
        printf(failures ? "%d failed\n" : "All finishes are painted as the rules say\n", failures);
        return failures ? 1 : 0;
    }
}
