#include "ui/credits.h"

#include <fstream>
#include <iterator>

#include "core/json.h"

namespace ph {

std::vector<Credit> read_credits(const std::string& content, std::string& error) {
    error.clear();
    const auto read = [&](const std::string& name) {
        std::ifstream in(content + "/" + name, std::ios::binary);
        std::string text(std::istreambuf_iterator<char>(in), {});
        if (text.empty() && error.empty()) error = "Could not open " + name;
        return text;
    };
    std::vector<Credit> credits;
    Json list;
    const std::string file = read("licences/licences.json");
    if (file.empty() || !Json::parse(file, list, error)) return credits;
    for (const Json& e : list["entries"].items) {
        Credit c{e["group"].text, e["name"].text, e["by"].text, e["use"].text, e["licence"].text, e["url"].text, {}};
        if (e["text"]) c.text = read(e["text"].text);
        credits.push_back(std::move(c));
    }
    return credits;
}

}  // namespace ph
