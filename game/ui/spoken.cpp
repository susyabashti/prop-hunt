#include "ui/spoken.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iterator>
#include <utility>
#include <vector>

namespace ph {
namespace {

bool digit(char c) { return c >= '0' && c <= '9'; }

}  // namespace

void add_words(std::string& line, std::string_view more, std::string_view between) {
    if (more.empty()) return;
    if (!line.empty()) {
        const bool ended = line.back() == '.' || line.back() == '!' || line.back() == '?' || line.ends_with("”");
        line += ended ? " " : between;
    }
    line += more;
}

std::string count_of(int n, std::string_view one, std::string_view many) { return std::to_string(n) + " " + std::string(n == 1 ? one : many); }

std::string place_of(int index, int count) { return std::to_string(index + 1) + " of " + std::to_string(count); }

std::string spoken_time(float seconds) {
    const int all = std::max(int(std::ceil(seconds - 0.001f)), 0), minutes = all / 60, rest = all % 60;
    std::string out;
    if (minutes) out = count_of(minutes, "minute", "minutes");
    if (rest || !minutes) out += (minutes ? " " : "") + count_of(rest, "second", "seconds");
    return out;
}

std::string spelled(std::string_view letters) {
    std::string out;
    for (const char c : letters) add_words(out, {&c, 1}, ", ");
    return out;
}

std::string spoken_key(std::string_view label) {
    static constexpr std::pair<std::string_view, std::string_view> names[] = {
        {"Esc", "Escape"},     {"↑", "up"},        {"↓", "down"},          {"←", "left"},           {"→", "right"},          {"pad-cross", "Cross"}, {"pad-circle", "Circle"},
        {"pad-square", "Square"}, {"pad-triangle", "Triangle"}, {"-", "minus"},  {"=", "equals"},  {"[", "left bracket"}, {"]", "right bracket"}, {";", "semicolon"},
        {"'", "quote"},        {",", "comma"},     {".", "period"},        {"/", "slash"},          {"\\", "backslash"},     {"`", "backtick"}};
    // A chip with several keys has a space between them: "Q E", "↑ ↓ ← →". So do names such as "Right stick".
    std::vector<std::string> keys;
    bool several = true;
    for (size_t at = 0; at < label.size();) {
        const size_t end = std::min(label.find(' ', at), label.size());
        const std::string_view key = label.substr(at, end - at);
        const auto known = std::find_if(std::begin(names), std::end(names), [&](const auto& n) { return n.first == key; });
        if (known == std::end(names) && key.size() > 2) several = false;
        keys.emplace_back(known == std::end(names) ? key : known->second);
        at = end + 1;
    }
    std::string out;
    for (size_t i = 0; i < keys.size(); ++i) add_words(out, keys[i], !several ? " " : i + 1 == keys.size() ? " and " : ", ");
    return out;
}

std::string for_the_ear(std::string_view text) {
    std::string out;
    for (size_t at = 0; at < text.size();) {
        const std::string_view rest = text.substr(at);
        const auto is = [&](std::string_view sign, std::string_view words) {
            if (!rest.starts_with(sign)) return false;
            out += words, at += sign.size();
            return true;
        };
        const bool number = !out.empty() && digit(out.back());
        if (number && rest.size() > 3 && digit(rest[3]) && is(" v ", " versus ")) continue;
        if (number && rest.size() > 2 && rest[0] == ':' && digit(rest[1]) && digit(rest[2])) {  // A clock.
            size_t from = out.size();
            while (from > 0 && digit(out[from - 1])) --from;
            const int minutes = std::atoi(out.c_str() + from);
            out.resize(from);
            out += spoken_time(float(minutes * 60 + (rest[1] - '0') * 10 + rest[2] - '0'));
            at += 3;
            continue;
        }
        if (is(" – ", " to ") || is(" | ", ", ") || is("“", "") || is("”", "") || is("…", "") || (number && (is("%", " percent") || is("°", " degrees")))) continue;
        out += text[at++];
    }
    return out;
}

}  // namespace ph
