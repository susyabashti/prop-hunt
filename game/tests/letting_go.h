// Reload clips that say when nothing holds the old magazine any more. Until a file says it itself, this does it for the tests.
#pragma once
#include <algorithm>

#include "assets/model.h"

namespace ph {

inline Model letting_go(Model model) {
    for (auto& clip : model.clips) {
        const auto find = [&](const char* name) { return std::find_if(clip.events.begin(), clip.events.end(), [&](const ClipEvent& e) { return e.name == name; }); };
        const auto off = find("magazine-out"), hook = find("magazine-hook");
        if (off == clip.events.end() || hook == clip.events.end() || find("magazine-drop") != clip.events.end()) continue;
        const ClipEvent drop{off->time + 0.1f, "magazine-drop"}, pouch{hook->time - 0.2f, "pouch"};
        const bool fetched = find("pouch") != clip.events.end();
        clip.events.push_back(drop);
        if (!fetched) clip.events.push_back(pouch);
        std::stable_sort(clip.events.begin(), clip.events.end(), [](const ClipEvent& a, const ClipEvent& b) { return a.time < b.time; });
    }
    return model;
}

}  // namespace ph
