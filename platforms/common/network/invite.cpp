#include "network/invite.h"

#include <arpa/inet.h>
#include <netdb.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstring>

#include <netcode.h>
#include <sodium.h>

namespace ph {
namespace {

// No I, L, O or U, which are easily mistaken for something else.
constexpr char kLetters[] = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
constexpr int kBytes = 15;

uint8_t check(const uint8_t* bytes) {
    uint8_t sum = 0x5A;
    for (int i = 0; i < kBytes - 1; ++i) {
        sum ^= bytes[i];
        for (int b = 0; b < 8; ++b) sum = uint8_t(sum & 0x80 ? sum << 1 ^ 0x07 : sum << 1);
    }
    return sum;
}

}  // namespace

std::string Invite::code() const {
    uint8_t bytes[kBytes];
    std::memcpy(bytes, address.data(), 4);
    bytes[4] = uint8_t(port >> 8);
    bytes[5] = uint8_t(port);
    for (int i = 0; i < 8; ++i) bytes[6 + i] = uint8_t(secret >> (8 * i));
    // Mixed with the secret, so that the code does not start the same way for everyone at home.
    for (int i = 0; i < 6; ++i) bytes[i] ^= bytes[6 + i];
    bytes[14] = check(bytes);
    std::string out;
    for (int i = 0; i < kBytes * 8; i += 5) {
        if (i && i % 20 == 0) out += '-';
        int v = 0;
        for (int b = 0; b < 5; ++b) v = v << 1 | (bytes[(i + b) / 8] >> (7 - (i + b) % 8) & 1);
        out += kLetters[v];
    }
    return out;
}

std::optional<Invite> read_invite(const std::string& code) {
    uint8_t bytes[kBytes] = {};
    int bit = 0;
    for (char c : code) {
        if (c == ' ' || c == '-' || c == '\n' || c == '\t' || c == '\r') continue;
        if (c >= 'a' && c <= 'z') c = char(c - 'a' + 'A');
        if (c == 'O') c = '0';
        if (c == 'I' || c == 'L') c = '1';
        const char* at = std::strchr(kLetters, c);
        if (!c || !at || bit >= kBytes * 8) return {};
        const int v = int(at - kLetters);
        for (int b = 4; b >= 0; --b, ++bit)
            if (v >> b & 1) bytes[bit / 8] |= uint8_t(1 << (7 - bit % 8));
    }
    if (bit != kBytes * 8 || bytes[14] != check(bytes)) return {};
    for (int i = 0; i < 6; ++i) bytes[i] ^= bytes[6 + i];
    Invite invite;
    std::memcpy(invite.address.data(), bytes, 4);
    invite.port = uint16_t(bytes[4] << 8 | bytes[5]);
    for (int i = 0; i < 8; ++i) invite.secret |= uint64_t(bytes[6 + i]) << (8 * i);
    if (!invite.port) return {};
    return invite;
}

std::string Invite::address_text() const {
    std::string out;
    for (int i = 0; i < 4; ++i) out += (i ? "." : "") + std::to_string(address[size_t(i)]);
    return out + ":" + std::to_string(port);
}

std::array<uint8_t, 32> Invite::key() const {
    // Many rounds, so that guessing secrets against a recorded connection takes far too long.
    std::array<uint8_t, 32> key = {'A', ' ', 'F', 'i', 's', 't', 'f', 'u', 'l', ' ', 'o', 'f', ' ', 'P', 'r', 'o', 'p', 's'};
    for (int i = 0; i < 8; ++i) key[size_t(24 + i)] = uint8_t(secret >> (8 * i));
    for (uint32_t round = 0; round < 1u << 16; ++round) {
        uint8_t in[16] = {};
        std::memcpy(in, &round, 4);
        std::array<uint8_t, 32> next;
        crypto_core_hchacha20(next.data(), in, key.data(), nullptr);
        key = next;
    }
    return key;
}

uint64_t new_secret() {
    uint64_t v = 0;
    netcode_random_bytes(reinterpret_cast<uint8_t*>(&v), sizeof v);
    return v;
}

std::optional<std::array<uint8_t, 4>> own_address() {
    // Asks which address would be used to reach the internet. Nothing is sent.
    const int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) return {};
    sockaddr_in to = {};
    to.sin_family = AF_INET;
    to.sin_port = htons(53);
    inet_pton(AF_INET, "192.0.2.1", &to.sin_addr);
    sockaddr_in own = {};
    socklen_t size = sizeof own;
    const bool ok = connect(s, reinterpret_cast<sockaddr*>(&to), sizeof to) == 0 && getsockname(s, reinterpret_cast<sockaddr*>(&own), &size) == 0;
    close(s);
    if (!ok) return {};
    std::array<uint8_t, 4> out;
    std::memcpy(out.data(), &own.sin_addr, 4);
    return out;
}

std::optional<std::array<uint8_t, 4>> address_of(const std::string& url) {
    const size_t slashes = url.find("//"), from = slashes == std::string::npos ? 0 : slashes + 2;
    const std::string host = url.substr(from, url.find_first_of(":/?", from) - from);
    addrinfo want = {}, *found = nullptr;
    want.ai_family = AF_INET;
    want.ai_socktype = SOCK_DGRAM;
    if (host.empty() || getaddrinfo(host.c_str(), nullptr, &want, &found) || !found) return {};
    std::array<uint8_t, 4> out;
    std::memcpy(out.data(), &reinterpret_cast<const sockaddr_in*>(found->ai_addr)->sin_addr, 4);
    freeaddrinfo(found);
    return out;
}

}  // namespace ph
