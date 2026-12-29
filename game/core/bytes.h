// The contents of a file that many share. A copy costs nothing, because the bytes never change.
#pragma once
#include <algorithm>
#include <cstdint>
#include <initializer_list>
#include <memory>
#include <span>
#include <string>
#include <vector>

namespace ph {

class SharedBytes {
public:
    SharedBytes() = default;
    SharedBytes(std::vector<uint8_t> bytes) {
        const auto all = std::make_shared<const std::vector<uint8_t>>(std::move(bytes));
        *this = {all, {all->data(), all->size()}};
    }
    SharedBytes(std::initializer_list<uint8_t> bytes) : SharedBytes(std::vector<uint8_t>(bytes)) {}
    // `owner` keeps the bytes where they are for as long as anyone needs them.
    SharedBytes(std::shared_ptr<const void> owner, std::span<const uint8_t> bytes) : owner_(std::move(owner)), bytes_(bytes) {}

    const uint8_t* data() const { return bytes_.data(); }
    size_t size() const { return bytes_.size(); }
    bool empty() const { return bytes_.empty(); }
    const uint8_t* begin() const { return data(); }
    const uint8_t* end() const { return data() + size(); }
    operator std::span<const uint8_t>() const { return bytes_; }
    // Some of them, which have to be inside. Nothing is copied, and the rest stays too.
    SharedBytes part(std::span<const uint8_t> of) const { return {owner_, of}; }
    bool operator==(const SharedBytes& o) const { return (data() == o.data() && size() == o.size()) || std::equal(begin(), end(), o.begin(), o.end()); }

private:
    std::shared_ptr<const void> owner_;
    std::span<const uint8_t> bytes_;
};

// A whole file, or nothing if it cannot be read or is empty. It is looked at in place where the system can do that: only
// what somebody reads takes memory, and the system can have it back at any time. So a file may be replaced by another
// while it is in use, but not be written over.
SharedBytes open_file(const std::string& path);

}  // namespace ph
