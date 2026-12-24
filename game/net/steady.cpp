#include "net/steady.h"

#include <algorithm>

namespace ph {
namespace {

constexpr size_t kHead = 12;
constexpr uint16_t kWindow = 400;

void put16(Bytes& out, uint32_t v) {
    out.push_back(uint8_t(v));
    out.push_back(uint8_t(v >> 8));
}
uint16_t get16(std::span<const uint8_t> in, size_t at) { return uint16_t(in[at] | in[at + 1] << 8); }
uint16_t milliseconds(double now) { return uint16_t(uint64_t(now * 1000)); }

}  // namespace

void Steady::send(const Bytes& message, Delivery delivery) {
    if (message.size() > kLargestMessage) return;
    if (delivery == Delivery::kNewest) quick_.push_back(message);
    else waiting_.push_back({next_id_++, message});
}

void Steady::flush(double now, const std::function<void(const Bytes&)>& put) {
    // What we have: everything before `expected_`, and these after it.
    uint32_t have = 0;
    for (const auto& [id, bytes] : early_) {
        const uint16_t ahead = uint16_t(id - expected_);
        if (ahead >= 1 && ahead <= 32) have |= 1u << (ahead - 1);
    }
    const double held = their_time_at_ < 0 ? 0 : (now - their_time_at_) * 1000;
    Bytes out;
    const auto begin = [&] {
        out.clear();
        put16(out, milliseconds(now));
        put16(out, their_time_);
        put16(out, their_time_at_ < 0 || held > 60000 ? 0xFFFF : uint32_t(held));
        put16(out, expected_);
        put16(out, have);
        put16(out, have >> 16);
    };
    const auto finish = [&] {
        put(out);
        last_sent_ = now;
        owes_reply_ = false;
        begin();
    };
    const auto room_for = [&](size_t size) {
        if (out.size() + size > kLargestDatagram) finish();
    };
    begin();
    for (const Bytes& b : quick_) {
        room_for(b.size() + 2);
        put16(out, uint32_t(b.size()));
        out.insert(out.end(), b.begin(), b.end());
    }
    quick_.clear();
    const double patience = round_trip_ + 4 * wobble_ + 0.012;
    size_t in_flight = 0;
    for (Waiting& w : waiting_) {
        if (++in_flight > kWindow) break;
        if (w.sent >= 0 && now - w.sent < patience) continue;
        room_for(w.bytes.size() + 4);
        put16(out, uint32_t(w.bytes.size()) | 0x8000u);
        put16(out, w.id);
        out.insert(out.end(), w.bytes.begin(), w.bytes.end());
        w.sent = now;
    }
    if (out.size() > kHead || owes_reply_ || now - last_sent_ > 0.1) finish();
}

void Steady::receive(std::span<const uint8_t> in, double now, std::vector<Bytes>& out) {
    if (in.size() < kHead) return;
    their_time_ = get16(in, 0);
    their_time_at_ = now;
    const uint16_t held = get16(in, 4), confirmed = get16(in, 6);
    if (held != 0xFFFF) {
        const double trip = double(uint16_t(milliseconds(now) - get16(in, 2) - held)) / 1000;
        if (trip < 5) {
            if (!measured_) round_trip_ = trip, wobble_ = trip / 4;
            measured_ = true;
            wobble_ += (std::abs(trip - round_trip_) - wobble_) * 0.05;
            round_trip_ += (trip - round_trip_) * 0.05;
        }
    }
    const uint32_t have = get16(in, 8) | uint32_t(get16(in, 10)) << 16;
    std::erase_if(waiting_, [&](const Waiting& w) {
        if (w.sent < 0) return false;
        const uint16_t ahead = uint16_t(w.id - confirmed);
        return ahead >= 0x8000 || (ahead >= 1 && ahead <= 32 && (have >> (ahead - 1) & 1));
    });

    size_t at = kHead;
    while (at + 2 <= in.size()) {
        const uint16_t head = get16(in, at);
        const size_t size = head & 0x7FFF;
        at += 2;
        const bool ordered = head & 0x8000;
        uint16_t id = 0;
        if (ordered) {
            if (at + 2 > in.size()) return;
            id = get16(in, at);
            at += 2;
        }
        if (at + size > in.size()) return;
        Bytes bytes(in.begin() + long(at), in.begin() + long(at + size));
        at += size;
        if (!ordered) {
            out.push_back(std::move(bytes));
            continue;
        }
        owes_reply_ = true;
        if (uint16_t(id - expected_) < kWindow) early_.emplace(id, std::move(bytes));
        for (auto it = early_.find(expected_); it != early_.end(); it = early_.find(expected_)) {
            out.push_back(std::move(it->second));
            early_.erase(it);
            ++expected_;
        }
    }
}

}  // namespace ph
