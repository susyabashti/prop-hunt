#include "core/json.h"

#include <charconv>
#include <cmath>

namespace ph {
namespace {

struct Reader {
    const char *at, *end;
    const char* problem = nullptr;

    bool fail(const char* why) {
        if (!problem) problem = why;
        return false;
    }
    void skip_space() {
        while (at < end && (*at == ' ' || *at == '\n' || *at == '\r' || *at == '\t')) ++at;
    }
    bool take(char c) {
        skip_space();
        if (at == end || *at != c) return false;
        ++at;
        return true;
    }
    bool word(std::string_view w) {
        if (size_t(end - at) < w.size() || std::string_view(at, w.size()) != w) return fail("unknown word");
        at += w.size();
        return true;
    }
    bool hex4(uint32_t& out) {
        if (end - at < 4) return fail("text ends inside a character code");
        auto [stop, e] = std::from_chars(at, at + 4, out, 16);
        if (e != std::errc() || stop != at + 4) return fail("bad character code");
        at += 4;
        return true;
    }
    static void add_utf8(std::string& s, uint32_t c) {
        if (c < 0x80) s += char(c);
        else if (c < 0x800) s += {char(0xC0 | c >> 6), char(0x80 | (c & 63))};
        else if (c < 0x10000) s += {char(0xE0 | c >> 12), char(0x80 | (c >> 6 & 63)), char(0x80 | (c & 63))};
        else s += {char(0xF0 | c >> 18), char(0x80 | (c >> 12 & 63)), char(0x80 | (c >> 6 & 63)), char(0x80 | (c & 63))};
    }
    bool string(std::string& out) {
        if (!take('"')) return fail("expected text in quotes");
        while (at < end && *at != '"') {
            if (uint8_t(*at) < 0x20) return fail("line break inside text");
            if (*at != '\\') {
                out += *at++;
                continue;
            }
            if (++at == end) break;
            const char c = *at++;
            switch (c) {
                case '"': case '\\': case '/': out += c; break;
                case 'b': out += '\b'; break;
                case 'f': out += '\f'; break;
                case 'n': out += '\n'; break;
                case 'r': out += '\r'; break;
                case 't': out += '\t'; break;
                case 'u': {
                    uint32_t code, low;
                    if (!hex4(code)) return false;
                    if (code >= 0xD800 && code < 0xDC00) {  // Two codes together make one character.
                        if (end - at < 2 || at[0] != '\\' || at[1] != 'u') return fail("half of a character");
                        at += 2;
                        if (!hex4(low)) return false;
                        if (low < 0xDC00 || low > 0xDFFF) return fail("half of a character");
                        code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00);
                    }
                    add_utf8(out, code);
                    break;
                }
                default: return fail("unknown escape in text");
            }
        }
        if (at == end) return fail("text never ends");
        ++at;
        return true;
    }
    bool value(Json& out, int depth) {
        if (depth > 64) return fail("nested too deeply");
        skip_space();
        if (at == end) return fail("ends too soon");
        switch (*at) {
            case '{':
                ++at;
                out.kind = Json::Kind::kObject;
                if (take('}')) return true;
                do {
                    auto& field = out.fields.emplace_back();
                    if (!string(field.first)) return false;
                    if (!take(':')) return fail("expected a colon");
                    if (!value(field.second, depth + 1)) return false;
                } while (take(','));
                return take('}') || fail("expected a comma or closing brace");
            case '[':
                ++at;
                out.kind = Json::Kind::kList;
                if (take(']')) return true;
                do {
                    if (!value(out.items.emplace_back(), depth + 1)) return false;
                } while (take(','));
                return take(']') || fail("expected a comma or closing bracket");
            case '"': out.kind = Json::Kind::kString; return string(out.text);
            case 't': out.kind = Json::Kind::kBool; out.number = 1; return word("true");
            case 'f': out.kind = Json::Kind::kBool; return word("false");
            case 'n': return word("null");
            default: {
                auto [stop, e] = std::from_chars(at, end, out.number);
                if (e != std::errc() || !std::isfinite(out.number)) return fail("expected a value");
                at = stop;
                out.kind = Json::Kind::kNumber;
                return true;
            }
        }
    }
};

const Json kNothing;

}  // namespace

bool Json::parse(std::string_view text, Json& out, std::string& error) {
    out = Json();
    Reader r{text.data(), text.data() + text.size()};
    bool ok = r.value(out, 0);
    if (ok) {
        r.skip_space();
        if (r.at != r.end) ok = r.fail("extra text at the end");
    }
    if (!ok) error = "Bad JSON at byte " + std::to_string(r.at - text.data()) + ": " + r.problem;
    return ok;
}

const Json& Json::operator[](std::string_view name) const {
    for (const auto& [key, value] : fields)
        if (key == name) return value;
    return kNothing;
}
const Json& Json::operator[](size_t index) const { return index < items.size() ? items[index] : kNothing; }

int64_t Json::as_index(int64_t otherwise) const {
    return kind == Kind::kNumber && number >= 0 && number < 9e15 && number == std::floor(number) ? int64_t(number) : otherwise;
}

}  // namespace ph
