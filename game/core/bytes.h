// The contents of a file that many share. A copy costs nothing, because the bytes never change.
#pragma once
#include <algorithm>
#include <cstdint>
#include <initializer_list>
#include <memory>
#include <vector>

namespace ph {

class SharedBytes {
public:
    SharedBytes() = default;
    SharedBytes(std::vector<uint8_t> bytes) : bytes_(std::make_shared<const std::vector<uint8_t>>(std::move(bytes))) {}
    SharedBytes(std::initializer_list<uint8_t> bytes) : SharedBytes(std::vector<uint8_t>(bytes)) {}
    SharedBytes(const uint8_t* first, const uint8_t* last) : SharedBytes(std::vector<uint8_t>(first, last)) {}

    const uint8_t* data() const { return bytes_ ? bytes_->data() : nullptr; }
    size_t size() const { return bytes_ ? bytes_->size() : 0; }
    bool empty() const { return size() == 0; }
    const uint8_t* begin() const { return data(); }
    const uint8_t* end() const { return data() + size(); }
    bool operator==(const SharedBytes& o) const { return bytes_ == o.bytes_ || std::equal(begin(), end(), o.begin(), o.end()); }

private:
    std::shared_ptr<const std::vector<uint8_t>> bytes_;
};

}  // namespace ph
