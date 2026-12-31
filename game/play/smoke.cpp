#include "play/smoke.h"

#include <algorithm>
#include <array>
#ifndef __wasm__  // The page where effects are approved has no threads.
#include <condition_variable>
#include <mutex>
#include <thread>
#endif

namespace ph {
namespace {

constexpr float kStep = 1.f / 60;
constexpr int kMostCells = 40000;
constexpr int kSwirls = 20;        // How often the pressure is evened out in each step.
constexpr float kReaches = 0.14f;  // Seconds that a burst pushes for.

struct Touch {
    float3 from, to, velocity;
    float radius = 0;
    bool pierces = false;
};

float gets_through(float hidden) { return 1 / (1 + hidden * (1.f / 3)); }  // See `beyond` in render/cloud.h.

}  // namespace

// --- One cloud ---

class Smoke::Cloud {
public:
    Cloud(const SmokeBurst& b, const Solid& solid, uint32_t seed);
    void step();
    // The moment `part` of the way from the last step but one to the last.
    void show(float part, float3 to_sun, SmokeCloud& out);

    float clock = 0;                // How old it is on the screen.
    float worked_out = 0;           // How far the steps have got.
    float gone_at;
    std::vector<Touch> touches;     // For the next step.
    bool waits = false, busy = false;  // For Helpers.
    std::shared_ptr<SmokeCloud> shown[2] = {std::make_shared<SmokeCloud>(), std::make_shared<SmokeCloud>()};
    int next = 0;

private:
    // What the air carries along lies together, because it is always needed together.
    struct Cell {
        float4 flow;   // How fast the air goes, and how much smoke is in it.
        float4 moved;  // How far it has come. The noise moves with it.
    };
    size_t index(int x, int y, int z) const { return size_t((z * high_ + y) * across_ + x); }
    float3 place(int x, int y, int z) const { return low_ + float3(float(x) + 0.5f, float(y) + 0.5f, float(z) + 0.5f) * cell_; }
    template <typename Use> void inside(Use use) const {
        for (int z = 1; z < deep_ - 1; ++z)
            for (int y = 1; y < high_ - 1; ++y) use(index(1, y, z), size_t(across_ - 2));
    }
    void push();
    void curl();
    void even_out();
    void carry();
    void touch(const Touch& t);
    void light_from(float3 way, const std::vector<float>& smoke, std::vector<float>& out);

    SmokeBurst burst_;
    float3 low_;
    float cell_, dense_;
    int across_, high_, deep_;
    std::vector<Cell> now_, before_, next_;
    std::vector<float> open_, blocked_, swells_, pressure_, other_, wants_, turn_[4], lit_[2];
    float seed_;
};

Smoke::Cloud::Cloud(const SmokeBurst& b, const Solid& solid, uint32_t seed) : gone_at(b.gone_at), burst_(b), seed_(float(seed % 97) * 0.37f) {
    const float3 reach = b.half + float3(b.room, b.room * mix(0.85f, 0.45f, b.along_ground), b.room);
    float3 low = b.middle - reach, up = b.middle + reach + float3(0, b.room * 0.2f, 0);
    // Nothing is needed far below the floor.
    for (float y = b.middle.y - b.half.y * 0.5f; y > low.y; y -= 0.04f)
        if (solid && solid({b.middle.x, y, b.middle.z})) low.y = y - 0.02f;
    const float3 size = up - low;
    cell_ = max(std::cbrt(size.x * size.y * size.z / float(kMostCells)), 0.02f);
    low.y -= cell_ * 1.5f;
    across_ = int(size.x / cell_) + 1, high_ = int(size.y / cell_) + 3, deep_ = int(size.z / cell_) + 1;
    low_ = low;
    const float mean = (b.half.x + b.half.y + b.half.z) / 3;
    dense_ = b.thick / mean;

    const size_t n = size_t(across_) * size_t(high_) * size_t(deep_);
    now_.resize(n), next_.resize(n);
    open_.assign(n, 1);
    for (auto* v : {&blocked_, &swells_, &pressure_, &other_, &wants_, &turn_[0], &turn_[1], &turn_[2], &turn_[3], &lit_[0], &lit_[1]}) v->assign(n, 0);

    const uint8_t* noise = cloud_noise().data();
    const float3 shift = seed_ * float3(0.71f, 0.37f, 0.53f) + 50.f;
    const auto lumps = [&](float3 at) {
        at = (at + shift) * float(PH_CLOUD_NOISE);
        constexpr int kLast = PH_CLOUD_NOISE - 1;
        return float(noise[size_t((((int(at.z) & kLast) * PH_CLOUD_NOISE + (int(at.y) & kLast)) * PH_CLOUD_NOISE + (int(at.x) & kLast)) * 2)]) * (1.f / 255);
    };
    const float scale = 0.45f / mean;  // Everything about a burst is as large as the cloud is.
    for (int z = 1; z < deep_ - 1; ++z)
        for (int y = 1; y < high_ - 1; ++y)
            for (int x = 1; x < across_ - 1; ++x) {
                const size_t i = index(x, y, z);
                const float3 at = place(x, y, z);
                if (solid && solid(at)) {
                    open_[i] = 0;
                    continue;
                }
                const float3 off = at - b.middle, in = off / (b.half * 1.30f);
                const float r = std::cbrt(abs(in.x * in.x * in.x) + abs(in.y * in.y * in.y) + abs(in.z * in.z * in.z));
                if (r > 1.9f) continue;
                Cell& c = now_[i];
                const float3 q = off * scale;
                // Round lumps, large and small, from the first moment on.
                const float lump = saturate((lumps(q * 0.30f) * 0.72f + lumps(q * 0.74f + 0.37f) * 0.28f - 0.30f) * 2.2f);
                c.flow.w = 1 - smoothstep(0.80f, 1.50f, r + 0.28f - lump * 0.75f);
                swells_[i] = max(0.f, 1 - r * 0.75f) * max(0.f, (lumps(q * 0.36f + 0.11f) - 0.36f) * 5);
                // Here and there it shoots out further, and everywhere it is unruly.
                float3 way(off.x, (off.y + b.half.y * 0.3f) * 0.8f, off.z);
                way.y *= 1 - b.along_ground;
                way = way / max(length(way), 1e-3f);
                const float jet = saturate((lumps(way * 0.23f + 0.61f) - 0.35f) * 3.2f), whole = saturate(1.35f - r);
                const auto uneven = [&](float3 a, float3 other) { return lumps(q * 0.8f + a) - lumps(q * 0.8f + other); };
                const float3 unruly(uneven(float3(0.3f), {0.5f, 0.1f, 0.7f}), uneven({0.2f, 0.8f, 0.4f}, {0.9f, 0.3f, 0.15f}), uneven({0.35f, 0.55f, 0.95f}, {0.75f, 0.65f, 0.05f}));
                const float3 v = (way * ((0.25f + 2.6f * jet * jet) * saturate(r * 1.4f)) + unruly * 2.6f) * (b.force * whole);
                c.flow = float4(v, c.flow.w);
            }
    inside([&](size_t first, size_t count) {
        const size_t row = size_t(across_), layer = row * size_t(high_);
        for (size_t i = first; i < first + count; ++i) blocked_[i] = 6 - (open_[i - 1] + open_[i + 1] + open_[i - row] + open_[i + row] + open_[i - layer] + open_[i + layer]);
    });
    before_ = now_;
    // The first moment shows the burst already on its way.
    step();
}

void Smoke::Cloud::touch(const Touch& t) {
    const float3 way = t.to - t.from;
    const float far2 = max(dot(way, way), 1e-6f), reach = max(t.radius, cell_ * 1.1f);
    for (int z = 1; z < deep_ - 1; ++z)
        for (int y = 1; y < high_ - 1; ++y)
            for (int x = 1; x < across_ - 1; ++x) {
                const float3 at = place(x, y, z), off = at - (t.from + way * saturate(dot(at - t.from, way) / far2));
                const float r2 = dot(off, off) / (reach * reach);
                if (r2 >= 1) continue;
                const float much = (1 - r2) * (1 - r2);
                float4& flow = now_[index(x, y, z)].flow;
                if (t.pierces) {
                    const float3 out = off / max(length(off), 1e-3f) * (1.4f * much) + way * (1.2f * much / sqrt(far2));
                    flow = float4(flow.xyz() + out, flow.w * (1 - 0.8f * much));
                } else {
                    flow = float4(mix(flow.xyz(), t.velocity, 0.6f * much), flow.w);
                }
            }
}

// The burst itself: the smoke swells from the inside, and new smoke fills it up.
void Smoke::Cloud::push() {
    const float strength = worked_out < kReaches ? (1 - 0.7f * worked_out / kReaches) * burst_.swells * 26 : 0.f;
    for (size_t i = 0; i < wants_.size(); ++i) wants_[i] = swells_[i] * strength;
}

// A coarse grid loses the small swirls. This finds where the air turns, and helps it on.
void Smoke::Cloud::curl() {
    const size_t row = size_t(across_), layer = row * size_t(high_);
    const float per = 0.5f / cell_;
    inside([&](size_t first, size_t count) {
        const Cell* c = now_.data();
        for (size_t i = first; i < first + count; ++i) {
            const float x = (c[i + row].flow.z - c[i - row].flow.z - c[i + layer].flow.y + c[i - layer].flow.y) * per;
            const float y = (c[i + layer].flow.x - c[i - layer].flow.x - c[i + 1].flow.z + c[i - 1].flow.z) * per;
            const float z = (c[i + 1].flow.y - c[i - 1].flow.y - c[i + row].flow.x + c[i - row].flow.x) * per;
            turn_[0][i] = x, turn_[1][i] = y, turn_[2][i] = z, turn_[3][i] = sqrt(x * x + y * y + z * z);
        }
    });
    const float much = (worked_out < 0.5f ? 22.f : 12.f) * cell_ * kStep, slows = ph::exp(-2.6f * kStep), rises = burst_.rises * kStep;
    inside([&](size_t first, size_t count) {
        const float* t = turn_[3].data();
        for (size_t i = first; i < first + count; ++i) {
            float x = t[i + 1] - t[i - 1], y = t[i + row] - t[i - row], z = t[i + layer] - t[i - layer];
            const float one = much / (sqrt(x * x + y * y + z * z) + 1e-4f);
            x *= one, y *= one, z *= one;
            const float a = turn_[0][i], b = turn_[1][i], c = turn_[2][i], open = open_[i];
            float4& f = now_[i].flow;
            f.x = (f.x + (y * c - z * b) * open) * slows;
            f.y = (f.y + ((z * a - x * c) + rises * f.w) * open) * slows;
            f.z = (f.z + (x * b - y * a) * open) * slows;
        }
    });
}

// Air does not pile up: whatever flows into a place flows out again. Walls let nothing through.
void Smoke::Cloud::even_out() {
    const size_t row = size_t(across_), layer = row * size_t(high_);
    const float per = 0.5f / cell_, area = cell_ * cell_;
    inside([&](size_t first, size_t count) {
        const Cell* c = now_.data();
        for (size_t i = first; i < first + count; ++i)
            wants_[i] = ((c[i + 1].flow.x - c[i - 1].flow.x + c[i + row].flow.y - c[i - row].flow.y + c[i + layer].flow.z - c[i - layer].flow.z) * per - wants_[i]) * area;
    });
    for (int k = 0; k < kSwirls; ++k) {
        inside([&](size_t first, size_t count) {
            const float *p = pressure_.data() + first, *o = open_.data() + first, *b = blocked_.data() + first, *w = wants_.data() + first;
            float* q = other_.data() + first;
            const ptrdiff_t r = ptrdiff_t(row), l = ptrdiff_t(layer);
            for (ptrdiff_t i = 0; i < ptrdiff_t(count); ++i)
                q[i] = (o[i - 1] * p[i - 1] + o[i + 1] * p[i + 1] + o[i - r] * p[i - r] + o[i + r] * p[i + r] + o[i - l] * p[i - l] + o[i + l] * p[i + l] + b[i] * p[i] - w[i]) * (1.f / 6);
        });
        std::swap(pressure_, other_);
    }
    inside([&](size_t first, size_t count) {
        const float *p = pressure_.data(), *o = open_.data();
        for (size_t i = first; i < first + count; ++i) {
            const float here = p[i];
            const auto side = [&](size_t j) { return here + (p[j] - here) * o[j]; };
            float4& f = now_[i].flow;
            f.x = (f.x - (side(i + 1) - side(i - 1)) * per) * o[i];
            f.y = (f.y - (side(i + row) - side(i - row)) * per) * o[i];
            f.z = (f.z - (side(i + layer) - side(i - layer)) * per) * o[i];
        }
    });
}

// The air takes its own movement, the smoke and the noise along.
void Smoke::Cloud::carry() {
    const size_t row = size_t(across_), layer = row * size_t(high_);
    const float cells = kStep / cell_, settles = ph::exp(-0.5f * kStep);
    const float fills = worked_out < kReaches ? 0.12f : 0;
    const float3 most(float(across_) - 1.001f, float(high_) - 1.001f, float(deep_) - 1.001f);
    for (int z = 1; z < deep_ - 1; ++z)
        for (int y = 1; y < high_ - 1; ++y)
            for (int x = 1; x < across_ - 1; ++x) {
                const size_t i = index(x, y, z);
                const float4 f = now_[i].flow;
                // Where the air that is here now came from.
                const float a = clamp(float(x) - f.x * cells, 0, most.x), b = clamp(float(y) - f.y * cells, 0, most.y), c = clamp(float(z) - f.z * cells, 0, most.z);
                const int ia = int(a), ib = int(b), ic = int(c);
                const float u = a - float(ia), v = b - float(ib), w = c - float(ic);
                const Cell* n = &now_[index(ia, ib, ic)];
                const float w00 = (1 - v) * (1 - w), w10 = v * (1 - w), w01 = (1 - v) * w, w11 = v * w;
                const float k[8] = {(1 - u) * w00, u * w00, (1 - u) * w10, u * w10, (1 - u) * w01, u * w01, (1 - u) * w11, u * w11};
                const Cell* const from[8] = {n, n + 1, n + row, n + row + 1, n + layer, n + layer + 1, n + layer + row, n + layer + row + 1};
                float4 flow = from[0]->flow * k[0], moved = from[0]->moved * k[0];
                for (int j = 1; j < 8; ++j) flow = flow + from[j]->flow * k[j], moved = moved + from[j]->moved * k[j];
                Cell& to = next_[i];
                flow.w = min(flow.w + fills * swells_[i], 1.f) * open_[i];
                to.flow = flow;
                to.moved = (moved + float4(f.x, f.y, f.z, 0) * kStep) * settles;
            }
    std::swap(before_, now_);
    std::swap(now_, next_);
}

void Smoke::Cloud::step() {
    for (const Touch& t : touches) touch(t);
    touches.clear();
    push();
    curl();
    even_out();
    carry();
    worked_out += kStep;
}

// How much smoke is in the way of light that comes from there, layer by layer.
void Smoke::Cloud::light_from(float3 way, const std::vector<float>& smoke, std::vector<float>& out) {
    const float ax = abs(way.x), ay = abs(way.y), az = abs(way.z), most = max(ax, max(ay, az));
    const int axis = most == ay ? 1 : most == ax ? 0 : 2, b = (axis + 1) % 3, c = (axis + 2) % 3;
    const float w[3] = {way.x / most, way.y / most, way.z / most};
    const int size[3] = {across_, high_, deep_};
    const ptrdiff_t stride[3] = {1, across_, ptrdiff_t(across_) * high_};
    const float far = cell_ * dense_ * 0.55f / most;  // The billows leave about that much of the smoke.
    const int last = size[axis], towards = w[axis] > 0 ? 1 : -1;
    // Every cell looks the same way into the layer next to it.
    const float db = w[b], dc = w[c];
    const int ob = int(floor(db)), oc = int(floor(dc));
    const float u = db - float(ob), v = dc - float(oc);
    for (int n = 0; n < last; ++n) {
        const int a = towards > 0 ? last - 1 - n : n;
        for (int j = 0; j < size[c]; ++j)
            for (int i = 0; i < size[b]; ++i) {
                const ptrdiff_t me = a * stride[axis] + i * stride[b] + j * stride[c];
                float sum = 0;
                if (n > 0) {
                    const auto from = [&](int di, int dj) {
                        const int p = i + ob + di, q = j + oc + dj;
                        if (p < 0 || q < 0 || p >= size[b] || q >= size[c]) return 0.f;
                        const size_t at = size_t((a + towards) * stride[axis] + p * stride[b] + q * stride[c]);
                        return out[at] + smoke[at] * far;
                    };
                    sum = mix(mix(from(0, 0), from(1, 0), u), mix(from(0, 1), from(1, 1), u), v);
                }
                out[size_t(me)] = sum;
            }
    }
}

void Smoke::Cloud::show(float part, float3 to_sun, SmokeCloud& out) {
    const size_t n = now_.size();
    out.across = across_, out.high = high_, out.deep = deep_;
    out.air.resize(n), out.light.resize(n * 2), out.smoke.resize(n);
    const float wear = smoothstep(burst_.thins_from, burst_.gone_at, clock), least = 0.01f + 0.36f * wear;  // As in cloud_density.
    int low[3] = {across_, high_, deep_}, up[3] = {-1, -1, -1};
    for (int z = 0; z < deep_; ++z)
        for (int y = 0; y < high_; ++y)
            for (int x = 0; x < across_; ++x) {
                const size_t i = index(x, y, z);
                const Cell &a = before_[i], &b = now_[i];
                const float smoke = mix(a.flow.w, b.flow.w, part);
                out.smoke[i] = smoke;
                out.air[i] = smoke > 0.002f ? pack_half4(float4(mix(a.moved.xyz(), b.moved.xyz(), part) * burst_.carried, smoke)) : packed_half4x16{};
                if (smoke < least) continue;
                const int at[3] = {x, y, z};
                for (int k = 0; k < 3; ++k) low[k] = std::min(low[k], at[k]), up[k] = std::max(up[k], at[k]);
            }
    if (up[0] < 0) low[0] = low[1] = low[2] = 0;
    light_from(to_sun, out.smoke, lit_[0]);
    light_from(normalize(float3(0.12f, 1, 0.07f)), out.smoke, lit_[1]);
    for (size_t i = 0; i < n; ++i)
        for (size_t k = 0; k < 2; ++k) out.light[i * 2 + k] = uint8_t(gets_through(lit_[k][i]) * 255 + 0.5f);
    const float mean = (burst_.half.x + burst_.half.y + burst_.half.z) / 3;
    // The folds get deeper while it swells. At first it must hide everything.
    const float folds = 0.42f * burst_.folds * mix(0.35f, 1.f, saturate(clock * 6)) * min(mean, 1.3f * min(burst_.half.x, min(burst_.half.y, burst_.half.z)));
    out.gpu.low_cell = float4(low_, cell_);
    out.gpu.cells_dense = {float(across_), float(high_), float(deep_), dense_};
    out.gpu.colour = float4(burst_.colour, wear);
    out.gpu.look = {0.44f / (mean * burst_.billow), seed_, 0, folds};
    // A cell shares its smoke with the half of each neighbour.
    out.gpu.from = float4(low_ + float3(float(low[0]) - 0.5f, float(low[1]) - 0.5f, float(low[2]) - 0.5f) * cell_, 0);
    out.gpu.to = float4(low_ + float3(float(up[0]) + 1.5f, float(up[1]) + 1.5f, float(up[2]) + 1.5f) * cell_, 0);
}

// --- All of them ---

// Works the steps out ahead of time, away from the thread that draws. A step that is not ready in time is waited for, so
// that a cloud always looks the same, however busy the machine is.
#ifdef __wasm__
class Smoke::Helpers {
public:
    void ask_for_step(const std::shared_ptr<Cloud>& c) { c->step(); }
    void wait_for(const std::shared_ptr<Cloud>&) {}
};
#else
class Smoke::Helpers {
public:
    ~Helpers() {
        {
            std::lock_guard lock(mutex_);
            stop_ = true;
        }
        wake_.notify_all();
        for (std::thread& t : threads_) t.join();
    }
    void ask_for_step(const std::shared_ptr<Cloud>& c) {
        if (threads_.empty())
            for (int i = 0; i < 2; ++i) threads_.emplace_back([this] { work(); });
        {
            std::lock_guard lock(mutex_);
            c->waits = true;
            queue_.push_back(c);
        }
        wake_.notify_one();
    }
    void wait_for(const std::shared_ptr<Cloud>& c) {
        std::unique_lock lock(mutex_);
        if (c->waits) {  // Nobody has begun it yet.
            c->waits = false;
            std::erase(queue_, c);
            lock.unlock();
            c->step();
            return;
        }
        done_.wait(lock, [&] { return !c->busy; });
    }

private:
    void work() {
        std::unique_lock lock(mutex_);
        while (true) {
            wake_.wait(lock, [&] { return stop_ || !queue_.empty(); });
            if (stop_) return;
            const std::shared_ptr<Cloud> c = queue_.front();
            queue_.erase(queue_.begin());
            c->waits = false, c->busy = true;
            lock.unlock();
            c->step();
            lock.lock();
            c->busy = false;
            done_.notify_all();
        }
    }
    std::vector<std::thread> threads_;
    std::vector<std::shared_ptr<Cloud>> queue_;
    std::mutex mutex_;
    std::condition_variable wake_, done_;
    bool stop_ = false;
};
#endif

Smoke::Smoke() : helpers_(std::make_unique<Helpers>()) {}
Smoke::~Smoke() = default;

void Smoke::burst(const SmokeBurst& b, const Solid& solid) {
    if (clouds_.size() >= PH_MAX_CLOUDS) {
        helpers_->wait_for(clouds_.front());
        clouds_.erase(clouds_.begin());
    }
    clouds_.push_back(std::make_shared<Cloud>(b, solid, seed_++));
    helpers_->ask_for_step(clouds_.back());
}

void Smoke::stir(float3 at, float radius, float3 velocity) {
    for (const std::shared_ptr<Cloud>& c : clouds_) {
        helpers_->wait_for(c);
        c->touches.push_back({at, at, velocity, radius, false});
    }
}
void Smoke::pierce(float3 from, float3 to) {
    for (const std::shared_ptr<Cloud>& c : clouds_) {
        helpers_->wait_for(c);
        c->touches.push_back({from, to, {}, 0.09f, true});
    }
}

void Smoke::clear() {
    for (const std::shared_ptr<Cloud>& c : clouds_) helpers_->wait_for(c);
    clouds_.clear();
    shown_.clear();
}

const std::vector<std::shared_ptr<const SmokeCloud>>& Smoke::update(float seconds, float3 to_sun) {
    shown_.clear();
    seconds = min(seconds, 0.1f);  // Or a long wait would make the next one longer.
    size_t kept = 0;
    for (size_t i = 0; i < clouds_.size(); ++i) {
        const std::shared_ptr<Cloud> c = clouds_[i];
        c->clock += seconds;
        if (c->clock >= c->gone_at) {
            helpers_->wait_for(c);
            continue;
        }
        clouds_[kept++] = c;
    }
    clouds_.resize(kept);
    for (const std::shared_ptr<Cloud>& c : clouds_) {
        helpers_->wait_for(c);
        while (c->worked_out < c->clock) c->step();
    }
    for (const std::shared_ptr<Cloud>& c : clouds_) {
        // A renderer may still read the grids of the last frame.
        std::shared_ptr<SmokeCloud>& to = c->shown[c->next];
        c->next ^= 1;
        c->show(saturate(1 - (c->worked_out - c->clock) / kStep), to_sun, *to);
        to->gpu.look.z = float(shown_.size());
        shown_.push_back(to);
        if (c->worked_out < c->clock + seconds) helpers_->ask_for_step(c);
    }
    return shown_;
}

}  // namespace ph
