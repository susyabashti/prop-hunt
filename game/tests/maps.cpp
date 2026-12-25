// Checks on reading maps, and on showing props in them.
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <memory>

#include "check.h"
#include "scene/map_scene.h"
#include "sim/map_file.h"

using namespace ph;

namespace {

const std::string kSmallMap = R"({"format":1,"id":"harbor","name":"Test yard","bounds":{"lo":[-10,-1,-10],"hi":[10,6,10]},"sunHeading":90,
 "solids":[{"shape":"box","size":[20,1,20],"at":[0,-1,0],"material":"stone"},
           {"shape":"cylinder","size":[1,2,1],"at":[3,0,0],"turn":[0,0.7071,0,0.7071],"material":"wood","seeThrough":true}],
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
    CHECK(r.id == MapId::kHarbor && r.name == "Test yard" && r.lo.y == -1 && r.hi.x == 10 && m.sun_heading == 90, "the first lines differ");
    CHECK(r.solids.size() == 2 && r.solids[0].material == Material::kStone && !r.solids[0].see_through && r.solids[1].see_through && r.solids[1].shape.kind == SolidShape::Kind::kCylinder, "the solids differ");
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
    finished_maps_keep_the_rules();
    props_change_places_without_a_trace();
}
