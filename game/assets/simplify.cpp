#include "assets/simplify.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <map>
#include <numeric>
#include <thread>
#include <tuple>
#include <utility>

#include "core/math.h"
#include "render/pack.h"

namespace ph {
namespace {

constexpr uint32_t kNone = ~0u;
constexpr size_t kRoundShare = 8;     // Each round merges about this part of what it could.
constexpr float kTurn = 0.01f;        // Light falls differently on a surface that is turned. Turning by a radian counts as
                                      // moving by this part of the shape's size.
constexpr size_t kFewest = 12;        // Triangles. Less is not worth the trouble.
constexpr float kFurthest = 0.012f;   // How far a surface may move, as a part of the shape's size.
constexpr size_t kWorthThreads = 20000;  // Triangles. Smaller models are done before other threads would have started.

// The mean squared distance of a point from a set of planes, larger triangles counting for more.
// Garland and Heckbert, "Surface Simplification Using Quadric Error Metrics", 1997.
struct Planes {
    double xx = 0, xy = 0, xz = 0, yy = 0, yz = 0, zz = 0, x = 0, y = 0, z = 0, d = 0, weight = 0;

    void add(float3 n, float3 on, double w) {
        const double a = n.x, b = n.y, c = n.z, off = -(a * on.x + b * on.y + c * on.z);
        xx += w * a * a, xy += w * a * b, xz += w * a * c, yy += w * b * b, yz += w * b * c, zz += w * c * c;
        x += w * a * off, y += w * b * off, z += w * c * off, d += w * off * off, weight += w;
    }
    void add(const Planes& o) {
        xx += o.xx, xy += o.xy, xz += o.xz, yy += o.yy, yz += o.yz, zz += o.zz;
        x += o.x, y += o.y, z += o.z, d += o.d, weight += o.weight;
    }
    double off(float3 p) const {
        if (weight <= 0) return 0;
        const double px = p.x, py = p.y, pz = p.z;
        const double sum = xx * px * px + yy * py * py + zz * pz * pz + 2 * (xy * px * py + xz * px * pz + yz * py * pz + x * px + y * py + z * pz) + d;
        return std::max(0.0, sum / weight);
    }
};

struct Merge {
    uint32_t from, to;  // Points.
    float cost;
};

class Simplifier {
public:
    Simplifier(std::span<const GpuVertex> vertices, std::span<const uint32_t> indices, bool keep_picture) : corners_(indices.begin(), indices.end()), keep_picture_(keep_picture) {
        // Vertices in the same place are one point. They differ where the picture is cut or an edge is hard.
        std::vector<uint32_t> order(vertices.size());
        std::iota(order.begin(), order.end(), 0u);
        const auto key = [&](uint32_t v) { return std::tuple(vertices[v].px, vertices[v].py, vertices[v].pz); };
        std::sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) { return key(a) < key(b); });
        point_.resize(vertices.size());
        for (size_t i = 0; i < order.size(); ++i) {
            if (i == 0 || key(order[i]) != key(order[i - 1])) at_.push_back({vertices[order[i]].px, vertices[order[i]].py, vertices[order[i]].pz});
            point_[order[i]] = uint32_t(at_.size() - 1);
        }
        float3 lo(1e9f), hi(-1e9f);
        for (float3 p : at_) lo = min(lo, p), hi = max(hi, p);
        facing_.reserve(vertices.size());
        for (const GpuVertex& v : vertices) facing_.push_back(unpack_direction(v.normal) * (length(hi - lo) * kTurn));
        drop_flat_triangles();
        measure();
    }

    std::vector<Simplified> run(std::span<const size_t> targets, float furthest) {
        const float limit = furthest * furthest;
        std::vector<Simplified> out;
        float worst = 0;
        for (const size_t most : targets) {
            size_t before = corners_.size() * 2;
            while (corners_.size() / 3 > most && corners_.size() + before / 250 < before) {  // Until hardly anything more may be merged.
                before = corners_.size();
                merge_some(most, limit, worst);
            }
            if (corners_.empty()) break;
            out.push_back({corners_, std::sqrt(worst)});
            if (corners_.size() / 3 > most) break;
        }
        return out;
    }

private:
    uint32_t point(uint32_t triangle, int corner) const { return point_[corners_[triangle * 3 + uint32_t(corner)]]; }
    std::span<const uint32_t> around(uint32_t p) const { return {users_.data() + first_user_[p], first_user_[p + 1] - first_user_[p]}; }

    // One round. Merges that do not touch each other, from the least noticeable up.
    void merge_some(size_t most, float limit, float& worst) {
        find_neighbours();
        list_merges(limit);
        std::vector<bool> touched(at_.size());
        becomes_.resize(point_.size());
        std::iota(becomes_.begin(), becomes_.end(), 0u);
        size_t left = corners_.size() / 3;
        // Once the cheapest are done, a new round finds cheaper ones than the rest of this list.
        const size_t cheap = merges_.size() / kRoundShare;
        size_t merged = 0;
        sorted_ = 0;
        for (size_t i = 0; i < merges_.size(); ++i) {
            if (i == sorted_) sort_more(cheap + 1);
            const Merge& m = merges_[i];
            if (left <= most || (merged * 100 > cheap && i > cheap && m.cost > merges_[cheap].cost)) break;
            if (touched[m.from] || touched[m.to] || !allowed(m)) continue;
            // Everything next to a merged point waits for the next round, when its neighbours are known again.
            for (uint32_t t : around(m.from))
                for (int c = 0; c < 3; ++c) touched[point(t, c)] = true;
            for (const auto& [from, to] : pairs_) becomes_[from] = to;
            planes_[m.to].add(planes_[m.from]);
            worst = std::max(worst, m.cost);
            left -= shared_;
            ++merged;
        }
        for (uint32_t& v : corners_) v = becomes_[v];
        drop_flat_triangles();
    }

    void drop_flat_triangles() {
        size_t out = 0;
        for (size_t i = 0; i < corners_.size(); i += 3) {
            const uint32_t a = point_[corners_[i]], b = point_[corners_[i + 1]], c = point_[corners_[i + 2]];
            if (a == b || b == c || c == a) continue;
            for (size_t k = 0; k < 3; ++k) corners_[out + k] = corners_[i + k];
            out += 3;
        }
        corners_.resize(out);
    }

    void find_neighbours() {
        first_user_.assign(at_.size() + 1, 0);
        for (uint32_t v : corners_) ++first_user_[point_[v] + 1];
        std::partial_sum(first_user_.begin(), first_user_.end(), first_user_.begin());
        users_.resize(corners_.size());
        std::vector<uint32_t> next(first_user_.begin(), first_user_.end() - 1);
        for (size_t i = 0; i < corners_.size(); ++i) users_[next[point_[corners_[i]]]++] = uint32_t(i / 3);
    }

    // The planes of the original surface around each point, and upright ones along edges that must stay put.
    void measure() {
        planes_.assign(at_.size(), {});
        find_neighbours();
        for (uint32_t t = 0; t < corners_.size() / 3; ++t) {
            const float3 p[3] = {at_[point(t, 0)], at_[point(t, 1)], at_[point(t, 2)]};
            const float3 across = cross(p[1] - p[0], p[2] - p[0]);
            const float twice = length(across);
            if (!(twice > 0)) continue;
            const float3 n = across / twice;
            for (int c = 0; c < 3; ++c) planes_[point(t, c)].add(n, p[0], twice);
            for (int c = 0; c < 3; ++c) {
                const uint32_t a = point(t, c), b = point(t, (c + 1) % 3);
                const Edge e = edge(a, b);
                if (e.triangles == 2 && !(keep_picture_ && e.cut)) continue;
                const float3 along = at_[b] - at_[a], out = cross(along, n);
                const float size = length(out);
                if (!(size > 0)) continue;
                const double weight = double(dot(along, along)) * (e.triangles == 2 ? 1 : 4);
                planes_[a].add(out / size, at_[a], weight);
                planes_[b].add(out / size, at_[a], weight);
            }
        }
    }

    struct Edge {
        int triangles = 0;
        bool cut = false;  // The triangles on its two sides use different vertices for it.
    };
    Edge edge(uint32_t a, uint32_t b) const {
        Edge e;
        uint32_t va = kNone, vb = kNone;
        for (uint32_t t : around(a)) {
            uint32_t ta = kNone, tb = kNone;
            for (int c = 0; c < 3; ++c) {
                if (point(t, c) == a) ta = corners_[t * 3 + uint32_t(c)];
                if (point(t, c) == b) tb = corners_[t * 3 + uint32_t(c)];
            }
            if (tb == kNone) continue;
            if (e.triangles++ && (ta != va || tb != vb)) e.cut = true;
            va = ta, vb = tb;
        }
        return e;
    }

    void list_merges(float limit) {
        merges_.clear();
        for (uint32_t t = 0; t < corners_.size() / 3; ++t)
            for (int c = 0; c < 3; ++c) {
                const uint32_t a = point(t, c), b = point(t, (c + 1) % 3);
                Planes both = planes_[a];
                both.add(planes_[b]);
                float cost = float(both.off(at_[b]));  // The triangle on the other side of this edge lists the way back.
                if (keep_picture_) {
                    const float3 turn = facing_[corners_[t * 3 + uint32_t(c)]] - facing_[corners_[t * 3 + uint32_t((c + 1) % 3)]];
                    cost += dot(turn, turn);
                }
                if (cost <= limit) merges_.push_back({a, b, cost});
            }
    }

    // Puts the next `count` merges in order. A round seldom gets far down the list, so sorting all of it is wasted.
    void sort_more(size_t count) {
        // Ties are settled by the points' numbers, so every machine makes the same shapes.
        const auto cheaper = [](const Merge& x, const Merge& y) { return x.cost != y.cost ? x.cost < y.cost : std::tie(x.from, x.to) < std::tie(y.from, y.to); };
        const auto from = merges_.begin() + ptrdiff_t(sorted_);
        sorted_ = std::min(merges_.size(), sorted_ + count);
        const auto to = merges_.begin() + ptrdiff_t(sorted_);
        std::nth_element(from, to, merges_.end(), cheaper);
        std::sort(from, to, cheaper);
    }

    // Whether moving one point onto the other keeps the surface whole and facing the same way.
    // Leaves the vertices that change in pairs_, and the number of triangles that go in shared_.
    bool allowed(const Merge& m) {
        pairs_.clear();
        shared_ = 0;
        ring_.clear();
        for (uint32_t t : around(m.from)) {
            uint32_t from = kNone, to = kNone;
            for (int c = 0; c < 3; ++c) {
                const uint32_t p = point(t, c), v = corners_[t * 3 + uint32_t(c)];
                if (p == m.from) from = v;
                else if (p == m.to) to = v;
                else ring_.push_back(p);
            }
            if (to == kNone) continue;
            ++shared_;
            if (!pair(from, to)) return false;
        }
        if (shared_ == 0 || shared_ > 2) return false;
        // Merging must not fold the surface onto itself: the two points may only share the neighbours whose
        // triangles go. On the rim of an open surface, a point may only slide along the rim.
        std::sort(ring_.begin(), ring_.end());
        ring_.erase(std::unique(ring_.begin(), ring_.end()), ring_.end());
        size_t common = 0, rims = 0;
        for (uint32_t p : ring_) {
            const int triangles = edge(m.from, p).triangles;
            if (triangles > 2) return false;
            if (triangles == 1) ++rims;
            if (next_to(p, m.to)) ++common;
        }
        if (common != shared_ || rims != (shared_ == 2 ? 0u : 1u)) return false;
        for (uint32_t t : around(m.from)) {
            float3 before[3], after[3];
            bool goes = false;
            for (int c = 0; c < 3; ++c) {
                const uint32_t p = point(t, c), v = corners_[t * 3 + uint32_t(c)];
                goes |= p == m.to;
                before[c] = at_[p];
                after[c] = at_[p == m.from ? m.to : p];
                if (p == m.from && std::none_of(pairs_.begin(), pairs_.end(), [&](const auto& pair) { return pair.first == v; })) {
                    if (keep_picture_) return false;  // Another piece of the picture meets here, and would be stretched.
                    pairs_.push_back({v, pairs_[0].second});
                }
            }
            if (goes) continue;
            const float3 was = cross(before[1] - before[0], before[2] - before[0]), is = cross(after[1] - after[0], after[2] - after[0]);
            if (!(dot(was, is) > 0.25f * length(was) * length(is))) return false;
        }
        return true;
    }
    bool next_to(uint32_t p, uint32_t q) const {
        for (uint32_t t : around(p))
            for (int c = 0; c < 3; ++c)
                if (point(t, c) == q) return true;
        return false;
    }
    bool pair(uint32_t from, uint32_t to) {
        for (const auto& [f, t] : pairs_)
            if (f == from) return t == to || !keep_picture_;
        pairs_.push_back({from, to});
        return true;
    }

    std::vector<uint32_t> corners_;
    bool keep_picture_;
    std::vector<uint32_t> point_;    // For each vertex.
    std::vector<float3> at_;         // For each point.
    std::vector<float3> facing_;     // For each vertex, as long as a full turn matters.
    std::vector<Planes> planes_;     // For each point.
    std::vector<uint32_t> first_user_, users_;  // The triangles around each point.
    std::vector<uint32_t> becomes_, ring_;
    std::vector<Merge> merges_;
    size_t sorted_ = 0;  // How many of them are in order.
    std::vector<std::pair<uint32_t, uint32_t>> pairs_;
    size_t shared_ = 0;
};

}  // namespace

std::vector<Simplified> simplify(std::span<const GpuVertex> vertices, std::span<const uint32_t> indices, std::span<const size_t> targets, float furthest, bool keep_picture) {
    return Simplifier(vertices, indices, keep_picture).run(targets, furthest);
}

void add_simpler_shapes(Model& model) {
    struct Job {
        size_t part;
        bool shadow;
        std::vector<Simplified> made;
    };
    std::vector<Job> jobs;
    std::map<uint32_t, size_t> first;  // Parts that use the same shape share its simpler versions too.
    size_t triangles = 0;
    const auto holes = [&](const ModelPart& p) { return p.material >= 0 && model.materials[size_t(p.material)].cutout; };  // They are in the picture.
    for (size_t i = 0; i < model.parts.size(); ++i) {
        if (model.parts[i].cloth) continue;  // Flat cloth would lose the points it ripples with.
        if (!first.try_emplace(model.parts[i].mesh.first_index, i).second) continue;
        triangles += model.parts[i].mesh.index_count / 3;
        jobs.push_back({i, false, {}});
        if (!holes(model.parts[i])) jobs.push_back({i, true, {}});
    }

    const auto work = [&](Job& job) {
        const ModelPart& part = model.parts[job.part];
        const std::span<const GpuVertex> vertices(model.vertices.data() + part.mesh.base_vertex, part.mesh.vertex_count);
        const std::span<const uint32_t> indices(model.indices.data() + part.mesh.first_index, part.mesh.index_count);
        std::vector<size_t> targets;
        for (float share : job.shadow ? std::array{0.3f, 0.08f, 0.02f} : std::array{0.4f, 0.15f, 0.05f})
            targets.push_back(std::max(kFewest, size_t(float(indices.size() / 3) * share)));
        job.made = simplify(vertices, indices, targets, length(part.bounds.hi - part.bounds.lo) * kFurthest, !job.shadow);
    };
    // The largest first, so that no thread is left with a long one at the end.
    std::vector<Job*> order;
    for (Job& job : jobs) order.push_back(&job);
    std::stable_sort(order.begin(), order.end(), [&](const Job* a, const Job* b) { return model.parts[a->part].mesh.index_count > model.parts[b->part].mesh.index_count; });
    std::atomic<size_t> next = 0;
    const auto help = [&] {
        for (size_t i; (i = next++) < order.size();) work(*order[i]);
    };
    std::vector<std::thread> helpers;
    if (triangles > kWorthThreads) helpers.resize(std::min<size_t>(order.size(), std::max(1u, std::thread::hardware_concurrency())) - 1);
    for (std::thread& t : helpers) t = std::thread(help);
    help();
    for (std::thread& t : helpers) t.join();

    // Added in the order of the parts, so the result does not depend on which thread was faster.
    for (const Job& job : jobs) {
        ModelPart& part = model.parts[job.part];
        size_t before = part.mesh.index_count;
        for (const Simplified& s : job.made) {
            if (s.indices.size() * 5 > before * 4) continue;  // Not worth a version of its own.
            before = s.indices.size();
            (job.shadow ? part.shadow : part.simpler).push_back({{uint32_t(model.indices.size()), uint32_t(s.indices.size()), part.mesh.base_vertex, part.mesh.vertex_count}, s.error});
            model.indices.insert(model.indices.end(), s.indices.begin(), s.indices.end());
        }
    }
    for (ModelPart& part : model.parts) {
        if (part.cloth) continue;
        const ModelPart& same = model.parts[first[part.mesh.first_index]];
        if (&same != &part) part.simpler = same.simpler, part.shadow = same.shadow;
        if (holes(part)) part.shadow = part.simpler;
    }
}

}  // namespace ph
