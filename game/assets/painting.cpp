#include "assets/painting.h"

#include <algorithm>
#include <cstdlib>
#include <iterator>

namespace ph {
namespace {

constexpr int kFormat = 1;  // Of looks.json.

// The place in each list is the number the paint rules know it by.
constexpr std::string_view kStuff[] = {"steel", "polymer", "leather", "brass", "dark", "rubber", "blued", "laminate", "bakelite", "phosphate",
                                       "anodized", "hide", "suede", "nylon", "skin", "nail", "thread", "chrome", "walnut"};
constexpr std::string_view kFinishes[] = {"none", "mural", "candy", "pearl", "patina", "engraved", "hydro"};
static_assert(std::size(kStuff) == PH_STUFF_WALNUT + 1 && std::size(kFinishes) == PH_FINISH_HYDRO + 1);

int place_in(std::span<const std::string_view> names, std::string_view name) {
    const auto at = std::find(names.begin(), names.end(), name);
    return at == names.end() ? -1 : int(at - names.begin());
}

const Json& named(const Json& list, std::string_view id) {
    static const Json none;
    for (const Json& item : list.items)
        if (item["id"].text == id) return item;
    return none;
}

// "#5a5b60" as linear light.
float4 colour(const std::string& hex) {
    const long v = hex.size() == 7 && hex[0] == '#' ? std::strtol(hex.c_str() + 1, nullptr, 16) : 0;
    auto linear = [](long byte) {
        const float c = float(byte) / 255;
        return c <= 0.04045f ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
    };
    return {linear(v >> 16 & 255), linear(v >> 8 & 255), linear(v & 255), 0};
}

struct Subject {
    const Json &zones, &art, &focus, &flies;
    float low = 0, high = 0;  // Where it begins and ends along x.
    float upper = 1e4f, rear = -1e4f;  // Coloured chrome's two lines, see PaintRules::shape. Gloves have neither.
};

void place_art(const Json& finish, const Subject& subject, PaintRules& rules) {
    const Json &art = finish["art"], &place = art["place"], &focus = art["focus"];
    rules.art.w = art["readsBothWays"].as_bool(false) ? 1.f : 0.f;
    if (place) {
        rules.art = {place["w"].as_float(1), place["x"].as_float(0), place["y"].as_float(0), 0};
    } else if (focus) {  // One point of the artwork goes on the part of the weapon that players look at.
        const float w = subject.focus["h"].as_float(1) * focus["w"].as_float(1);
        rules.art = {w, subject.focus["x"].as_float(0) - (focus["u"].as_float(0) - 0.5f) * w, subject.focus["y"].as_float(0) - (focus["v"].as_float(0) - 0.5f) * w * 0.5f, rules.art.w};
    } else {
        rules.art = {subject.art["w"].as_float(1) * art["scale"].as_float(1), subject.art["x"].as_float(0), subject.art["y"].as_float(0), rules.art.w};
    }
    rules.choice.z = art["tiles"].as_bool(false) ? 1.f : 0.f;
    rules.choice.w = place["turn"].as_bool(false) ? 1.f : 0.f;
}

// Fills in the materials. Each zone takes the first of `sets` that names it.
void place_zones(const Json& names, std::initializer_list<const Json*> sets, PaintRules& rules) {
    for (size_t i = 0; i < std::min<size_t>(names.size(), PH_ZONES); ++i)
        for (const Json* set : sets) {
            const Json& zone = (*set)[names[i].text];
            if (!zone) continue;
            rules.zone_colour[i] = colour(zone["colour"].text);
            rules.zone_stuff[i] = uint32_t(std::max(0, place_in(kStuff, zone["kind"].text)));
            break;
        }
}

void place_finish(const Json& finish, const Json& names, const Subject& subject, bool all_furniture, Looks::Plan& out) {
    PaintRules& rules = out.rules;
    const Json& fade = finish["fade"];
    rules.shape.z = fade[0].as_float(subject.low);
    rules.shape.w = fade[1].as_float(subject.high);
    rules.finish = uint32_t(std::max(0, place_in(kFinishes, finish["family"].text)));
    if (rules.finish == PH_FINISH_NONE) return;
    rules.variant = uint32_t(finish["variant"].as_index(0));
    for (size_t i = 0; i < std::min<size_t>(names.size(), PH_ZONES); ++i)
        for (const Json& covered : finish["covers"].items)
            if (covered.text == names[i].text || (all_furniture && names[i].text == "furniture" && rules.finish != PH_FINISH_ENGRAVED)) rules.zone_colour[i].w = 1;
    for (size_t i = 0; i < PH_FADE_COLOURS; ++i) rules.fade[i] = colour(finish["colours"][i].text);
    if (paint_has_art(rules)) {
        out.art = finish["art"]["picture"].text;
        place_art(finish, subject, rules);
    }
    if (paint_is_chrome(rules)) {
        rules.shape.z = subject.upper;
        rules.shape.w = subject.rear;
        for (size_t i = 0; i < std::min<size_t>(subject.flies.size(), PH_FLIES); ++i) {
            const Json& f = subject.flies[i];
            rules.flies[i] = {f[size_t(0)].as_float(0), f[1].as_float(0), f[2].as_float(0), f[3].as_float(0)};
        }
        // How wide the whole picture lies on the largest copy, which says which of its smaller versions to read.
        rules.art = {max(2.f * 1.1636f * rules.flies[0].z, 1.f), 0, 0, 0};
    }
    const int shift = rules.finish == PH_FINISH_CANDY ? PH_SHIFT_CANDY : paint_is_chrome(rules) ? PH_SHIFT_CHROME : rules.finish == PH_FINISH_PEARL ? PH_SHIFT_PEARL : PH_SHIFT_NONE;
    if (shift != PH_SHIFT_NONE) {
        std::copy(std::begin(rules.fade), std::end(rules.fade), out.shift);
        out.shift[0].w = float(shift);
    }
}

void place_choice(const SkinChoice& skin, const Json& finish, PaintRules& rules) {
    rules.choice.x = saturate(skin.wear);
    // The same number gives the same weapon everywhere, so a finish that has no patterns ignores it.
    rules.choice.y = finish["hasPatternNumber"].as_bool(false) ? float(clamp(float(skin.pattern), 0, 999)) / 100 : 0.f;
}

}  // namespace

bool Looks::read(std::string_view text, Looks& out, std::string& error) {
    if (!Json::parse(text, out.root_, error)) return false;
    if (out.root_["format"].as_index() != kFormat || !out.root_["hunters"][size_t(0)]) error = "The list of finishes is from another version of the game";
    return error.empty();
}

bool Looks::weapon(std::string_view id, const SkinChoice& skin, Plan& out) const {
    const Json &weapon = named(root_["weapons"], id), &finish = named(root_["finishes"], skin.id);
    if (!weapon) return false;
    out = Plan();
    PaintRules& rules = out.rules;
    // The models stand with the muzzle along +z. Here it points along x, from the middle of the weapon.
    const Json &middle = weapon["middle"], &size = weapon["size"];
    rules.axis[0] = {0, 0, 1000, -middle[2].as_float(0)};
    rules.axis[1] = {0, 1000, 0, -middle[1].as_float(0)};
    rules.axis[2] = {-1000, 0, 0, 0};
    const Subject subject{weapon["zones"], weapon["art"], weapon["focus"], weapon["flies"], -0.5f * size[2].as_float(1), 0.5f * size[2].as_float(1),
                          weapon["upper"].as_float(1e4f), weapon["rear"].as_float(-1e4f)};
    rules.shape = {subject.high, size[size_t(0)].as_float(1) * 0.5f * 0.72f, 0, 0};
    rules.soot = weapon["hasMuzzle"].as_bool(false);
    place_zones(root_["weaponZones"], {&finish["zones"], &subject.zones}, rules);
    place_finish(finish, root_["weaponZones"], subject, weapon["paintsFurniture"].as_bool(false), out);
    place_choice(skin, finish, rules);
    return true;
}

const Json& Looks::owner(std::string_view hunter) const {
    const Json& listed = named(root_["hunters"], hunter);
    return listed ? listed : root_["hunters"][size_t(0)];
}

std::vector<std::string> Looks::hunters() const {
    std::vector<std::string> all;
    for (const Json& h : root_["hunters"].items) all.push_back(h["id"].text);
    return all;
}

std::vector<std::string> Looks::kinds_of_gloves() const {
    std::vector<std::string> all;
    for (const Json& g : root_["gloves"].items) all.push_back(g["id"].text);
    for (const Json& h : root_["hunters"].items)
        if (const std::string& own = h["gloves"]["model"].text; std::find(all.begin(), all.end(), own) == all.end()) all.push_back(own);
    return all;
}

Looks::Plan Looks::gloves(const SkinChoice& skin, std::string_view hunter) const {
    const Json &finish = named(root_["gloveSkins"], skin.id), &owner = this->owner(hunter);
    Plan out;
    out.gloves = finish ? finish["model"].text : owner["gloves"]["model"].text;
    const Json& plain = finish ? named(root_["gloves"], out.gloves)["zones"] : owner["gloves"]["zones"];
    static const Json art = [] {
        Json j;
        std::string error;
        Json::parse(R"({"w": 220, "x": 60, "y": 0})", j, error);
        return j;
    }();
    PaintRules& rules = out.rules;
    // Hands lie with the fingers along +z and the back up.
    rules.axis[0] = {0, 0, 1000, 0};
    rules.axis[1] = {1000, 0, 0, 0};
    rules.axis[2] = {0, 1000, 0, 0};
    rules.glove = 1;
    const Subject subject{plain, art, art, art, -100, 100};
    rules.shape = {subject.high, 12, 0, 0};
    place_zones(root_["gloveZones"], {&finish["zones"], &plain, &owner["zones"]}, rules);
    place_finish(finish, root_["gloveZones"], subject, false, out);
    place_choice(skin, finish, rules);
    return out;
}

}  // namespace ph
