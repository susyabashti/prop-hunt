#include "play/on_stage.h"

#include <fstream>
#include <iterator>
#include <map>
#include <mutex>

namespace ph {

std::shared_ptr<const Surroundings> surroundings_from(const std::string& path, std::string& error) {
    static std::mutex mutex;
    static std::map<std::string, std::shared_ptr<const Surroundings>> known;  // There are only a few such files.
    std::lock_guard lock(mutex);
    if (const auto it = known.find(path); it != known.end()) return it->second;
    std::ifstream in(path, std::ios::binary);
    const std::vector<uint8_t> file((std::istreambuf_iterator<char>(in)), {});
    auto fresh = std::make_shared<Surroundings>();
    if (!fresh->read(file, error)) return error = path + ": " + error, nullptr;
    return known[path] = fresh;
}

float4x4 light_view(float3 from, float3 aim, float left, float right, float top, float bottom) {
    constexpr float kNear = 1, kFar = 9;
    float4x4 fit;
    fit.c[0] = {1 / (right - left), 0, 0, 0};
    fit.c[1] = {0, 1 / (bottom - top), 0, 0};
    fit.c[2] = {0, 0, 1 / (kNear - kFar), 0};
    fit.c[3] = {left / (left - right), top / (top - bottom), kNear / (kNear - kFar), 1};
    return fit * look_along(from, aim - from, {0, 1, 0});
}

float4x4 stage_camera(float away, float left, float right, float top, float bottom) {
    const float w = right - left, h = top - bottom, x = (left + right) / w, y = (bottom + top) / h;
    float4x4 m;
    m.c[0] = {2 * away / w, 0, 0, 0};
    m.c[1] = {0, 2 * away / h, 0, 0};
    m.c[2] = {x, y, 0, -1};
    m.c[3] = {-x * away, -y * away, 0.3f, away};
    return m;
}

}  // namespace ph
