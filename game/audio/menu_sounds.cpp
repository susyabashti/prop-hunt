#include "audio/menu_sounds.h"

namespace ph {
namespace {

constexpr float kTicksApart = 0.045f;          // A slider pulled quickly purrs instead of buzzing.

std::string_view name_of(Cue cue) {
    switch (cue) {
        case Cue::kNone: break;
        case Cue::kHover: return "hover";
        case Cue::kMessage: return "message";
        case Cue::kSlide: return "slide";
        case Cue::kPress: return "press";
        case Cue::kTab: return "tab";
        case Cue::kOff: return "off";
        case Cue::kOn: return "on";
        case Cue::kOpen: return "open";
        case Cue::kClose: return "close";
        case Cue::kBack: return "back";
        case Cue::kLevel: return "match-found";
        case Cue::kLevelUp: return "level-up";
        case Cue::kWeaponLevel: return "weapon-level";
        case Cue::kPop: return "moments/prop-popped";
        case Cue::kJump:
        case Cue::kDisguise: return "moments/change";
        case Cue::kPeek: return "whistles/fweeoo-whit";
        case Cue::kDecoy: return "moments/decoy-popped";
        default: break;
    }
    if (cue >= Cue::kXp && cue <= Cue::kLastXp) return "xp";
    static constexpr std::string_view whistles[] = {"whistles/fweet-fweet", "whistles/yoo-hoo", "whistles/over-here", "whistles/our-tune", "whistles/fweeoo-whit", "whistles/fwip-hoo-fweeoo"};
    if (cue >= Cue::kWhistle && cue <= Cue::kLastWhistle) return whistles[size_t(cue) - size_t(Cue::kWhistle)];
    return {};
}

int people_in(const MenuState& menu) {
    int people = 0;
    for (const auto* team : {&menu.hunters, &menu.props})
        for (const MenuPlayer& p : *team) people += !p.bot;
    return people;
}

}  // namespace

std::string MenuSounds::id_of(std::string_view name) { return (name.find('/') == name.npos ? "interface/" : "") + std::string(name); }

std::vector<MenuSounds::Sound> MenuSounds::update(const Frame& frame, float seconds) {
    const MenuState& menu = frame.menu;
    std::string_view did = name_of(frame.cue);
    quiet_ = std::max(quiet_ - seconds, 0.f);
    if (frame.cue == Cue::kHover || frame.cue == Cue::kSlide) {
        if (quiet_ > 0) did = {};
        else quiet_ = kTicksApart;
    }
    // Some buttons do something that has a sound of its own.
    for (const Request& r : frame.asked) {
        if (r.what == Request::What::kReady) did = r.value ? "ready" : "not-ready";
        if (r.what == Request::What::kLoadoutChanged && r.value) did = r.value == 3 ? "equip-gloves" : r.value == 2 ? "equip-finish" : "equip-weapon";
    }

    std::vector<Sound> sounds;
    const bool problem = !menu.problem.empty();
    if (problem && !problem_) did = "wrong";   // Instead of the panel that opens to say so.
    if (did == "xp") sounds.push_back({did, int(frame.cue) - int(Cue::kXp)});
    else if (!did.empty()) sounds.push_back({did, frame.cue == Cue::kJump ? 0 : -1, frame.cue == Cue::kPeek ? -5.f : 0});
    if (finding_ && !menu.finding && (menu.in_lobby || frame.in_match)) sounds.push_back({"match-found"});

    const int people = menu.in_lobby ? people_in(menu) : 0;
    if (menu.in_lobby && in_lobby_) {
        if (people != people_) sounds.push_back({people > people_ ? "joined" : "left"});
        for (int s = 1; s <= 3; ++s)
            if (starts_in_ > float(s) && menu.starts_in <= float(s) && menu.starts_in >= 0) sounds.push_back({"countdown", 3 - s});
    }
    finding_ = menu.finding, in_lobby_ = menu.in_lobby, problem_ = problem;
    people_ = people;
    starts_in_ = menu.in_lobby ? menu.starts_in : -1;
    return sounds;
}

}  // namespace ph
