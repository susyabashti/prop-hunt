// Compares what is drawn of a finished map with what is solid in it. Fails if bullets stop in the air or fly through
// something, or if a Hunter can get their eyes into a wall or a pot.
// Usage: surface_check village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] [--list] [--near x,y,z,metres]
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>
#include <string>

#include "anim/clip.h"
#include "assets/model.h"
#include "play/seen_surface.h"
#include "render/ray_tree.h"
#include "render/view.h"
#include "sim/actor.h"
#include "sim/map_file.h"
#include "sim/paths.h"
#include "sim/stance.h"
#include "sim/walker.h"
#include "tests/check.h"

using namespace ph;

namespace {

constexpr float kFloating = 0.12f;  // Metres from a bullet mark to the nearest thing that is drawn.
constexpr float kPassed = 0.12f;    // Metres that something may stick out of what is solid before bullets seem to fly through it.
constexpr float kFar = 1e30f;

struct Random {
    uint32_t state = 12345;
    float next() {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        return float(state >> 8) / 16777216.f;
    }
    float range(float a, float b) { return a + (b - a) * next(); }
};

// The triangles of the finished model. Leaves, nets, loose cloth, glass and what lies outside the map are apart, because
// nobody expects them to stop a bullet or a body.
struct Drawn {
    LongList<RayEntry> hard, all;
    std::vector<std::string> names;  // The material of each object number.
    SeenSurface surface;             // Where the game puts bullet marks.

    bool load(const std::string& path, std::string& error) {
        const std::shared_ptr<const Model> model = load_model(path, error);
        if (!model) return false;
        std::vector<float4x4> places;
        Stance::rest(model->nodes).place(model->nodes, places);
        LongList<RayTriangle> stiff, both, opaque;
        for (const ModelPart& part : model->parts) {
            const ModelMaterial* m = part.material >= 0 ? &model->materials[size_t(part.material)] : nullptr;
            const std::string name = m ? m->name : "";
            names.push_back(name);
            const bool soft = part.cloth || name == "Grass" || name == "leafcore" || name.rfind("far", 0) == 0 || (m && (m->cutout || m->glass));
            const auto corner = [&](uint32_t i) {
                const GpuVertex& v = model->vertices[part.mesh.base_vertex + model->indices[part.mesh.first_index + i]];
                return (places[size_t(part.node)] * float4(v.px, v.py, v.pz, 1)).xyz();
            };
            for (uint32_t t = 0; t < part.mesh.index_count / 3; ++t) {
                const RayTriangle triangle = {corner(t * 3), corner(t * 3 + 1), corner(t * 3 + 2), uint32_t(names.size() - 1), t};
                both.push_back(triangle);
                if (!soft) stiff.push_back(triangle);
                if (!m || !m->glass) opaque.push_back(triangle);
            }
        }
        hard = make_ray_tree(std::move(stiff));
        all = make_ray_tree(std::move(both));
        surface = SeenSurface(std::move(opaque));
        surface.wait();
        return true;
    }
};

float to_box(const RayEntry* box, float3 p) {
    const float3 lo(box[0].x, box[0].y, box[0].z), hi(box[1].x, box[1].y, box[1].z);
    return length(max(max(lo - p, p - hi), float3(0)));
}

float to_triangle(const RayEntry* t, float3 p) {
    const float3 a(t[0].x, t[0].y, t[0].z), ab(t[1].x, t[1].y, t[1].z), ac(t[2].x, t[2].y, t[2].z), ap = p - a;
    const float3 n = cross(ab, ac);
    const float size = dot(n, n);
    if (size > 1e-16f) {
        const float v = dot(cross(ap, ac), n) / size, w = dot(cross(ab, ap), n) / size;
        if (v >= 0 && w >= 0 && v + w <= 1) return abs(dot(ap, n)) / std::sqrt(size);
    }
    const auto edge = [&](float3 from, float3 way) { return length(p - from - way * clamp(dot(p - from, way) / max(dot(way, way), 1e-12f), 0, 1)); };
    return min(edge(a, ab), min(edge(a, ac), edge(a + ab, ac - ab)));
}

// How far the nearest triangle is, or `reach` if there is none that close.
float nearest_drawn(const LongList<RayEntry>& tree, float3 p, float reach, uint32_t box = 0) {
    if (to_box(&tree[box], p) >= reach) return reach;
    const uint32_t first = tree[box].n, triangles = tree[box + 1].n;
    if (!triangles) {
        const bool swapped = to_box(&tree[first + 2], p) < to_box(&tree[first], p);
        reach = nearest_drawn(tree, p, reach, swapped ? first + 2 : first);
        return nearest_drawn(tree, p, reach, swapped ? first : first + 2);
    }
    for (uint32_t i = 0; i < triangles; ++i) reach = min(reach, to_triangle(&tree[first + i * 3], p));
    return reach;
}

// Faults close together count as one place.
struct Faults {
    struct Place {
        int count = 0;
        float worst = 0;
        float3 at, from;
        std::string what;
    };
    std::map<std::string, Place> places;
    int count = 0;

    void add(const std::string& what, float3 at, float3 from, float size) {
        ++count;
        Place& p = places[what + " " + std::to_string(std::lround(at.x / 1.5f)) + " " + std::to_string(std::lround(at.y / 1.5f)) + " " + std::to_string(std::lround(at.z / 1.5f))];
        ++p.count;
        if (size > p.worst) p.worst = size, p.at = at, p.from = from, p.what = what;
    }
    void print(const char* title, size_t most) const {
        std::vector<const Place*> order;
        for (const auto& [key, p] : places) order.push_back(&p);
        std::sort(order.begin(), order.end(), [](const Place* a, const Place* b) { return float(a->count) * a->worst > float(b->count) * b->worst; });
        printf("%s: %d in %zu places\n", title, count, places.size());
        for (size_t i = 0; i < std::min(most, order.size()); ++i) {
            const Place& p = *order[i];
            printf("  %4d x  %5.2f m  %-34s at %7.2f %6.2f %7.2f  seen from %7.2f %6.2f %7.2f\n", p.count, double(p.worst), p.what.c_str(), double(p.at.x), double(p.at.y), double(p.at.z), double(p.from.x), double(p.from.y),
                   double(p.from.z));
        }
    }
};

std::string solid_at(const Map& map, float3 p) {
    float best = 0.03f;
    std::string name = "?";
    for (size_t i = 0; i < map.solids.size(); ++i) {
        const StaticSolid& s = map.solids[i];
        const float3 at = rotate(inverse(s.pose.turn), p - s.pose.position) - float3(0, s.shape.size.y * 0.5f, 0);
        const float3 out = max(max(at - s.shape.size * 0.5f, s.shape.size * -0.5f - at), float3(0));
        if (length(out) < best) best = length(out), name = "solid " + std::to_string(i);
    }
    return name;
}

}  // namespace

int main(int argc, char** argv) {
    int id = 0;
    while (id < kMapCount && (argc < 2 || std::string(argv[1]) != map_folder(MapId(id)))) ++id;
    if (id == kMapCount) return fprintf(stderr, "Usage: surface_check village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] [--list] [--near x,y,z,metres]\n"), 1;
    std::string content = "content", error;
    size_t most = 8;
    float3 middle;
    float around = 0;
    for (int i = 2; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--list") most = 1000;
        else if (a == "--near" && i + 1 < argc) sscanf(argv[++i], "%f,%f,%f,%f", &middle.x, &middle.y, &middle.z, &around);
        else content = a;
    }
    MapFile file;
    Drawn drawn;
    if (!load_map(content, MapId(id), file, error) || !drawn.load(content + "/maps/" + argv[1] + "/map.glb", error)) return fprintf(stderr, "%s\n", error.c_str()), 1;
    const Map& map = file.rules;

    std::vector<SolidShape> shapes = match_shapes();
    const ShapeId dot_shape = ShapeId(shapes.size());
    shapes.push_back({SolidShape::Kind::kBox, {0.01f, 0.01f, 0.01f}});
    const Solids solids(map.solids, shapes, map.waters);
    const auto near_solid = [&](float3 p, float reach) {
        std::vector<Touch> found;
        solids.touches(dot_shape, {p - float3(0, 0.005f, 0), {}}, reach, {}, found);
        return !found.empty();
    };

    // A Hunter runs, jumps, crouches and climbs everywhere, and shoots in all directions.
    const Paths paths(map);
    Random random;
    Faults floating, unmarked, passed, eyes, close;
    size_t shots = 0, steps = 0;
    std::vector<float3> starts;
    for (uint32_t i = 0; i < paths.size(); ++i)
        if (!around || length(paths.anywhere(i) - middle) < around) starts.push_back(paths.anywhere(i));
    const size_t runs = std::min<size_t>(around ? 2000 : 1500, starts.size() * (around ? 20 : 1));
    for (size_t run = 0; run < runs; ++run) {
        Motion m;
        m.position = starts[around ? run % starts.size() : run * starts.size() / runs] + float3(0, 0.02f, 0);
        float yaw = random.range(0, 2 * kPi);
        bool low = false;
        const float3 before = m.position;
        if (!make_room(solids, hunter_shape(), {}, {}, m.position, 0.5f)) continue;
        float up = kHunterEye;
        float3 eye = m.position + float3(0, up, 0);
        // Whoever starts with their eyes in a wall got there through it.
        for (int t = 0; t < kStepsPerSecond * 8; ++t) {
            if (t % 20 == 0) yaw += random.range(-1.2f, 1.2f);
            if (random.next() < 0.01f && (!low || solids.fits(hunter_shape(), {m.position, {}}, {}))) low = !low;
            const float speed = low ? Gait().walk * Crouch().speed : Gait().sprint;
            m = walk(solids, low ? low_hunter_shape() : hunter_shape(), {}, {}, m, float3(-ph::sin(yaw), 0, -ph::cos(yaw)) * speed, random.next() < 0.05f, Gait());
            const float wanted = low ? Crouch().eye : kHunterEye;
            up += clamp(wanted - up, -(kHunterEye - Crouch().eye) / (Crouch().down * kStepsPerSecond), (kHunterEye - Crouch().eye) / (Crouch().up * kStepsPerSecond));
            const float3 now = m.position + float3(0, up, 0), way = now - eye;
            const float far = length(way);
            ++steps;
            if (far > 1e-5f && far < 0.5f) {
                const TreeHit in = follow_ray(drawn.hard.data(), eye, way / far, 0, far, true);
                if (in.distance < kFar) eyes.add(drawn.names[in.object], now, before, 0.1f);
            }
            eye = now;
            const float gap = nearest_drawn(drawn.hard, eye, kNearPlane);
            if (gap < kNearPlane) close.add("near", eye, before, kNearPlane - gap);

            if (t % 12) continue;
            for (int i = 0; i < 12; ++i, ++shots) {
                const float z = random.range(-1, 1), a = random.range(0, 2 * kPi), flat = std::sqrt(1 - z * z);
                const float3 aim(flat * ph::cos(a), z, flat * ph::sin(a));
                Skip skip;
                RayHit hit;
                const float length_to = solids.shot(eye, aim, 60, skip, hit) ? hit.distance : 60;
                if (length_to < 60 && !hit.see_through && (!around || length(hit.point - middle) < around)) {
                    const float gap_to = nearest_drawn(drawn.all, hit.point, 1);
                    if (gap_to > kFloating) floating.add(solid_at(map, hit.point), hit.point, eye, gap_to);
                    float3 mark = hit.point, facing = hit.normal;
                    if (!drawn.surface.meet(aim, mark, facing)) unmarked.add(solid_at(map, hit.point), hit.point, eye, gap_to);
                }
                const TreeHit seen = follow_ray(drawn.hard.data(), eye, aim, 0, length_to - kPassed, false);
                if (seen.distance < kFar) {
                    const float3 at = eye + aim * seen.distance;
                    // The houses and hills behind the edge of the map are out of reach.
                    const bool within = at.x > map.lo.x && at.x < map.hi.x && at.y < map.hi.y && at.z > map.lo.z && at.z < map.hi.z;
                    if (within && (!around || length(at - middle) < around) && !near_solid(at, kPassed)) passed.add(drawn.names[seen.object], at, eye, length_to - seen.distance);
                }
            }
        }
    }
    printf("%s: %zu shots, %zu minutes of walking\n", map.name.c_str(), shots, steps / kStepsPerSecond / 60);
    floating.print("Bullets that stop in the air", most);
    unmarked.print("Bullets that leave their mark on nothing", most);
    passed.print("Bullets that fly through something", most);
    eyes.print("Eyes that get into something", most);
    close.print("Eyes too close to something", most);
    // Before the solids followed the drawing, each of these was 5 to 50 times as many. A few always remain, such as shingles.
    if (!around) {
        const auto few = [&](const char* what, const Faults& f, size_t of, float most_share) {
            const float share = float(f.count) / float(std::max<size_t>(of, 1));
            CHECK(share <= most_share, "%s: %.3f%% of them, at most %.3f%% are fine. Try --list, and see \"What is solid\" in art/maps/README.md", what, double(share * 100), double(most_share * 100));
        };
        // Rocks and drifts are drawn finer than the squares of uneven ground.
        const bool uneven = std::any_of(map.solids.begin(), map.solids.end(), [](const StaticSolid& s) { return s.ground != nullptr; });
        few("bullets stop in the air", floating, shots, uneven ? 0.02f : 0.004f);
        few("bullets leave their mark on nothing", unmarked, shots, uneven ? 0.015f : 0.005f);
        few("bullets fly through something", passed, shots, uneven ? 0.008f : 0.005f);
        few("eyes get into something", eyes, steps, 0.0003f);
        few("eyes are too close to something", close, steps, uneven ? 0.002f : 0.001f);
    }
    return report();
}
