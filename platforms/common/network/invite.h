// The code a host gives to friends. It holds the host's address and a secret, so whoever has the code
// can join, and nobody else can join or listen in. Looks like K7QF-2MXA-9PTD-4WHB-8JRC-5NVE.
#pragma once
#include <array>
#include <cstdint>
#include <optional>
#include <string>

namespace ph {

struct Invite {
    std::array<uint8_t, 4> address = {127, 0, 0, 1};  // IPv4.
    uint16_t port = 0;
    uint64_t secret = 0;

    std::string code() const;
    std::string address_text() const;                 // 192.168.1.20:40100
    std::array<uint8_t, 32> key() const;              // Encrypts the connection.
    bool operator==(const Invite&) const = default;
};

// Forgives lower case, spaces, missing dashes, and O for 0 or I and L for 1. Empty if it is not a code.
std::optional<Invite> read_invite(const std::string& code);

uint64_t new_secret();
// This machine's address on its own network, or nothing without one.
std::optional<std::array<uint8_t, 4>> own_address();
// Where this machine finds the host in an address such as https://play.example.com/. It may have to ask the network.
std::optional<std::array<uint8_t, 4>> address_of(const std::string& url);

}  // namespace ph
