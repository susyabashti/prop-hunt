#include "ui/match_flow.h"

#include <algorithm>

#include "ui/catalogue.h"

namespace ph {
namespace {

std::vector<MapId> wanted_maps(const Profile& profile) {
    std::vector<MapId> maps;
    for (int m = 0; m < kMapCount; ++m)
        if (profile.maps >> m & 1) maps.push_back(MapId(m));
    if (maps.empty()) maps.push_back(MapId::kVillage);
    return maps;
}

}  // namespace

FrameInput frame_input(const ControlState& c, bool as_prop) {
    static constexpr std::pair<Action, Button> buttons[] = {
        {Action::kJump, kJump}, {Action::kSprint, kSprint}, {Action::kSlide, kSlide}, {Action::kFire, kFire}, {Action::kAim, kAim}, {Action::kReload, kReload}, {Action::kInspect, kInspect}, {Action::kFireMode, kFireMode},
        {Action::kLock, kLock}, {Action::kCopy, kCopy}, {Action::kChangeForm, kChange}, {Action::kDecoy, kDecoy}, {Action::kFlash, kFlash}, {Action::kTurnLeft, kTurnLeft}, {Action::kTurnRight, kTurnRight}};
    FrameInput in;
    in.move = c.move;
    in.turn = c.turn;
    for (auto [action, button] : buttons) {
        if (c.is_held(action)) in.held |= button;
        if (c.is_pressed(action)) in.pressed |= button;
    }
    const Action first = as_prop ? Action::kChoose1 : Action::kPrimary;
    for (int i = 0; i < (as_prop ? 4 : kWeaponSlots); ++i)
        if (c.is_pressed(Action(int(first) + i))) in.choose = i + 1;
    in.next_weapon = int(c.is_pressed(Action::kNextWeapon)) - int(c.is_pressed(Action::kPreviousWeapon));
    return in;
}

PlayerCard card_of(const Profile& profile, const std::string& name, const Honours& honours) {
    PlayerCard card;
    card.honours = honours;
    card.name = name;
    card.loadout = profile.loadout;
    for (int s = 0; s < kWeaponSlots; ++s) {
        const int weapon = profile.loadout.weapon[s], finish = profile.finish[weapon];
        HudWeapon& skin = card.skins[size_t(s)];
        skin.weapon = weapon;
        skin.finish = finish >= 0 ? finish_table()[size_t(finish)].id : "";
        skin.wear = profile.wear[weapon];
    }
    card.outfit.hunter = profile.hunter;
    card.outfit.prop = profile.prop;
    card.outfit.gloves = glove_choice(profile.gloves, profile.glove_wear);
    for (size_t w = 0; w < card.outfit.weapons.size(); ++w)
        if (profile.finish[w] >= 0) card.outfit.weapons[w] = {.id = finish_table()[size_t(profile.finish[w])].id, .wear = profile.wear[w]};
    return card;
}

MatchFlow::MatchFlow(MatchServices services) : services_(std::move(services)) {
    menu_.party = {{.name = services_.player_name, .you = true}};
    menu_.online = bool(services_.open_online);
}

bool MatchFlow::playing() const { return session_ && session_->has_picture() && session_->hud().in_match && on_show_ == session_->map().id; }

MapId MatchFlow::wanted_map(const Profile& profile) const {
    if (session_ && session_->has_picture()) return session_->map().id;
    const std::vector<MapId> maps = wanted_maps(profile);
    // Any of them will do, so rather the one that is there already.
    return on_show_ && std::find(maps.begin(), maps.end(), *on_show_) != maps.end() ? *on_show_ : maps[0];
}

std::string MatchFlow::take_note() {
    std::string note;
    note.swap(note_);
    return note;
}

void MatchFlow::call_player(const std::string& name) {
    if (name.empty() || name == services_.player_name) return;
    services_.player_name = menu_.party[0].name = name;
}

void MatchFlow::leave() {
    session_.reset();
    online_.reset();
    opening_.reset();
    ready_ = again_ = quick_ = menu_.official = false;
    menu_.in_lobby = menu_.finding = menu_.opening = menu_.everyone_may_come = menu_.can_let_everyone_in = false;
    menu_.invite_code.clear();
    menu_.invite_link.clear();
}

void MatchFlow::fail(std::string why) {
    leave();
    menu_.problem = std::move(why);
}

void MatchFlow::begin(const Profile& profile, MapId map, For whom) {
    leave();
    menu_.problem.clear();
    menu_.joining = false;
    MatchSetup setup;
    setup.content = services_.content;
    setup.map = map;
    setup.team_size = std::clamp(profile.team_size, 4, 6);
    menu_.finding = true;
    menu_.finding_seconds = 0;
    menu_.opening = whom != For::kPractice && whom != For::kQuick;
    menu_.map = map;
    const bool friends_online = (whom == For::kFriends || whom == For::kFriendsForFun) && services_.open_online, quick = whom == For::kQuick && services_.quick_online;
    if (friends_online || quick) {
        WayOnline way = quick ? services_.quick_online(wanted_maps(profile), setup.team_size) : services_.open_online(map, setup.team_size, whom == For::kFriends);
        quick_ = quick;
        session_ = Session::join(card_of(profile, services_.player_name, shown_ = honours), services_.content, std::move(way.connect));
        online_ = std::move(way.lobby);
        opening_ = map;
        return;
    }
    setup.seed = services_.secret ? services_.secret() : 1;
    std::unique_ptr<ServerLink> friends;
    std::string code;
    if (whom != For::kPractice && whom != For::kQuick) {
        if (services_.open) friends = services_.open(setup.team_size * 2, code);
        if (!friends) return fail("Friends cannot reach this computer. Check that it is on a network.");
    }
    session_ = Session::host(card_of(profile, services_.player_name, shown_ = honours), setup, std::move(friends));
    menu_.invite_code = code;
}

void MatchFlow::join(const Profile& profile, const std::string& code) {
    leave();
    menu_.problem.clear();
    menu_.joining = true;  // Stays when it fails, so that the menus can say what failed.
    WayOnline way = services_.reach_online ? services_.reach_online(code) : WayOnline{};
    const Session::Connect connect = way.connect ? way.connect : services_.reach ? services_.reach(code) : nullptr;
    if (!connect) return fail("That is not an invite code. Check it with your friend.");
    session_ = Session::join(card_of(profile, services_.player_name, shown_ = honours), services_.content, connect);
    online_ = std::move(way.lobby);
    menu_.finding = true;
    menu_.finding_seconds = 0;
}

void MatchFlow::update(float seconds, const ControlState& controls, const Profile& profile) {
    if (!session_) return;
    if (honours != shown_) session_->set_card(card_of(profile, services_.player_name, shown_ = honours));
    const bool in_match = playing();
    session_->advance(seconds, in_match ? frame_input(controls, controls_a_prop()) : FrameInput{});
    if (session_->state() == Session::State::kOver) {
        if (!opening_ || !online_->unreachable) return fail(session_->problem());
        // Friends at home can still play without the internet.
        const bool alone = quick_;
        begin(profile, *opening_, alone ? For::kPractice : For::kFriendsNearby);
        if (session_) note_ = alone ? "Our servers do not answer. You play with computer players, just for fun." : "Our servers do not answer. This lobby is only for friends on your own network.";
        return;
    }
    if (online_ && !online_->code.empty()) {
        // Everyone in the lobby can invite, because everyone came with the code.
        menu_.invite_code = online_->code;
        menu_.invite_link = online_->link;
        menu_.official = online_->official;
        menu_.can_let_everyone_in = online_->mine && online_->official && menu_.account.strangers && services_.let_everyone_in;
        opening_.reset();
    }

    menu_.finding_seconds += seconds;
    if (!session_->has_picture()) return;
    const HudState& hud = session_->hud();
    if (hud.stage == Stage::kMatchOver) ready_ = again_;  // Whoever wants to play again is ready for it.
    else again_ = false;
    session_->ask_for_rematch(again_);
    session_->set_ready(ready_ && on_show_ == session_->map().id);
    menu_.finding = menu_.opening = false;
    menu_.in_lobby = !playing();
    if (menu_.in_lobby) fill_lobby(profile);
}

void MatchFlow::fill_lobby(const Profile& profile) {
    const HudState& hud = session_->hud();
    const Rules& rules = session_->rules();
    menu_.map = session_->map().id;
    menu_.team_size = rules.team_size;
    menu_.rounds_to_win = rules.wins_needed;
    menu_.starts_from = rules.waiting_seconds;
    // A match that is already going, but whose map is not on show yet, is about to begin for this player.
    menu_.starts_in = hud.stage == Stage::kWaiting ? hud.seconds_left : 0;
    menu_.your_team = hud.team;
    menu_.hunters.clear(), menu_.props.clear();
    for (const HudPlayer& p : hud.players) {
        MenuPlayer row{.name = p.name, .note = p.bot ? "Computer player" : "", .colour = p.colour, .you = p.you, .ready = p.ready, .talking = p.talking, .bot = p.bot, .number = p.number, .can_mute = p.can_mute, .muted = p.muted, .can_report = p.can_report, .level = p.bot ? 0 : p.honours.level};
        if (!p.bot && !p.you && row.level > 0) row.note = "Level " + std::to_string(row.level);
        if (p.you) {
            const auto weapons = weapon_table();
            row.note = std::string(weapons[profile.loadout.weapon[0]].name) + ", " + weapons[profile.loadout.weapon[1]].name;
            row.ready = ready_;
            menu_.party[0].colour = p.colour;
        }
        (p.team == Team::kProps ? menu_.props : menu_.hunters).push_back(std::move(row));
    }
}

void MatchFlow::answer(const Request& r, const Profile& profile) {
    using W = Request::What;
    switch (r.what) {
        case W::kFindMatch: {
            // Without servers of ours nobody brings strangers together, so a quick match is with computer players.
            const std::vector<MapId> maps = wanted_maps(profile);
            begin(profile, maps[(services_.secret ? services_.secret() : 0) % maps.size()], services_.quick_online && !r.value ? For::kQuick : For::kPractice);
            if (session_ && !services_.quick_online) note_ = "You play with computer players for now. Invite friends for a match with people.";
            break;
        }
        case W::kHostMatch: begin(profile, MapId(profile.friends_map), r.value == 2 ? For::kFriendsNearby : r.value ? For::kFriendsForFun : For::kFriends); break;
        case W::kJoinMatch: join(profile, r.text); break;
        case W::kStopFinding:
        case W::kLeaveMatch: leave(); break;
        case W::kReady: ready_ = r.value != 0; break;
        case W::kSwapTeam:
            if (session_) session_->change_side();
            break;
        case W::kLetEveryoneIn:
            if (menu_.can_let_everyone_in) services_.let_everyone_in(online_->code, menu_.everyone_may_come = r.value != 0);
            break;
        case W::kMute:
            if (session_ && session_->has_picture())
                for (const HudPlayer& p : session_->hud().players)
                    if (p.number == r.value && (p.can_mute || p.muted)) session_->mute(p.number, !p.muted);
            break;
        case W::kReport:
            if (session_ && session_->has_picture() && r.value >= 0 && r.value % 16 < int(Remark::kCount)) session_->say(r.value / 16, Remark(r.value % 16));
            break;
        case W::kPlayAgain: again_ = r.value != 0; break;
        case W::kLoadoutChanged:
            if (session_) session_->set_card(card_of(profile, services_.player_name, shown_ = honours));
            break;
        case W::kInvite:
            // A lobby with only computer players in it can become one for friends. Nobody else has to move.
            if (menu_.invite_code.empty() && !opening_) {
                if (session_ && !session_->hosted()) note_ = "Ask the host for the invite code";
                else if (session_ && session_->has_picture()) begin(profile, session_->map().id, For::kFriends);
                else begin(profile, MapId(profile.friends_map), For::kFriends);
            }
            break;
        default: break;
    }
}

}  // namespace ph
