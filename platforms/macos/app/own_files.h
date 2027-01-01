// Whether this copy of the game is as we made it. macOS looks at a signature only the first time that an app is opened, so
// the game looks at its own each time. See docs/architecture/accounts.md.
#pragma once
#include <string>

namespace ph {

// A copy that tools/players_copy.py made. In one from a build the files are links to the repo, and change all the time.
bool is_players_copy();

// Comes from every file in this copy, so a copy that was changed and signed again has another one. Quick, because it reads
// only the signature. Our servers know the ids of the copies that we gave out.
std::string copy_id();

// Reads every file in this copy, which takes a second or more. False if one was changed, added or taken away.
bool own_files_are_whole(std::string& what);

// For --check-files: says both, and gives the exit code.
int check_own_files();

}  // namespace ph
