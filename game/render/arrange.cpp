#include "render/arrange.h"

#include <algorithm>
#include <atomic>
#include <set>
#include <thread>
#include <vector>

#include "assets/model.h"

namespace ph {
namespace {

constexpr uint32_t kRemembered = 16;  // Fewer than any chip we draw on, so the order suits them all.
constexpr uint32_t kNobody = ~0u;

uint32_t corners_of(std::span<const uint32_t> indices) { return indices.empty() ? 0 : *std::max_element(indices.begin(), indices.end()) + 1; }

}  // namespace

void arrange_triangles(std::span<uint32_t> indices) {
    const uint32_t corners = corners_of(indices);
    const std::vector<uint32_t> from(indices.begin(), indices.end());
    // The triangles around each corner, all in one list. Those of corner c are around[first[c]] up to around[first[c + 1]].
    std::vector<uint32_t> first(corners + 1), left(corners), around(from.size());
    for (uint32_t c : from) ++left[c];
    for (uint32_t c = 0; c < corners; ++c) first[c + 1] = first[c] + left[c];
    std::vector<uint32_t> next(first.begin(), first.end() - 1);
    for (size_t i = 0; i < from.size(); ++i) around[next[from[i]]++] = uint32_t(i / 3);

    std::vector<uint32_t> worked_out(corners);  // When each corner was, counted in corners.
    std::vector<bool> done(from.size() / 3);
    std::vector<uint32_t> before;               // Every corner drawn so far, to go back to.
    std::vector<uint32_t> near;
    uint32_t now = kRemembered + 1, unseen = 0;
    size_t out = 0;
    for (uint32_t middle = corners ? 0 : kNobody; middle != kNobody;) {
        // Draws whatever is left around one corner.
        near.clear();
        for (uint32_t a = first[middle]; a < first[middle + 1]; ++a) {
            const uint32_t t = around[a];
            if (done[t]) continue;
            done[t] = true;
            for (size_t k = 0; k < 3; ++k) {
                const uint32_t c = from[t * 3 + k];
                indices[out++] = c;
                before.push_back(c), near.push_back(c);
                --left[c];
                if (now - worked_out[c] > kRemembered) worked_out[c] = now++;
            }
        }
        // Goes on around the corner that will be forgotten soonest, if it is still there once all around it is drawn.
        middle = kNobody;
        uint32_t oldest = 0;
        for (uint32_t c : near) {
            if (!left[c]) continue;
            const uint32_t age = now - worked_out[c], worth = age + 2 * left[c] <= kRemembered ? age : 0;
            if (middle == kNobody || worth > oldest) middle = c, oldest = worth;
        }
        while (middle == kNobody && !before.empty()) {
            if (left[before.back()]) middle = before.back();
            before.pop_back();
        }
        for (; middle == kNobody && unseen < corners; ++unseen)
            if (left[unseen]) middle = unseen;
    }
}

LongList<uint32_t> arranged_indices(const Scene& scene) {
    LongList<uint32_t> out = scene.indices;
    std::set<uint32_t> glass;  // Where the shapes of glass begin.
    const auto keep = [&](uint32_t mesh, uint32_t Mesh::*lighter) {
        for (;; mesh = scene.meshes[mesh].*lighter) {
            glass.insert(scene.meshes[mesh].gpu.first_index);
            if (scene.meshes[mesh].*lighter == mesh) return;
        }
    };
    for (const Instance& i : scene.instances)
        if (i.transparent) keep(i.mesh, &Mesh::simpler), keep(i.mesh, &Mesh::shadow);
    // Not everything that can be shown is on show yet.
    for (const SceneModel& m : scene.models)
        for (const ModelPart& part : m.model->parts) {
            if (part.material < 0 || !m.model->materials[size_t(part.material)].glass) continue;
            glass.insert(m.first_index + part.mesh.first_index);
            for (const auto* levels : {&part.simpler, &part.shadow})
                for (const ModelLevel& level : *levels) glass.insert(m.first_index + level.mesh.first_index);
        }

    // Many meshes share their triangles.
    std::vector<std::pair<uint32_t, uint32_t>> shapes;  // The first index and how many.
    for (const Mesh& m : scene.meshes)
        if (m.gpu.index_count > 6 && !glass.contains(m.gpu.first_index)) shapes.push_back({m.gpu.first_index, m.gpu.index_count});
    std::sort(shapes.begin(), shapes.end());
    shapes.erase(std::unique(shapes.begin(), shapes.end()), shapes.end());
    // One that overlaps another would be pulled apart. There are none, but nothing forbids them.
    std::vector<std::pair<uint32_t, uint32_t>> apart;
    uint32_t end = 0;
    for (size_t i = 0; i < shapes.size(); ++i) {
        const auto [first, count] = shapes[i];
        const bool alone = first >= end && (i + 1 == shapes.size() || shapes[i + 1].first >= first + count);
        end = std::max(end, first + count);
        if (alone) apart.push_back(shapes[i]);
    }
    std::atomic<size_t> next = 0;
    const auto work = [&] {
        for (size_t i; (i = next++) < apart.size();) arrange_triangles({out.data() + apart[i].first, apart[i].second});
    };
    std::vector<std::thread> helpers(std::max(1u, std::thread::hardware_concurrency()) - 1);
    for (std::thread& t : helpers) t = std::thread(work);
    work();
    for (std::thread& t : helpers) t.join();
    return out;
}

float corners_per_triangle(std::span<const uint32_t> indices, uint32_t remembered) {
    if (indices.empty()) return 0;
    std::vector<uint32_t> worked_out(corners_of(indices));
    uint32_t now = remembered + 1, count = 0;
    for (uint32_t c : indices)
        if (now - worked_out[c] > remembered) worked_out[c] = now++, ++count;
    return float(count) * 3 / float(indices.size());
}

}  // namespace ph
