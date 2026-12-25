#include "play/hunters.h"

#include <fstream>
#include <iterator>

#include "core/json.h"

namespace ph {

std::vector<HunterKind> load_hunter_kinds(const std::string& content, std::string& error) {
    const std::string folder = content + "/characters/", path = folder + "hunters.json";
    std::ifstream in(path, std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(in)), {});
    Json list;
    std::string why = "it is missing";
    if (text.empty() || !Json::parse(text, list, why)) return error = path + ": " + why, std::vector<HunterKind>();
    std::vector<HunterKind> kinds;
    for (const Json& h : list["hunters"].items) {
        if (h["id"].text.empty() || h["model"].text.empty()) return error = path + ": a Hunter has no id or no model", std::vector<HunterKind>();
        kinds.push_back({h["id"].text, h["name"].text, folder + h["model"].text, folder + h["id"].text + "-moves.glb"});
    }
    if (kinds.empty()) error = path + ": there are no Hunters in it";
    return kinds;
}

size_t hunter_of(const std::vector<HunterKind>& kinds, const std::string& id, int player) {
    for (size_t i = 0; i < kinds.size(); ++i)
        if (kinds[i].id == id) return i;
    return size_t(player) / 2 % kinds.size();  // Every other player is on the same side.
}

}  // namespace ph
