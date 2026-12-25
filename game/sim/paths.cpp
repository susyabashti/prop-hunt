#include "sim/paths.h"

#include <algorithm>
#include <mutex>
#include <queue>

#include "sim/map_file.h"
#include "sim/walker.h"

namespace ph {
namespace {
constexpr float kSpacing = 0.5f;
constexpr float kHeadroom = 1.8f;
constexpr float kLongestDrop = 4.5f;
constexpr float kElbowRoom = 0.36f;  // From the middle of a Hunter to the side, and a little more.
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
    const int start = beside(map.hunter_spawns.front().at);
    const std::vector<bool> out = flood(uint32_t(start), false), back = flood(uint32_t(start), true);
    for (uint32_t i = 0; i < nodes_.size(); ++i) nodes_[i].leads_out = back[i];
    for (uint32_t i = 0; i < nodes_.size(); ++i)
        if (out[i] && back[i]) reachable_.push_back(i), nodes_[i].reachable = true;
}

template <typename Distance>
int Paths::nearest(float3 p, Distance distance) const {
    const int cx = int((p.x - lo_.x) / kSpacing), cz = int((p.z - lo_.z) / kSpacing);
    int best = -1;
    float best_distance = 1e9f;
    // Outwards ring by ring, until the next ring cannot be any nearer.
    for (int ring = 0; ring < 7 && float(ring - 1) * kSpacing < best_distance; ++ring)
        for (int z = cz - ring; z <= cz + ring; ++z)
            for (int x = cx - ring; x <= cx + ring; ++x) {
                if (max(abs(z - cz), abs(x - cx)) != ring || x < 0 || z < 0 || x >= across_ || z >= deep_) continue;
                for (uint32_t n : columns_[size_t(z * across_ + x)]) {
                    const float d = distance(nodes_[n], nodes_[n].at - p);
                    if (d < best_distance) best_distance = d, best = int(n);
                }
            }
    return best;
}

int Paths::beside(float3 feet) const {
    // The same floor counts for more, and so does a place that is not a dead end. Nobody can step up onto the side
    // of a staircase.
    return nearest(feet, [](const Node& n, float3 d) { return length(float3(d.x, d.y * (d.y > 0.4f ? 8.f : 3.f), d.z)) + (n.leads_out ? 0.f : 2.f); });
}

int Paths::in_reach(float3 goal) const {
    // Things stand on the floor or on something up to the height of a shelf. They cannot be seen from the floor above.
    return nearest(goal, [](const Node& n, float3 d) { return n.reachable ? length(float3(d.x, d.y > 0.3f ? d.y * 6 : d.y < -1.8f ? (d.y + 1.8f) * 6 - 1.f : d.y * 0.5f, d.z)) : 1e9f; });
}

std::vector<float3> Paths::find(float3 from, float3 to, const std::vector<Thing>& things) const {
    const int a = beside(from), b = in_reach(to);
    if (a < 0 || b < 0) return {};
    // Kept from search to search, because clearing them would take longer than most searches.
    struct Seen {
        float cost = 0;
        int came = -1;
        uint32_t search = 0;
        float extra = 0;  // Metres that going through here counts for on top.
    };
    thread_local std::vector<Seen> seen;
    thread_local uint32_t search = 0;
    if (seen.size() < nodes_.size() || ++search == 0) seen.assign(nodes_.size(), {}), search = 1;
    const auto at = [&](size_t n) -> Seen& {
        if (seen[n].search != search) seen[n] = {1e9f, -1, search, 0};
        return seen[n];
    };
    for (const Thing& t : things) {
        const float reach = length(float2(t.size.x, t.size.z)) * 0.5f + kElbowRoom;
        const Quat back = inverse(t.pose.turn);
        for (int z = int((t.pose.position.z - reach - lo_.z) / kSpacing); z <= int((t.pose.position.z + reach - lo_.z) / kSpacing); ++z)
            for (int x = int((t.pose.position.x - reach - lo_.x) / kSpacing); x <= int((t.pose.position.x + reach - lo_.x) / kSpacing); ++x) {
                if (x < 0 || z < 0 || x >= across_ || z >= deep_) continue;
                for (uint32_t n : columns_[size_t(z * across_ + x)]) {
                    const float3 d = rotate(back, nodes_[n].at - t.pose.position);
                    const bool beside = abs(d.x) < t.size.x * 0.5f + kElbowRoom && abs(d.z) < t.size.z * 0.5f + kElbowRoom;
                    if (beside && d.y > -kHeadroom && d.y < t.size.y - Gait().step_up) at(n).extra = max(at(n).extra, t.detour);
                }
            }
    }
    using Entry = std::pair<float, int>;
    std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>> open;
    auto guess = [&](int n) { return length(nodes_[size_t(n)].at - nodes_[size_t(b)].at); };
    at(size_t(a)).cost = 0;
    open.push({guess(a), a});
    while (!open.empty()) {
        const auto [total, n] = open.top();
        open.pop();
        if (n == b) break;
        const float so_far = at(size_t(n)).cost;
        if (total > so_far + guess(n) + 0.01f) continue;
        for (uint32_t m : nodes_[size_t(n)].next) {
            Seen& next = at(m);
            const float c = so_far + length(nodes_[m].at - nodes_[size_t(n)].at) + next.extra;
            if (c >= next.cost) continue;
            next.cost = c;
            next.came = n;
            open.push({c + guess(int(m)), int(m)});
        }
    }
    if (a != b && at(size_t(b)).came < 0) return {};
    const float3 last = nodes_[size_t(b)].at;
    std::vector<float3> path = {length(to - last) < 0.8f ? to : last};
    for (int n = b; n >= 0 && n != a; n = at(size_t(n)).came) path.push_back(nodes_[size_t(n)].at);
    std::reverse(path.begin(), path.end());
    return path;
}

std::shared_ptr<const Paths> paths_around(const Map& map) {
    static std::mutex lock;
    static std::shared_ptr<const Paths> last;
    static uint32_t last_map = 0;
    const uint32_t this_map = fingerprint(map);
    std::lock_guard<std::mutex> hold(lock);
    if (!last || last_map != this_map) last = std::make_shared<const Paths>(map), last_map = this_map;
    return last;
}

}  // namespace ph
