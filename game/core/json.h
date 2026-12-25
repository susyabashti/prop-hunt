// Reads JSON text. Only what the asset files need: no writing, no comments.
#pragma once
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ph {

class Json {
public:
    enum class Kind { kNull, kBool, kNumber, kString, kList, kObject };

    // Returns false and explains in `error` if the text is not valid.
    static bool parse(std::string_view text, Json& out, std::string& error);

    Kind kind = Kind::kNull;
    double number = 0;  // Also 0 or 1 for true and false.
    std::string text;
    std::vector<Json> items;
    std::vector<std::pair<std::string, Json>> fields;

    explicit operator bool() const { return kind != Kind::kNull; }
    size_t size() const { return items.size(); }
    // Missing fields and items give a null value, so lookups can be chained without checks.
    const Json& operator[](std::string_view name) const;
    const Json& operator[](size_t index) const;
    float as_float(float otherwise) const { return kind == Kind::kNumber ? float(number) : otherwise; }
    // For counts and positions in lists. Anything that is not a whole number from 0 up gives `otherwise`.
    int64_t as_index(int64_t otherwise = -1) const;
    bool as_bool(bool otherwise) const { return kind == Kind::kBool ? number != 0 : otherwise; }
};

}  // namespace ph
