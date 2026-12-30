#include "sim/map_file.h"

#include <algorithm>
#include <array>
#include <bit>
#include <charconv>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <iterator>
#include <mutex>

#include "core/json.h"

namespace ph {
namespace {

constexpr int kMostCorners = 512;
constexpr float kFurthest = 500;  // Metres from the middle. Anything beyond is a mistake.

bool inside(float3 p, float3 lo, float3 hi) { return p.x >= lo.x && p.y >= lo.y && p.z >= lo.z && p.x <= hi.x && p.y <= hi.y && p.z <= hi.z; }

// Each function returns false after noting what is wrong, so checks can be chained.
class MapReader {
public:
    MapReader(MapFile& out) : out_(out) {}
    std::string problem;

    bool read(const Json& j) {
        Map& rules = out_.rules;
        if (j["format"].as_index(1) != 1) return fail("The file is written for a newer version of the game");
        if (j["id"] && j["id"].text != map_folder(rules.id)) return fail("The file belongs to another map, \"" + j["id"].text.substr(0, 40) + "\"");
        rules.name = j["name"].text;
        if (rules.name.empty()) return fail("The map has no name");
        if (!box(j["bounds"], "bounds", rules.lo, rules.hi)) return false;
        if (j["sunHeading"] && !number(j["sunHeading"], "sunHeading", -360, 360, out_.sun_heading)) return false;
        if (j["huntSeconds"] && !number(j["huntSeconds"], "huntSeconds", 60, 600, rules.hunt_seconds)) return false;
        if (const Json& sky = j["sky"]) {
            MapSky& s = out_.sky.emplace();
            if (!colour(sky["top"], "sky.top", s.top) || !colour(sky["low"], "sky.low", s.low) || !colour(sky["haze"], "sky.haze", s.haze)) return false;
        }
        const Json& reflection = j["reflection"];
        out_.reflection_lo = rules.lo, out_.reflection_hi = rules.hi;
        out_.reflection_at = float3((rules.lo.x + rules.hi.x) * 0.5f, clamp(2.2f, rules.lo.y, rules.hi.y), (rules.lo.z + rules.hi.z) * 0.5f);
        if (reflection && (!box(reflection, "reflection", out_.reflection_lo, out_.reflection_hi) || !point(reflection["at"], "reflection.at", out_.reflection_at))) return false;
        if (!inside(out_.reflection_at, out_.reflection_lo, out_.reflection_hi)) return fail("reflection.at is outside its own box");
        return each(j["solids"], "solids", 1, [&](const Json& s, const std::string& at) { return solid(s, at); }) &&
               each(j["water"], "water", 0, [&](const Json& w, const std::string& at) {
                   Water water;
                   if (!box(w, at, water.lo, water.hi)) return false;
                   rules.waters.push_back(water);
                   return true;
               }) &&
               each(j["grounds"], "grounds", 0, [&](const Json& g, const std::string& at) { return ground(g, at); }) &&
               each(j["lamps"], "lamps", 0, [&](const Json& l, const std::string& at) { return lamp(l, at); }) &&
               each(j["spots"], "spots", 0, [&](const Json& s, const std::string& at) { return spot(s, at); }) &&
               each(j["spawns"]["hunters"], "spawns.hunters", kPlayersPerSide, [&](const Json& s, const std::string& at) { return spawn(s, at, rules.hunter_spawns); }) &&
               each(j["spawns"]["props"], "spawns.props", kPlayersPerSide, [&](const Json& s, const std::string& at) { return spawn(s, at, rules.prop_spawns); }) &&
               each(j["zones"], "zones", 0, [&](const Json& z, const std::string& at) {
                   MapZone zone{z["name"].text, z["sound"].text, {}, {}};
                   if (zone.sound.empty()) return fail(at + " has no sound");
                   if (!box(z, at, zone.lo, zone.hi)) return false;
                   out_.zones.push_back(std::move(zone));
                   return true;
               }) &&
               each(j["sounds"], "sounds", 0, [&](const Json& s, const std::string& at) {
                   MapSound sound{s["sound"].text, {}};
                   if (sound.sound.empty()) return fail(at + " has no sound");
                   if (!point(s["at"], at + ".at", sound.at)) return false;
                   out_.sounds.push_back(std::move(sound));
                   return true;
               });
    }

private:
    bool fail(std::string why) {
        if (problem.empty()) problem = std::move(why);
        return false;
    }

    template <typename Use>
    bool each(const Json& list, const std::string& name, size_t fewest, Use use) {
        if (list.size() < fewest) return fail(name + " needs at least " + std::to_string(fewest) + ", and has " + std::to_string(list.size()));
        for (size_t i = 0; i < list.size(); ++i)
            if (!use(list[i], name + "[" + std::to_string(i) + "]")) return false;
        return true;
    }

    bool number(const Json& j, const std::string& name, float lowest, float highest, float& out) {
        out = j.as_float(NAN);
        if (out >= lowest && out <= highest) return true;  // False for anything that is not a number.
        return fail(name + " has to be a number from " + std::to_string(int(lowest)) + " to " + std::to_string(int(highest)));
    }
    bool point(const Json& j, const std::string& name, float3& out, float lowest = -kFurthest) {
        if (j.size() != 3) return fail(name + " needs three numbers");
        return number(j[size_t(0)], name, lowest, kFurthest, out.x) && number(j[1], name, lowest, kFurthest, out.y) && number(j[2], name, lowest, kFurthest, out.z);
    }
    bool box(const Json& j, const std::string& name, float3& lo, float3& hi) {
        if (!point(j["lo"], name + ".lo", lo) || !point(j["hi"], name + ".hi", hi)) return false;
        return (lo.x < hi.x && lo.y < hi.y && lo.z < hi.z) || fail(name + ": lo has to be below hi in all three directions");
    }
    // Players and objects have to start inside the map.
    bool place(const Json& j, const std::string& name, float3& at, float& degrees) {
        if (!point(j["at"], name + ".at", at) || (j["yaw"] && !number(j["yaw"], name + ".yaw", -360, 360, degrees))) return false;
        return inside(at, out_.rules.lo, out_.rules.hi) || fail(name + " is outside the bounds of the map");
    }

    bool solid(const Json& j, const std::string& name) {
        static const char* const shapes[] = {"box", "cylinder", "capsule", "hull"};
        StaticSolid s;
        int shape;
        if (!one_of(j["shape"].text, shapes, name + ".shape", shape)) return false;
        if (!find_material(j["material"].text, s.material)) return fail(name + ".material is \"" + j["material"].text.substr(0, 40) + "\", which the game does not know");
        s.shape.kind = SolidShape::Kind(shape);
        if (!point(j["size"], name + ".size", s.shape.size, 0.001f) || !point(j["at"], name + ".at", s.pose.position)) return false;
        if (const Json& turn = j["turn"]) {
            float q[4];
            if (turn.size() != 4) return fail(name + ".turn needs four numbers");
            for (size_t i = 0; i < 4; ++i)
                if (!number(turn[i], name + ".turn", -2, 2, q[i])) return false;
            const float length = std::sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
            if (std::fabs(length - 1) > 0.01f) return fail(name + ".turn is not a rotation");
            s.pose.turn = unit(Quat{q[0], q[1], q[2], q[3]});
        }
        if (s.shape.kind == SolidShape::Kind::kHull && !corners(j["corners"], name + ".corners", s)) return false;
        s.see_through = j["seeThrough"].as_bool(false);
        out_.rules.solids.push_back(s);
        return true;
    }
    // Three numbers for each, one after the other. They are text, because a list of them takes 44 MB while a map is read.
    bool corners(const Json& j, const std::string& name, StaticSolid& s) {
        constexpr size_t kMostCorners = 128;
        std::vector<float> n;
        const char *at = j.text.data(), *end = at + j.text.size();
        for (bool more = true; more;) {
            while (at < end && *at == ' ') ++at;
            double v;
            const auto [stop, e] = std::from_chars(at, end, v);
            if ((more = e == std::errc() && abs(v) <= kFurthest)) n.push_back(float(v)), at = stop;
        }
        if (at != end || n.size() < 12 || n.size() % 3 || n.size() > kMostCorners * 3) return fail(name + " needs three numbers for each of 4 to " + std::to_string(kMostCorners) + " corners, as text");
        std::vector<float3> all;
        const float3 lo = float3(-s.shape.size.x, 0, -s.shape.size.z) * 0.5f, hi = lo + s.shape.size, slack(0.01f);
        for (size_t i = 0; i < n.size(); i += 3) {
            const float3 p(n[i], n[i + 1], n[i + 2]);
            if (!inside(p, lo - slack, hi + slack)) return fail(name + " do not fit into the size");
            all.push_back(p);
        }
        s.hull = std::make_shared<const Hull>(std::move(all));
        return true;
    }
    // One solid for each thing that this ground is made of, all with the same heights.
    bool ground(const Json& j, const std::string& name) {
        Ground g;
        StaticSolid s;
        float3 lowest;
        if (!point(j["at"], name + ".at", lowest) || !number(j["cell"], name + ".cell", 0.1f, 10, g.cell)) return false;
        const Json &rows = j["heights"], &cover = j["cover"];
        g.deep = int(rows.size()), g.across = int(rows[size_t(0)].size());
        if (g.across < 2 || g.deep < 2 || g.across > kMostCorners || g.deep > kMostCorners) return fail(name + ".heights needs 2 to " + std::to_string(kMostCorners) + " rows and columns");
        if (cover.size() + 1 != rows.size()) return fail(name + ".cover needs one row less than heights");
        g.ceiling = j["ceiling"].as_bool(false);
        float top = 0;
        for (const Json& row : rows.items) {
            if (int(row.size()) != g.across) return fail(name + ".heights has rows of different lengths");
            for (const Json& h : row.items) {
                float height;
                if (!number(h, name + ".heights", 0, kFurthest, height)) return false;
                g.heights.push_back(height);
                top = max(top, height);
            }
        }
        std::string all;
        for (const Json& row : cover.items) {
            if (int(row.text.size()) + 1 != g.across) return fail(name + ".cover needs one letter less than heights in every row");
            all += row.text;
        }
        s.shape = {SolidShape::Kind::kGround, {g.cell * float(g.across - 1), max(top, 0.01f), g.cell * float(g.deep - 1)}};
        s.pose.position = lowest + float3(s.shape.size.x * 0.5f, 0, s.shape.size.z * 0.5f);
        size_t used = 0;
        for (const Json& made : j["materials"].items) {
            const std::string letter = made["letter"].text;
            if (letter.size() != 1 || letter == " " || !find_material(made["material"].text, s.material)) return fail(name + ".materials needs a letter and a material that the game knows");
            auto part = std::make_shared<Ground>(g);
            for (char c : all) part->filled.push_back(c == letter[0]), used += c == letter[0];
            if (std::find(part->filled.begin(), part->filled.end(), 1) == part->filled.end()) continue;
            s.ground = std::move(part);
            out_.rules.solids.push_back(s);
        }
        return used + size_t(std::count(all.begin(), all.end(), ' ')) == all.size() || fail(name + ".cover has a letter that is not in its materials");
    }
    template <size_t N>
    bool one_of(const std::string& word, const char* const (&words)[N], const std::string& name, int& out) {
        for (out = 0; out < int(N); ++out)
            if (word == words[out]) return true;
        return fail(name + " is \"" + word.substr(0, 40) + "\", which the game does not know");
    }

    // Written as on the design pages, such as "#ffb45e".
    bool colour(const Json& j, const std::string& name, float3& out) {
        unsigned value = 0;
        if (j.text.size() != 7 || j.text[0] != '#') return fail(name + " has to look like #ffb45e");
        for (size_t i = 1; i < 7; ++i) {
            const char c = j.text[i];
            const int digit = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
            if (digit < 0) return fail(name + " has to look like #ffb45e");
            value = value * 16 + unsigned(digit);
        }
        auto linear = [](unsigned v) {
            const float c = float(v & 255) / 255;
            return c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f);
        };
        out = {linear(value >> 16), linear(value >> 8), linear(value)};
        return true;
    }

    bool lamp(const Json& j, const std::string& name) {
        MapLamp l;
        if (out_.lamps.size() == size_t(kMostLamps)) return fail("The map has more than " + std::to_string(kMostLamps) + " lamps");
        if (!point(j["at"], name + ".at", l.at) || !number(j["radius"], name + ".radius", 0, 50, l.radius) || !colour(j["colour"], name + ".colour", l.colour) ||
            (j["strength"] && !number(j["strength"], name + ".strength", 0, 1000, l.strength)))
            return false;
        l.flicker = j["flicker"].as_bool(false);
        out_.lamps.push_back(l);
        return true;
    }

    bool spot(const Json& j, const std::string& name) {
        LooseSpot s;
        if (!place(j, name, s.at, s.yaw)) return false;
        if (j["tiers"]) {
            s.tiers = 0;
            for (const Json& tier : j["tiers"].items) {
                const int64_t t = tier.as_index();
                if (t < 1 || t > 3) return fail(name + ".tiers may only hold 1, 2 and 3");
                s.tiers = uint8_t(s.tiers | 1 << (t - 1));
            }
            if (!s.tiers) return fail(name + ".tiers has to be a list of tiers, such as [1, 2]");
        }
        out_.rules.spots.push_back(s);
        return true;
    }
    bool spawn(const Json& j, const std::string& name, std::vector<Spawn>& out) {
        Spawn s;
        if (!place(j, name, s.at, s.yaw)) return false;
        s.yaw = radians(s.yaw);
        out.push_back(s);
        return true;
    }

    MapFile& out_;
};

}  // namespace

bool read_map(std::string_view text, MapId id, MapFile& out, std::string& error) {
    out = MapFile();
    out.rules.id = id;
    Json j;
    if (!Json::parse(text, j, error)) return false;
    MapReader reader(out);
    if (reader.read(j)) return true;
    error = reader.problem;
    return false;
}

bool find_material(std::string_view name, Material& out) {
    static const char* const names[] = {"stone", "wood", "metal", "ceramic", "glass", "fabric", "rubber", "plaster", "water", "snow", "ice", "flesh"};
    for (int i = 0; i < int(std::size(names)); ++i)
        if (name == names[i]) return out = Material(i), true;
    return false;
}

const char* map_folder(MapId id) {
    static const char* const folders[kMapCount] = {"village", "workshop", "harbor", "kitchen", "gulch", "baths", "layover", "lido"};
    return folders[int(id)];
}

bool load_map(const std::string& content, MapId id, MapFile& out, std::string& error) {
    // The match, its picture and its sound all ask for the same map. They share what is the same in all of them.
    struct Known {
        std::weak_ptr<const MapFile> map;
        std::string path;
        std::filesystem::file_time_type written;
    };
    static std::mutex mutex;
    static std::array<Known, kMapCount> all;
    const std::string path = content + "/maps/" + map_folder(id) + "/map.json";
    std::error_code none;
    const auto written = std::filesystem::last_write_time(path, none);
    std::lock_guard lock(mutex);
    Known& known = all[size_t(id)];
    if (const auto map = known.map.lock(); map && known.path == path && known.written == written) {
        out = *map;
        out.rules.original = map;
        return true;
    }
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        error = "Could not open " + path;
        return false;
    }
    const std::string text((std::istreambuf_iterator<char>(in)), {});
    if (read_map(text, id, out, error)) {
        const auto map = std::make_shared<const MapFile>(out);
        known = {map, path, written};
        out.rules.original = map;
        return true;
    }
    error = path + ": " + error;
    return false;
}

bool find_map(const std::string& content, MapId id, MapFile& out, std::string& error) {
    if (std::filesystem::exists(content + "/maps/" + map_folder(id) + "/map.json")) return load_map(content, id, out, error);
    out = MapFile();
    out.rules = make_plaza();
    out.rules.id = id;  // Its own objects, on the stand-in ground.
    out.rules.name = map_name(id);
    out.lamps = {{{-14.4f, 0.8f, -2.2f}, 7.5f, {1.0f, 0.46f, 0.14f}, 5, true}, {{-5.0f, 2.4f, -9.75f}, 4.5f, {1.0f, 0.52f, 0.18f}, 1, true}, {{6.3f, 2.6f, -9.95f}, 4.5f, {1.0f, 0.52f, 0.18f}, 1, true}};
    out.reflection_at = {0, 2.2f, 4.5f};
    out.reflection_lo = {-9, 0, -10};
    out.reflection_hi = {10.7f, 12, 15};
    return true;
}

uint32_t fingerprint(const Map& map) {
    uint32_t print = 2166136261u;
    const auto add = [&](uint32_t v) { print = (print ^ v) * 16777619u; };
    const auto add_all = [&](std::initializer_list<float> values) {
        for (float v : values) add(std::bit_cast<uint32_t>(v));
    };
    add(uint32_t(map.id));
    add_all({map.lo.x, map.lo.y, map.lo.z, map.hi.x, map.hi.y, map.hi.z});
    for (const StaticSolid& s : map.solids) {
        const Pose& p = s.pose;
        add(uint32_t(s.shape.kind) | uint32_t(s.material) << 8 | uint32_t(s.see_through) << 16);
        add_all({s.shape.size.x, s.shape.size.y, s.shape.size.z, p.position.x, p.position.y, p.position.z, p.turn.x, p.turn.y, p.turn.z, p.turn.w});
        if (s.hull)
            for (float3 c : s.hull->corners) add_all({c.x, c.y, c.z});
        if (!s.ground) continue;
        add(uint32_t(s.ground->across) << 1 | uint32_t(s.ground->ceiling));
        for (float h : s.ground->heights) add(std::bit_cast<uint32_t>(h));
        for (uint8_t f : s.ground->filled) add(f);
    }
    for (const Water& w : map.waters) add_all({w.lo.x, w.lo.y, w.lo.z, w.hi.x, w.hi.y, w.hi.z});
    return print;
}

}  // namespace ph
