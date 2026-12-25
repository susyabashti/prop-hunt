// Ways to walk around a map, for bots. Worked out once from the solid shapes.
#pragma once
#include <memory>
#include <vector>

#include "sim/map.h"

namespace ph {

class Paths {
public:
    explicit Paths(const Map& map);

    // Points to walk through from one place to another, the last being the goal. Empty if there is no way.
    // It goes as near as possible to a goal that nobody can stand at, such as the top of a shelf.
    // It goes round `things` if there is any other way.
    struct Thing {
        Pose pose;
        float3 size;
    };
    std::vector<float3> find(float3 from, float3 to, const std::vector<Thing>& things = {}) const;
    // A random place to stand, never one that cannot be reached.
    float3 anywhere(uint32_t random) const { return nodes_[reachable_[random % reachable_.size()]].at; }
    size_t size() const { return reachable_.size(); }

private:
    struct Node {
        float3 at;
        std::vector<uint32_t> next;
        bool reachable = false;
    };
    int nearest(float3 p, bool reachable) const;
    std::vector<Node> nodes_;
    std::vector<uint32_t> reachable_;
    float3 lo_;
    int across_ = 0, deep_ = 0;
    std::vector<std::vector<uint32_t>> columns_;
};

// The ways around this map. Keeps the last one, because working them out takes about a second.
std::shared_ptr<const Paths> paths_around(const Map& map);

}  // namespace ph
