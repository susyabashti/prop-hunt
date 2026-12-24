// Packs values into as few bits as they need. Reading never runs past the end: once anything is
// missing, `ok()` turns false and every further read gives 0. Packets come from strangers.
#pragma once
#include <bit>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace ph {

using Bytes = std::vector<uint8_t>;

class BitWriter {
public:
    void bits(uint32_t value, int count) {
        for (int i = 0; i < count; ++i) {
            if (used_ % 8 == 0) out_.push_back(0);
            if (value >> i & 1) out_.back() = uint8_t(out_.back() | 1u << (used_ % 8));
            ++used_;
        }
    }
    void flag(bool v) { bits(v, 1); }
    void u32(uint32_t v) { bits(v, 32); }
    void f32(float v) { u32(std::bit_cast<uint32_t>(v)); }
    // Small numbers take few bits.
    void number(uint32_t v) {
        while (v >= 16) {
            bits(v & 15, 4);
            flag(true);
            v >>= 4;
        }
        bits(v, 4);
        flag(false);
    }
    void text(const std::string& s) {
        const size_t n = s.size() < 63 ? s.size() : 63;
        bits(uint32_t(n), 6);
        for (size_t i = 0; i < n; ++i) bits(uint8_t(s[i]), 8);
    }
    const Bytes& bytes() const { return out_; }
    size_t size_bits() const { return used_; }

private:
    Bytes out_;
    size_t used_ = 0;
};

class BitReader {
public:
    explicit BitReader(std::span<const uint8_t> data) : data_(data) {}
    uint32_t bits(int count) {
        if (at_ + size_t(count) > data_.size() * 8) {
            ok_ = false;
            at_ = data_.size() * 8;
            return 0;
        }
        uint32_t v = 0;
        for (int i = 0; i < count; ++i, ++at_) v |= uint32_t(data_[at_ / 8] >> (at_ % 8) & 1) << i;
        return v;
    }
    bool flag() { return bits(1) != 0; }
    uint32_t u32() { return bits(32); }
    float f32() { return std::bit_cast<float>(u32()); }
    uint32_t number() {
        uint32_t v = 0;
        for (int shift = 0; shift < 32; shift += 4) {
            v |= bits(4) << shift;
            if (!flag()) return v;
        }
        ok_ = false;
        return 0;
    }
    std::string text() {
        std::string s(bits(6), ' ');
        for (char& c : s) c = char(bits(8));
        return ok_ ? s : std::string();
    }
    bool ok() const { return ok_; }

private:
    std::span<const uint8_t> data_;
    size_t at_ = 0;
    bool ok_ = true;
};

}  // namespace ph
