// Checks on reading maps, and on showing props in them.
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <memory>

#include "check.h"
#include "render/ray_tree.h"
#include "render/view.h"
#include "scene/map_scene.h"
#include "sim/map_file.h"

using namespace ph;

namespace {

const std::string kSmallMap = R"({"format":1,"id":"harbor","name":"Test yard","bounds":{"lo":[-10,-1,-10],"hi":[10,6,10]},"sunHeading":90,"huntSeconds":240,"sky":{"top":"#0000ff","low":"#ff00ff","haze":"#ff0000"},
 "solids":[{"shape":"box","size":[20,1,20],"at":[0,-1,0],"material":"stone"},
           {"shape":"cylinder","size":[1,2,1],"at":[3,0,0],"turn":[0,0.7071,0,0.7071],"material":"wood","seeThrough":true},
           {"shape":"hull","size":[2,1,2],"at":[-3,0,0],"material":"metal","corners":"-1 0 -1  1 0 -1  0 0 1  0 1 0"}],
 "lamps":[{"at":[0,2,0],"radius":5,"colour":"#ff8000","strength":2,"flicker":true}],
 "spots":[{"at":[1,0,1],"tiers":[1,3],"yaw":45},{"at":[2,0,1]}],
 "spawns":{"hunters":[{"at":[0,0,0],"yaw":90},{"at":[1,0,0]},{"at":[2,0,0]},{"at":[3,0,0]},{"at":[4,0,0]},{"at":[5,0,0]}],
           "props":[{"at":[0,0,5]},{"at":[1,0,5]},{"at":[2,0,5]},{"at":[3,0,5]},{"at":[4,0,5]},{"at":[5,0,5]}]},
 "zones":[{"name":"Yard","sound":"plaza","lo":[-10,-1,-10],"hi":[10,6,10]}],
 "sounds":[{"sound":"fountain","at":[2,1,-3]}]})";

std::string with(const std::string& from, const std::string& to) {
    std::string text = kSmallMap;
    const size_t at = text.find(from);
    CHECK(at != std::string::npos, "the test map has no %s", from.c_str());
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

void a_map_reads_as_it_was_written() {
    MapFile m;
    std::string error;
    CHECK(read_map(kSmallMap, MapId::kHarbor, m, error), "%s", error.c_str());
    if (!error.empty()) return;
    const Map& r = m.rules;
    CHECK(r.id == MapId::kHarbor && r.name == "Test yard" && r.lo.y == -1 && r.hi.x == 10 && m.sun_heading == 90 && r.hunt_seconds == 240 && m.sky && m.sky->top.z == 1 && m.sky->haze.x == 1, "the first lines differ");
    CHECK(r.solids.size() == 3 && r.solids[0].material == Material::kStone && !r.solids[0].see_through && r.solids[1].see_through && r.solids[1].shape.kind == SolidShape::Kind::kCylinder, "the solids differ");
    CHECK(r.solids[2].shape.kind == SolidShape::Kind::kHull && !r.solids[0].hull && r.solids[2].hull && r.solids[2].hull->corners.size() == 4 && r.solids[2].hull->corners.back().y == 1, "the shape made of corners differs");
    Map moved = r;
    auto corners = r.solids[2].hull->corners;
    corners[3].y = 0.9f;
    moved.solids[2].hull = std::make_shared<const Hull>(corners);
    CHECK(fingerprint(moved) != fingerprint(r), "nobody notices a moved corner");
    CHECK(length(rotate(r.solids[1].pose.turn, {1, 0, 0}) - float3(0, 0, -1)) < 1e-3f, "a quarter turn went the wrong way");
    CHECK(r.spots.size() == 2 && r.spots[0].tiers == 0b101 && r.spots[0].yaw == 45 && r.spots[1].tiers == 0b111, "the spots differ");
    CHECK(r.hunter_spawns.size() == 6 && r.prop_spawns.size() == 6 && std::fabs(r.hunter_spawns[0].yaw - kPi / 2) < 1e-5f, "the starting places differ");
    CHECK(m.lamps.size() == 1 && m.lamps[0].flicker && m.lamps[0].colour.x == 1 && std::fabs(m.lamps[0].colour.y - 0.2159f) < 1e-3f && m.lamps[0].colour.z == 0, "the lamp differs");
    CHECK(m.sounds.size() == 1 && m.sounds[0].sound == "fountain" && m.sounds[0].at.z == -3, "the sound differs");
    CHECK(m.zones.size() == 1 && m.zones[0].sound == "plaza" && m.reflection_at.y > 0 && m.reflection_hi.x == 10, "the zones or the reflection differ");
}

void broken_maps_give_a_reason() {
    const struct {
        const char *what, *from, *to, *reason;
    } cases[] = {
        {"not JSON", "\"solids\":[", "\"solids\":", ""},
        {"a newer version", "\"format\":1", "\"format\":2", "newer"},
        {"another map's file", "\"id\":\"harbor\"", "\"id\":\"village\"", "another map"},
        {"no name", "\"name\":\"Test yard\"", "\"name\":\"\"", "name"},
        {"bounds inside out", "\"lo\":[-10,-1,-10]", "\"lo\":[-10,7,-10]", "bounds"},
        {"a size of nothing", "\"size\":[20,1,20]", "\"size\":[20,0,20]", "solids[0].size"},
        {"a size too large", "\"size\":[20,1,20]", "\"size\":[20,1,1e30]", "solids[0].size"},
        {"text for a number", "\"at\":[0,-1,0]", "\"at\":[0,\"x\",0]", "solids[0].at"},
        {"too few numbers", "\"at\":[0,-1,0]", "\"at\":[0,-1]", "solids[0].at"},
        {"an unknown shape", "\"cylinder\"", "\"cone\"", "cone"},
        {"an unknown material", "\"wood\"", "\"jelly\"", "jelly"},
        {"a turn that also stretches", "0.7071,0,0.7071", "0.9,0,0.9", "not a rotation"},
        {"a corner that is cut off", "  0 1 0\"}]", "  0 1\"}]", "solids[2].corners"},
        {"too few corners", "  0 0 1  0 1 0\"", "  0 0 1\"", "solids[2].corners"},
        {"a corner that is no number", "  0 1 0\"", "  0 x 0\"", "solids[2].corners"},
        {"a corner outside its size", "  0 1 0\"", "  0 3 0\"", "solids[2].corners"},
        {"no corners", "\"corners\"", "\"points\"", "solids[2].corners"},
        {"a colour by name", "\"#ff8000\"", "\"orange\"", "lamps[0].colour"},
        {"a colour with a wrong letter", "\"#ff8000\"", "\"#ff80g0\"", "lamps[0].colour"},
        {"a fourth tier", "\"tiers\":[1,3]", "\"tiers\":[1,4]", "spots[0].tiers"},
        {"tiers as one number", "\"tiers\":[1,3]", "\"tiers\":5", "spots[0].tiers"},
        {"a spot outside the map", "\"at\":[2,0,1]", "\"at\":[20,0,1]", "spots[1]"},
        {"too few starting places", "{\"at\":[0,0,5]},", "", "spawns.props"},
        {"a sound without a name", "\"sound\":\"fountain\"", "\"sound\":\"\"", "sounds[0]"},
        {"a sound that is nowhere", "\"at\":[2,1,-3]", "\"at\":[2,1]", "sounds[0].at"},
        {"a silent zone", "\"sound\":\"plaza\"", "\"sound\":\"\"", "zones[0]"},
    };
    for (const auto& c : cases) {
        MapFile m;
        std::string error;
        const bool read = read_map(with(c.from, c.to), MapId::kHarbor, m, error);
        CHECK(!read && !error.empty() && error.find(c.reason) != std::string::npos, "%s: %s", c.what, read ? "was accepted" : error.c_str());
    }
    // Cut off anywhere, the file is refused and nothing crashes.
    for (size_t cut = 0; cut < kSmallMap.size(); cut += 7) {
        MapFile m;
        std::string error;
        CHECK(!read_map(std::string_view(kSmallMap).substr(0, cut), MapId::kHarbor, m, error) && !error.empty(), "a file cut off after %zu letters was accepted", cut);
    }
}

// The match, its picture and its sound each load the map. The hulls take 8 to 11 MB, so they share them.
void all_who_load_a_map_share_its_hulls() {
    std::string error;
    MapFile a, b;
    CHECK(load_map(PH_CONTENT, MapId::kGulch, a, error) && load_map(PH_CONTENT, MapId::kGulch, b, error), "%s", error.c_str());
    CHECK(a.rules.solids.size() == b.rules.solids.size() && fingerprint(a.rules) == fingerprint(b.rules), "the second one to load a map gets another");
    size_t hulls = 0, apart = 0;
    for (size_t i = 0; i < min(a.rules.solids.size(), b.rules.solids.size()); ++i)
        if (a.rules.solids[i].hull) ++hulls, apart += a.rules.solids[i].hull != b.rules.solids[i].hull;
    CHECK(hulls > 0 && apart == 0, "%zu of %zu hulls are there twice", apart, hulls);
}

void finished_maps_keep_the_rules() {
    for (int i = 0; i < kMapCount; ++i) {
        const MapId id = MapId(i);
        const std::string path = std::string(PH_CONTENT) + "/maps/" + map_folder(id) + "/map.json";
        if (!std::filesystem::exists(path)) continue;
        MapFile m;
        std::string error;
        const bool read = load_map(PH_CONTENT, id, m, error);
        CHECK(read, "%s", error.c_str());
        if (!read) continue;
        Scene scene;
        CHECK(load_map_scene(PH_CONTENT, m, scene, error), "%s: %s", map_folder(id), error.c_str());
        CHECK(!scene.instances.empty() && scene.lights.size() == m.lamps.size(), "%s draws nothing", map_folder(id));
        CHECK(scene.still_count() + scene.wheels.size() == scene.instances.size(), "%s has still things after its wheels", map_folder(id));
        CHECK(!scene.wheels.empty() == (id == MapId::kWorkshop || id == MapId::kLayover), "%s has %zu wheels", map_folder(id), scene.wheels.size());
    }
}

void wheels_go_round_their_axles() {
    MapFile m;
    Scene scene;
    std::string error;
    if (!load_map(PH_CONTENT, MapId::kWorkshop, m, error) || !load_map_scene(PH_CONTENT, m, scene, error)) {
        CHECK(false, "%s", error.c_str());
        return;
    }
    for (const Wheel& w : scene.wheels) {
        const float4x4& now = scene.instances[w.instance].transform;
        const float once = w.turn->times.back();
        const auto at = [&](double seconds) {
            turn_wheels(scene, seconds);
            return now;
        };
        const float4x4 start = at(0), later = at(once * 0.1), end = at(once * 1000.0);
        CHECK(length(start.c[0].xyz() - end.c[0].xyz()) < 2e-3f, "a wheel jumps when it has gone round");
        CHECK(abs(dot(start.c[0].xyz(), later.c[0].xyz()) - ph::cos(0.2f * kPi)) < 1e-3f, "a wheel does not turn evenly");
        CHECK(dot(start.c[2].xyz(), later.c[2].xyz()) > 0.9999f && length(start.c[3].xyz() - later.c[3].xyz()) == 0, "a wheel leaves its axle");
    }
}

// Shadows are drawn from the faces that look at the sun, so a wall without an outer side casts none, and the sun shines
// into the room behind it. Looks around from every place an object can lie.
void the_sun_stays_outside() {
    for (int i = 0; i < kMapCount; ++i) {
        MapFile m;
        Scene scene;
        std::string error;
        if (!load_map(PH_CONTENT, MapId(i), m, error) || !load_map_scene(PH_CONTENT, m, scene, error)) {
            CHECK(false, "%s", error.c_str());
            continue;
        }
        const LongList<RayEntry> tree = make_ray_tree(still_triangles(scene));
        const auto facing = [&](const TreeHit& hit) {
            const Instance& object = scene.instances[hit.object];
            const GpuMesh& mesh = scene.meshes[object.mesh].gpu;
            float3 c[3];
            for (uint32_t k = 0; k < 3; ++k) {
                const GpuVertex& v = scene.vertices[mesh.base_vertex + scene.indices[mesh.first_index + hit.triangle * 3 + k]];
                c[k] = (object.transform * float4(v.px, v.py, v.pz, 1)).xyz();
            }
            return cross(c[1] - c[0], c[2] - c[0]);
        };
        const float3 sun = make_frame(scene, scene.daylight.look(), {}, 1600, 1000, 0, 0, nullptr).sun_direction.xyz();
        int seen = 0, wrong = 0;
        float3 where;
        constexpr int kLooks = 400;
        for (const LooseSpot& spot : m.rules.spots) {
            const float3 eye = spot.at + float3(0, 1.5f, 0);
            for (int k = 0; k < kLooks; ++k) {
                const float y = 1 - (2 * float(k) + 1) / kLooks, flat = std::sqrt(1 - y * y), turn = 2.399963f * float(k);
                const float3 way(flat * ph::cos(turn), y, flat * ph::sin(turn));
                const TreeHit hit = follow_ray(tree.data(), eye, way, 0.001f, 60, false);
                if (hit.distance >= PH_RAY_MISSED) continue;
                const float3 out = normalize(facing(hit)), at = eye + way * hit.distance + out * 0.001f;
                if (at.x < m.rules.lo.x || at.x > m.rules.hi.x || at.z < m.rules.lo.z || at.z > m.rules.hi.z || dot(out, way) > 0) continue;
                ++seen;
                if (dot(out, sun) < 0.08f) continue;
                bool shaded = false, shadow = false;
                float3 from = at;
                for (TreeHit way_out; !shadow && (way_out = follow_ray(tree.data(), from, sun, 0.0005f, 200, false)).distance < PH_RAY_MISSED;) {
                    shaded = true;
                    shadow = scene.instances[way_out.object].cutout || dot(facing(way_out), sun) > 0;
                    from = from + sun * (way_out.distance + 0.0005f);
                }
                if (shaded && !shadow) ++wrong, where = at;
            }
        }
        CHECK(seen > 30000 && wrong < seen / 1000, "%s: the sun shines through walls onto %d of %d places, such as %.1f %.1f %.1f", map_folder(MapId(i)), wrong, seen, where.x,
              where.y, where.z);
    }
}

void props_change_places_without_a_trace() {
    Scene scene;
    PropsOnShow props;
    std::string error;
    if (!props.load(PH_CONTENT, MapId::kVillage, 3, scene, error)) {
        CHECK(false, "%s", error.c_str());
        return;
    }
    const auto visible = [&] { return std::count_if(scene.instances.begin(), scene.instances.end(), [](const Instance& i) { return i.shown; }); };
    CHECK(props.most() == 3 && visible() == 0 && scene.still_count() == 0, "%d places, %ld visible", props.most(), long(visible()));
    const std::vector<int> village = forms_of(MapId::kVillage);
    // Every prop stands on its base, about as large as the match believes it is.
    for (int form : village) {
        const uint32_t before = scene.rearranged;
        props.show(scene, 1, form, {{2, 1, 3}, turned_by(0)});
        CHECK(scene.rearranged == before + 1, "a new shape was not noticed");
        Aabb all = {float3(1e9f), float3(-1e9f)};
        for (const Instance& i : scene.instances) {
            if (!i.shown) continue;
            const Aabb& b = scene.meshes[i.mesh].bounds;
            for (int c = 0; c < 8; ++c) {
                const float3 at = (i.transform * float4(c & 1 ? b.hi.x : b.lo.x, c & 2 ? b.hi.y : b.lo.y, c & 4 ? b.hi.z : b.lo.z, 1)).xyz();
                all = {min(all.lo, at), max(all.hi, at)};
            }
        }
        const Form& f = form_table()[size_t(form)];
        const float3 size = all.hi - all.lo, off = size - f.size;
        CHECK(std::fabs(all.lo.y - 1) < 0.02f && std::fabs(off.x) < 0.05f && std::fabs(off.y) < 0.05f && std::fabs(off.z) < 0.05f, "%s stands at %.3f and is %.2f x %.2f x %.2f", f.id, all.lo.y, size.x, size.y, size.z);
    }
    // Two of the same look the same, and moving one does not rearrange anything.
    props.show(scene, 0, village[1], {{0, 0, 0}, turned_by(0)});
    props.show(scene, 1, village[1], {{4, 0, 0}, turned_by(1)});
    const uint32_t before = scene.rearranged;
    props.show(scene, 1, village[1], {{5, 0, 0}, turned_by(2)});
    props.fade(scene, 1, 0.5f);
    CHECK(scene.rearranged == before, "moving or fading a prop rearranged the scene");
    CHECK(std::count_if(scene.instances.begin(), scene.instances.end(), [](const Instance& i) { return i.shown && i.fade == 0.5f; }) == visible() / 2, "one of two props fades, and not all of it does");
    props.fade(scene, 1, 1);
    const size_t each = scene.instances.size() / 3;
    for (size_t p = 0; p < each; ++p) {
        const Instance &a = scene.instances[p], &b = scene.instances[each + p];
        CHECK(a.shown == b.shown && a.mesh == b.mesh && a.material == b.material && a.transparent == b.transparent && a.cutout == b.cutout && a.hunter == b.hunter, "two copies of one prop differ");
    }
    // Another map's prop, and none at all, both leave the place empty.
    for (int form : {forms_of(MapId::kHarbor)[0], -1}) {
        props.show(scene, 0, form, {});
        props.show(scene, 1, form, {});
        CHECK(visible() == 0, "form %d shows something", form);
    }
}

}  // namespace

void check_maps() {
    a_map_reads_as_it_was_written();
    broken_maps_give_a_reason();
    all_who_load_a_map_share_its_hulls();
    finished_maps_keep_the_rules();
    wheels_go_round_their_axles();
    the_sun_stays_outside();
    props_change_places_without_a_trace();
}
