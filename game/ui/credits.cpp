#include "ui/credits.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iterator>

#include "core/json.h"

namespace ph {
namespace {

bool is_letter(char c) { return std::isalpha(static_cast<unsigned char>(c)) != 0; }
bool in_capitals(const std::string& s) {
    return std::any_of(s.begin(), s.end(), is_letter) && std::none_of(s.begin(), s.end(), [](char c) { return c >= 'a' && c <= 'z'; });
}

// The files break their lines at some width of their own. Here a line lasts until the paragraph does, so that it
// can be broken to fit any page. Only spaces and lines made of dashes are lost.
std::vector<std::string> paragraphs(const std::string& text) {
    std::vector<std::string> all, lines;
    const auto end_paragraph = [&] {
        const auto is_title = [&](size_t i) {
            const std::string &line = lines[i], &next = lines[i + 1];
            return in_capitals(line) && line.size() < 60 && (line.find(' ') == std::string::npos || (is_letter(next[0]) && !in_capitals(next)));
        };
        size_t from = 0;
        while (from + 1 < lines.size() && is_title(from)) all.push_back(lines[from++]);  // On its own.
        std::string joined;
        for (; from < lines.size(); ++from) joined += (joined.empty() ? "" : " ") + lines[from];
        if (!joined.empty()) all.push_back(std::move(joined));
        lines.clear();
    };
    for (size_t at = 0; at < text.size();) {
        const size_t end = std::min(text.find('\n', at), text.size());
        std::string line;
        for (; at < end; ++at) {
            const bool space = text[at] == ' ' || text[at] == '\t' || text[at] == '\r';
            if (!space) line += text[at];
            else if (!line.empty() && line.back() != ' ') line += ' ';
        }
        ++at;
        if (!line.empty() && line.back() == ' ') line.pop_back();
        if (line.empty()) end_paragraph();
        else if (line.find_first_not_of("-=") != std::string::npos) lines.push_back(std::move(line));
    }
    end_paragraph();
    return all;
}

}  // namespace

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
        Credit c{e["group"].text, e["name"].text, e["by"].text, e["use"].text, e["licence"].text, e["short"].text, e["url"].text, {}};
        if (e["text"]) {
            c.text = paragraphs(read(e["text"].text));
            if (e["about"]) c.text.insert(c.text.begin(), e["about"].text);  // What we made of it, which some licences want to be told.
        }
        else c.text = {e["about"].text, "We name them because they earned it."};
        credits.push_back(std::move(c));
    }
    return credits;
}

}  // namespace ph
