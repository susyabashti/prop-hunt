#include "sim/paths.h"

#include <algorithm>
#include <queue>

#include "sim/walker.h"

namespace ph {
namespace {
constexpr float kSpacing = 0.5f;
constexpr float kHeadroom = 1.8f;
constexpr float kLongestDrop = 4.5f;
}  // namespace

Paths::Paths(const Map& map) : lo_(map.lo) {
    const Solids solids(map.solids, {{SolidShape::Kind::kCylinder, {0.62f, 1.75f, 0.62f}}});
    across_ = int((map.hi.x - map.lo.x) / kSpacing);
    deep_ = int((map.hi.z - map.lo.z) / kSpacing);
    columns_.resize(size_t(across_ * deep_));
    for (int z = 0; z < deep_; ++z)
        for (int x = 0; x < across_; ++x) {
            std::vector<uint32_t>& column = columns_[size_t(z * across_ + x)];
            const float3 at(lo_.x + (float(x) + 0.5f) * kSpacing, 0, lo_.z + (float(z) + 0.5f) * kSpacing);
            for (float y = map.hi.y - kHeadroom; y > map.lo.y; y -= 0.5f) {
                const Pose from{{at.x, y, at.z}, {}};
                SweepHit hit;
                if (!solids.sweep(0, from, {0, -0.55f, 0}, {}, hit) || hit.normal.y < 0.7f) continue;
                const float height = y - hit.distance + 0.01f;
                if (!column.empty() && abs(nodes_[column.back()].at.y - height) < 0.2f) continue;
                if (!solids.fits(0, {{at.x, height, at.z}, {}}, {}, 0.02f)) continue;
                column.push_back(uint32_t(nodes_.size()));
                nodes_.push_back({{at.x, height, at.z}, {}});
            }
        }

    const Gait gait;
    auto can_walk = [&](float3 from, float3 to) {
        const float3 way(to.x - from.x, 0, to.z - from.z);
        SweepHit hit;
        if (to.y <= from.y + 0.05f && !solids.sweep(0, {from + float3(0, 0.05f, 0), {}}, way, {}, hit)) {
            // A clear step to the side. Lower down there may still be a floor in between.
            const float drop = from.y - to.y;
            if (drop < 0.1f) return true;
            return drop < kLongestDrop && !solids.sweep(0, {from + way + float3(0, 0.05f, 0), {}}, {0, -(drop - 0.05f), 0}, {}, hit);
        }
        if (abs(to.y - from.y) > 0.8f) return false;
        Motion m;
        m.position = from;
        m.grounded = true;
        for (int t = 0; t < 26; ++t) {
            float3 left = to - m.position;
            left.y = 0;
            if (length(left) < 0.12f) return abs(m.position.y - to.y) < 0.35f;
            m = walk(solids, 0, {}, {}, m, normalize(left) * min(gait.walk, length(left) * 12), false, gait);
        }
        return false;
    };
    for (int z = 0; z < deep_; ++z)
        for (int x = 0; x < across_; ++x)
            for (uint32_t a : columns_[size_t(z * across_ + x)])
                for (int dz = -1; dz <= 1; ++dz)
                    for (int dx = -1; dx <= 1; ++dx) {
                        const int nx = x + dx, nz = z + dz;
                        if ((!dx && !dz) || nx < 0 || nz < 0 || nx >= across_ || nz >= deep_) continue;
                        for (uint32_t b : columns_[size_t(nz * across_ + nx)])
                            if (nodes_[b].at.y < nodes_[a].at.y + 0.8f && can_walk(nodes_[a].at, nodes_[b].at)) nodes_[a].next.push_back(b);
                    }

    // Keep the places that can be walked to from where Hunters start, and back.
    auto flood = [&](uint32_t start, bool backwards) {
        std::vector<std::vector<uint32_t>> into;
        if (backwards) {
            into.resize(nodes_.size());
            for (uint32_t a = 0; a < nodes_.size(); ++a)
                for (uint32_t b : nodes_[a].next) into[b].push_back(a);
        }
        std::vector<bool> seen(nodes_.size());
        std::vector<uint32_t> open = {start};
        seen[start] = true;
        while (!open.empty()) {
            const uint32_t n = open.back();
            open.pop_back();
            for (uint32_t m : backwards ? into[n] : nodes_[n].next)
                if (!seen[m]) seen[m] = true, open.push_back(m);
        }
        return seen;
    };
    const int start = nearest(map.hunter_spawns.front().at);
    const std::vector<bool> out = flood(uint32_t(start), false), back = flood(uint32_t(start), true);
    for (uint32_t i = 0; i < nodes_.size(); ++i)
        if (out[i] && back[i]) reachable_.push_back(i);
}

int Paths::nearest(float3 p) const {
    const int cx = int((p.x - lo_.x) / kSpacing), cz = int((p.z - lo_.z) / kSpacing);
    int best = -1;
    float best_distance = 1e9f;
    for (int ring = 0; ring < 4 && (best < 0 || ring < 2); ++ring)
        for (int z = cz - ring; z <= cz + ring; ++z)
            for (int x = cx - ring; x <= cx + ring; ++x) {
                if (x < 0 || z < 0 || x >= across_ || z >= deep_) continue;
                for (uint32_t n : columns_[size_t(z * across_ + x)]) {
                    float3 d = nodes_[n].at - p;
                    d.y *= 3;  // Prefer the same floor.
                    if (dot(d, d) < best_distance) best_distance = dot(d, d), best = int(n);
                }
            }
    return best;
}

std::vector<float3> Paths::find(float3 from, float3 to) const {
    const int a = nearest(from), b = nearest(to);
    if (a < 0 || b < 0) return {};
    std::vector<float> cost(nodes_.size(), 1e9f);
    std::vector<int> came(nodes_.size(), -1);
    using Entry = std::pair<float, int>;
    std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>> open;
    auto guess = [&](int n) { return length(nodes_[size_t(n)].at - nodes_[size_t(b)].at); };
    cost[size_t(a)] = 0;
    open.push({guess(a), a});
    while (!open.empty()) {
        const auto [total, n] = open.top();
        open.pop();
        if (n == b) break;
        if (total > cost[size_t(n)] + guess(n) + 0.01f) continue;
        for (uint32_t m : nodes_[size_t(n)].next) {
            const float c = cost[size_t(n)] + length(nodes_[m].at - nodes_[size_t(n)].at);
            if (c >= cost[m]) continue;
            cost[m] = c;
            came[m] = n;
            open.push({c + guess(int(m)), int(m)});
        }
    }
    if (a != b && came[size_t(b)] < 0) return {};
    std::vector<float3> path = {to};
    for (int n = b; n >= 0 && n != a; n = came[size_t(n)]) path.push_back(nodes_[size_t(n)].at);
    std::reverse(path.begin(), path.end());
    return path;
}

}  // namespace ph
