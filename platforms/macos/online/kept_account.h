// What this Mac keeps of the player's account on our servers: the key to it, and what they owned the last time. One file for
// each service, which no other user of the Mac can read.
#pragma once
#include <string>

namespace ph {

std::string read_account(const std::string& service);  // Empty for somebody new.
void keep_account(const std::string& service, const std::string& kept);  // An empty one takes the file away.

}  // namespace ph
