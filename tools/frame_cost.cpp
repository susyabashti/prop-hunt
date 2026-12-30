// What a match asks of the processor in each frame, without drawing it: the time, and how often it asks for memory.
// Judge a change by its slowest frames. A match is the same every time, so each frame's time is the quickest of a few
// runs, which leaves out what other programs did meanwhile. The number at the end stands for everything that was on
// show. As long as it stays the same, a change made nothing look or play differently.
// Usage: frame_cost [map] [hunter|prop] [runs] [content folder] [how many of the slowest frames to list]
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
#include <thread>
#include <vector>

#include "play/rehearsal.h"

namespace {
// Only the thread that plays counts. Others load models and may take their time.
thread_local size_t asked = 0, asked_bytes = 0;

void* take(size_t bytes, size_t align) {
    ++asked, asked_bytes += bytes;
    void* p = nullptr;
    if (align <= alignof(std::max_align_t)) p = std::malloc(bytes ? bytes : 1);
    else if (posix_memalign(&p, align, bytes) != 0) p = nullptr;
    if (!p) throw std::bad_alloc();
    return p;
}
}  // namespace

void* operator new(size_t n) { return take(n, 0); }
void* operator new[](size_t n) { return take(n, 0); }
void* operator new(size_t n, std::align_val_t a) { return take(n, size_t(a)); }
void* operator new[](size_t n, std::align_val_t a) { return take(n, size_t(a)); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t) noexcept { std::free(p); }
void operator delete(void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete[](void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete(void* p, size_t, std::align_val_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t, std::align_val_t) noexcept { std::free(p); }

using namespace ph;
using Clock = std::chrono::steady_clock;

namespace {

struct Seen {
    uint64_t value = 14695981039346656037ull;
    void add(const void* data, size_t bytes) {
        const auto* p = static_cast<const unsigned char*>(data);
        for (size_t i = 0; i < bytes; ++i) value = (value ^ p[i]) * 1099511628211ull;
    }
    void add(const Scene& s, const CameraPose& c) {
        const float camera[] = {c.position.x, c.position.y, c.position.z, c.yaw, c.pitch, c.roll, c.field_of_view};
        add(camera, sizeof camera);
        for (size_t i = s.still_count(); i < s.instances.size(); ++i) {
            const Instance& one = s.instances[i];
            const uint32_t what[] = {one.shown, one.mesh, one.material, one.transparent, one.cutout, one.casts_shadow};
            if (!one.shown) continue;
            add(what, sizeof what), add(&one.transform, sizeof one.transform), add(&one.fade, sizeof one.fade), add(&one.struck, sizeof one.struck);
        }
        const auto list = [&](const auto& v) { add(v.data(), v.size() * sizeof v[0]); };
        list(s.bones), list(s.sprites), list(s.flashes), list(s.pushes), list(s.brushes);
    }
};

struct Frame {
    double ms = 1e9, first_ms = 0;
    size_t asked = 0, bytes = 0;
    const char* after = "start";
};

double at(std::vector<double> all, double part) {
    if (all.empty()) return 0;
    std::sort(all.begin(), all.end());
    return all[size_t(double(all.size() - 1) * part)];
}

}  // namespace

int main(int argc, char** argv) {
    const std::string name = argc > 1 ? argv[1] : "village", side = argc > 2 ? argv[2] : "prop", content = argc > 4 ? argv[4] : PH_CONTENT;
    const int runs = argc > 3 ? std::max(1, std::atoi(argv[3])) : 3, list = argc > 5 ? std::atoi(argv[5]) : 5;
    int map = 0;
    while (map < kMapCount && name != map_folder(MapId(map))) ++map;
    if (map == kMapCount || (side != "prop" && side != "hunter")) return fprintf(stderr, "frame_cost [map] [hunter|prop] [runs] [content folder] [list]\n"), 1;

    std::vector<Frame> frames;
    uint64_t shown = 0;
    bool same = true;
    for (int run = 0; run < runs; ++run) {
        Scene scene;
        std::string error;
        Kit you;
        you.outfit.hunter = "marshal";
        const std::unique_ptr<MatchScene> show = MatchScene::create(content, MapId(map), &you, scene, error);
        if (!show) return fprintf(stderr, "%s\n", error.c_str()), 1;
        std::this_thread::sleep_for(std::chrono::milliseconds(200));  // Whatever is still loading.
        Seen seen;
        size_t n = 0;
        const char* after = "start";
        size_t asked_then = asked, bytes_then = asked_bytes;
        Clock::time_point then = Clock::now();
        const bool played = rehearse(content, MapId(map), side == "prop" ? Team::kProps : Team::kHunters, scene, *show, [&](const Session&, const char* moment) {
            const double ms = std::chrono::duration<double, std::milli>(Clock::now() - then).count();
            const size_t count = asked - asked_then, bytes = asked_bytes - bytes_then;
            if (n == frames.size()) frames.emplace_back();
            Frame& f = frames[n++];
            f.ms = std::min(f.ms, ms);
            if (run == 0) f.first_ms = ms, f.asked = count, f.bytes = bytes, f.after = after;
            if (moment) after = moment;
            seen.add(scene, show->camera());
            asked_then = asked, bytes_then = asked_bytes, then = Clock::now();
        }, error, [](const Scene&, uint32_t) { return true; });
        if (!played) return fprintf(stderr, "%s\n", error.c_str()), 1;
        if (run == 0) shown = seen.value;
        same &= shown == seen.value;
    }

    if (frames.size() < 2) return 1;
    std::vector<double> ms, first, counts;
    double sum = 0, asks = 0, bytes = 0;
    // The first frame begins with opening the match.
    for (size_t i = 1; i < frames.size(); ++i) {
        ms.push_back(frames[i].ms), first.push_back(frames[i].first_ms), counts.push_back(double(frames[i].asked));
        sum += frames[i].ms, asks += double(frames[i].asked), bytes += double(frames[i].bytes);
    }
    const double n = double(ms.size());
    printf("%-9s %-6s  %6zu frames  ms: %.3f average, %.3f at 99%%, %.3f worst (%.3f in the first run)  memory asked for: %.0f times a frame, %.0f at 99%%, %.0f at most, %.0f KB a frame  shown: %016llx%s\n",
           name.c_str(), side.c_str(), ms.size(), sum / n, at(ms, 0.99), at(ms, 1), at(first, 1), asks / n, at(counts, 0.99), at(counts, 1), bytes / n / 1024, (unsigned long long)shown, same ? "" : "  DIFFERS FROM RUN TO RUN");
    std::vector<size_t> slowest;
    for (size_t i = 1; i < frames.size(); ++i) slowest.push_back(i);
    std::sort(slowest.begin(), slowest.end(), [&](size_t a, size_t b) { return frames[a].ms > frames[b].ms; });
    for (size_t i = 0; i < slowest.size() && int(i) < list; ++i) {
        const Frame& f = frames[slowest[i]];
        printf("    frame %5zu  %6.3f ms  %5zu times, %6.0f KB  after %s\n", slowest[i], f.ms, f.asked, double(f.bytes) / 1024, f.after);
    }
    return 0;
}
