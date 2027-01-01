#include "ui/sample_match.h"

#include <algorithm>

#include "progress/barrels.h"
#include "sim/actor.h"

namespace ph {
namespace {

// Shorter than the real thing, so a whole round can be seen in a minute or two.
constexpr float kFinding = 5, kLobby = 12, kHiding = 15, kHunt = 70, kFrenzy = 20, kRoundOver = 8;

const char* const kNames[12] = {"You", "Maya", "Otto", "June", "Pip", "Nils", "Tess", "Bo", "Ines", "Kit", "Lou", "Zeke"};
const char* const kCarried[12] = {"", "MP5, karambit", "Remington 870", "M4A1-S", "MP5, mallet", "MP5", "Party of 2", "Party of 2", "", "", "", ""};
const int kPings[12] = {18, 24, 31, 22, 46, 28, 20, 33, 27, 19, 25, 36};
constexpr Badge kNoBadge = Badge::kCount;
const Honours kHonours[12] = {
    {17, 0, 0, {Badge::kLastStanding, Badge::kCloseCall, kNoBadge}}, {31, 0, 0, {Badge::kLastSecond, Badge::kPosse, kNoBadge}}, {39, 27, 1, {Badge::kBounty, Badge::kFox, Badge::kPosse}},
    {12, 0, 0, {Badge::kBullseye, kNoBadge, kNoBadge}}, {5, 0, 0, {kNoBadge, kNoBadge, kNoBadge}}, {22, 27, 3, {Badge::kGhost, Badge::kNerves, Badge::kOldSchool}},
    {8, 0, 0, {Badge::kCloseShave, kNoBadge, kNoBadge}}, {16, 0, 0, {Badge::kQuickDraw, Badge::kLastStanding, kNoBadge}}, {26, 0, 0, {Badge::kGhost, Badge::kFox, kNoBadge}},
    {38, 27, 2, {Badge::kBullseye, kNoBadge, kNoBadge}}, {1, 0, 0, {kNoBadge, kNoBadge, kNoBadge}}, {40, 27, 5, {Badge::kBounty, Badge::kQuickDraw, Badge::kNerves}}};
constexpr int kToday = 20817;                    // A Wednesday, 30 December 2026.

// Somebody who has played for a month.
// Ada plays on our servers, in the scenes that are about that.
AccountState sample_account(std::string_view scene) {
    using L = AccountState::Link;
    const auto is = [&](std::string_view s) { return scene == s; };
    AccountState a;
    if (scene.starts_with("hello")) return a.link = L::kNew, a;
    if (!scene.empty() && !is("main-account") && !scene.starts_with("account") && !scene.starts_with("play-official") && !is("play-fun") && !scene.starts_with("lobby-") && !scene.starts_with("player") && !scene.starts_with("match-over-") && !scene.starts_with("scoreboard-") && !is("match-counting")) return a;
    constexpr long long kDay = 86400, kNow = kDay * kToday + 50000;
    a.link = L::kHere, a.name = "Ada", a.number = 4821, a.made = kDay * (kToday - 9), a.macs = 2, a.has_rescue = true;
    a.avoided = {"Otto #5512", "Zeke #0071"};
    a.online = 23, a.playing = 9, a.strangers = true;
    if (is("account-away")) a.link = L::kAway, a.unanswered = true;
    if (is("account-copy")) a.unknown_copy = true;
    if (is("account-banned")) a.banned_until = kNow + 7 * kDay, a.ban_reason = "Insults";
    if (is("account-mac")) a.mac_code = "7QF2MK3XBD", a.mac_code_seconds = 571;
    if (is("account-rescue")) a.rescue_code = "H4TKB9QX2MWD7NRC5JVE";
    a.paying = is("match-counting");
    a.has_history = true;
    a.numbers = {56, 34, 312, 168, 71, 214, 22320, 178, map_folder(MapId::kVillage), "wine-barrel"};
    const auto played = [&](MapId map, int days, int minutes, bool over, int ours, int theirs, int catches, int hidden, int xp, std::vector<std::string> with) { a.matches.push_back({map_folder(map), kNow - days * kDay, minutes * 60, over, ours > theirs, ours, theirs, catches, hidden, xp, std::move(with)}); };
    played(MapId::kVillage, 0, 18, true, 4, 2, 5, 360, 2475, {"Grace #0934", "Kit #7710"});
    played(MapId(1), 0, 21, true, 3, 4, 2, 490, 980, {"Grace #0934"});
    played(MapId(2), 1, 9, false, 1, 1, 1, 130, 310, {});
    played(MapId(3), 1, 16, true, 4, 1, 7, 214, 2810, {"Grace #0934", "Kit #7710", "Otto #5512", "June #1402", "Maya #0007", "Lou #6120"});
    for (int i = 0; i < 9; ++i) played(MapId(i % kMapCount), 2 + i, 15 + i, true, i % 3 ? 4 : 2, i % 3 ? i % 4 : 4, i, 60 * i + 47, 700 + 133 * i, i % 2 ? std::vector<std::string>{"Kit #7710"} : std::vector<std::string>{});
    return a;
}

Progress sample_progress(std::string_view scene) {
    Progress p;
    p.week = (kToday + 3) / 7;
    p.matches = 52;
    p.items = {{"ak-47", "emerald", 0.2131f}, {"ak-47", "krakens-toll", 0.5124f}, {"ak-47", "scarab", 0.0312f}, {"mp5", "ruby", 0.0942f}, {"mp5", "nautilus", 0.2874f}, {"mp5", "halftone-dusk", 0.1803f},
               {"mp5", "ruby", 0.4418f}, {"m4a1-s", "shard", 0.1312f}, {"glock-18", "gelato", 0.2904f}, {"karambit", "forge-glow", 0.5126f}, {"", "scarab-gloves", 0.0781f}};
    const auto skill = [&](const char* id, int level, float part) {
        Progress::Mastery& m = p.mastery[id];
        for (int l = 1; l < level; ++l) m.xp += mastery_to_next(l);
        m.xp += int(part * float(mastery_to_next(level))), m.paid = level;
    };
    skill("mp5", 6, 0.03f), skill("ak-47", 9, 0.76f), skill("m4a1-s", 3, 0.05f), skill("glock-18", 8, 0.4f), skill("karambit", 3, 0.46f), skill(std::string(kHidingSkill).c_str(), 9, 0.55f);
    p.mastery["ak-47"].catches = 96;
    p.badge_days[size_t(Badge::kGhost)] = p.badge_days[size_t(Badge::kCloseCall)] = kToday - 9;
    p.worn = {Badge::kGhost, Badge::kCloseCall, kNoBadge};
    p.catches = 94, p.decoys = 27;
    Posters& wanted = p.posters;
    wanted.day = kToday, wanted.week = week_of(kToday), wanted.big_done = 2;
    wanted.small = {{find_poster("pistol"), 2}, {find_poster("hide"), 140}, {find_poster("escape"), 1}}, wanted.big = {find_poster("big-rounds"), 9};
    if (scene == "rewards-wanted-done") wanted.small = {{find_poster("pistol"), 3}, {find_poster("tiny"), 0}, {find_poster("help"), 1}}, wanted.big.at = 12, wanted.big_done = 3;
    if (scene == "hunter-weapon-level" || scene == "hunter-catch") {
        int all = 0;
        for (int l = 1; l < 10; ++l) all += mastery_to_next(l);
        p.mastery["ak-47"].xp = all - 40;         // One more catch.
    }
    if (scene.starts_with("match-xp") || scene.starts_with("match-level")) {                    // A good match, which brings a level, a barrel and a Hunter.
        p.hunters = {"strongman"};
        p.level = 14, p.xp = xp_to_next(14) - 1300, p.week_xp = 4180;
        p.begin_match();
        for (int round = 1; round <= 7; ++round) {
            RoundDeeds d;
            d.round = uint8_t(round), d.people = 8, d.took_part = true, d.won = round % 2 == 1, d.match_over = round == 7, d.match_won = true;
            if (round % 2) d.weapons = {{uint8_t(find_weapon("ak-47")), uint8_t(1 + round / 4), uint8_t(round / 3), uint8_t(round / 5)}};
            else d.seconds_hidden = uint16_t(60 + 15 * round), d.survived = round == 4, d.escapes = round == 6, d.decoys_shot = uint8_t(round / 3);
            if (round == 5) d.feats = uint16_t(1 << int(Badge::kLastSecond));
            p.add(d, kToday);
        }
        return p;
    }
    p.level = 17, p.xp = xp_to_next(17) - 9470, p.week_xp = 4215, p.barrels[std::string(kFromLevel)] = 1;
    p.hunters = {"strongman", "detective"};
    if (scene.starts_with("inventory")) {         // What somebody has after about a year, each on the weapon that it was made for.
        p.items.clear();
        constexpr int kSkins = 31;
        for (int i = 0; i < kSkins; ++i) {
            const Finish& f = finish_table()[size_t(i * 8 % int(finish_table().size()))];
            p.items.push_back({f.weapon, f.id, 0.0345f + 0.0437f * float(i * 7 % 17), 0, kToday - 6 * (kSkins - i)});
        }
        p.items.push_back({"", "scarab-gloves", 0.0781f, 0, kToday - 20}), p.items.push_back({"ak-47", "krakens-toll", 0.0312f, 0, kToday - 1});
        p.hunter_days = {{"strongman", kToday - 90}, {"detective", kToday - 12}};
    }
    if (scene == "inventory-hunters") p.hunters = {"strongman", "lookout", "detective", "gatecrasher"};
    if (scene == "inventory-empty") p = {};
    if (scene.starts_with("year")) p.level = kTopLevel, p.xp = 1800, p.years = {{2027, 1}}, p.barrels.clear();
    if (scene.starts_with("barrel")) {
        // Most of two series, and something of the others.
        const auto own = [&](std::string_view barrel, size_t but) {
            const std::vector<Prize> all = skins_in(barrel);
            for (size_t i = 0; i + but < all.size(); ++i)
                if (all[i].weapon != kHunterFound && !p.has(all[i].weapon, all[i].look)) p.items.push_back({std::string(all[i].weapon), std::string(all[i].look), 0.21f, 0, kToday - 40, std::string(barrel)});
        };
        own("gold", 2), own("deep", 6), own("night", 7);
        if (scene == "barrel-pick-poster") p.barrels = {{std::string(kFromPosters), 2}};
        if (scene == "barrel-surprise") p.offer = {{"mp5", "ruby", 0.0512f}}, p.surprises.clear();
        else if (scene == "barrel-hunter") p.offer = {{std::string(kHunterFound), "lookout", 0, 0, 0, "deep"}, {"desert-eagle", "harbor-copper", 0.4612f, 0, 0, "deep"}, {"karambit", "ripple-steel", 0.1187f, 0, 0, "deep"}};
        else if (scene == "barrel-complete") {
            p.hunters.push_back("gatecrasher"), own("gold", 0);
            std::erase_if(p.items, [](const Item& i) { return i.look == "amethyst"; });
            p.offer = {{"m4a1-s", "amethyst", 0.0312f, 0, 0, "gold"}, {"radian-model-1", "high-country", 0.4612f, 0, 0, "gold"}, {"remington-870", "forager", 0.1187f, 0, 0, "gold"}};
        } else if (!scene.starts_with("barrel-pick")) p.offer = {{"ak-47", "scarab", 0.0943f, 0, 0, "gold"}, {std::string(kHunterFound), "gatecrasher", 0, 0, 0, "gold"}, {"radian-model-1", "thunderhead", 0.1187f, 0, 0, "gold"}};
    }
    p.begin_match();
    return p;
}

}  // namespace

SampleMatch::SampleMatch(const Profile& profile) : profile_(profile) {
    menu_.party = {{.name = "You", .colour = 0, .you = true}, {.name = "Maya", .colour = 1, .ready = true}, {.name = "Tess", .colour = 6, .ready = true}};
}

int SampleMatch::random(int below) {
    dice_ ^= dice_ << 13, dice_ ^= dice_ >> 17, dice_ ^= dice_ << 5;
    return int(dice_ % uint32_t(max(below, 1)));
}
int SampleMatch::random_form() {
    std::vector<int> all = forms_of(menu_.map), drawn = all;
    std::erase_if(drawn, [](int f) { return form_picture(f) == kNoPicture; });
    if (drawn.size() >= 6) all = drawn;  // Until every form has a picture.
    return all.empty() ? 0 : all[size_t(random(int(all.size())))];
}
HudPlayer* SampleMatch::find(std::string_view name) {
    for (HudPlayer& p : hud_.players)
        if (p.name == name) return &p;
    return nullptr;
}

void SampleMatch::fill_lobby() {
    menu_.hunters.clear(), menu_.props.clear();
    for (int i = 0; i < 12; ++i) {
        const bool hunters = i < 6;
        std::vector<MenuPlayer>& team = hunters ? menu_.hunters : menu_.props;
        if (int(team.size()) >= menu_.team_size) continue;
        team.push_back({.name = kNames[i], .note = kCarried[i], .colour = i, .you = i == 0, .ready = i == 1 || i == 2 || i == 6, .number = i, .can_mute = i > 0 && i < 6});
    }
    take_weapons(profile_);
}

void SampleMatch::take_weapons(const Profile& profile) {
    profile_ = profile;
    const auto weapons = weapon_table();
    for (size_t s = 0; s < 3; ++s) {
        const int w = profile.loadout.weapon[s];
        HudWeapon& slot = hud_.hunter.slots[s];
        if (slot.weapon != w) slot.loaded = weapons[size_t(w)].magazine;
        slot.weapon = w;
        slot.magazine = weapons[size_t(w)].magazine;
        slot.finish = profile.finish[w] >= 0 ? finish_table()[size_t(profile.finish[w])].id : "";
        slot.wear = profile.wear[w];
    }
    for (auto* team : {&menu_.hunters, &menu_.props})
        for (MenuPlayer& m : *team)
            if (m.you) m.note = std::string(weapons[profile.loadout.weapon[0]].name) + ", " + weapons[profile.loadout.weapon[1]].name;
}

void SampleMatch::begin(Stage stage, float seconds) {
    hud_.stage = stage;
    hud_.seconds_left = seconds;
    hud_.stage_age = hud_.results_age = 0;
    next_event_ = 4;
}

void SampleMatch::count_props() {
    for (HudPlayer& p : hud_.players) p.can_mute = !p.you && p.team == hud_.team;
    hud_.props_total = hud_.props_hiding = 0;
    for (const HudPlayer& p : hud_.players) hud_.props_total += p.team == Team::kProps, hud_.props_hiding += p.team == Team::kProps && p.alive;
}

void SampleMatch::begin_round(Team team) {
    hud_.team = team;
    hud_.round += 1;
    hud_.alive = true;
    hud_.feed.clear(), hud_.sounds.clear();
    hud_.hunter.hit_marks.clear();
    hud_.hunter.waiting_to_start = team == Team::kHunters;
    hud_.hunter.held = 0, hud_.hunter.reloading = false, hud_.hunter.blinded = 0;
    for (HudWeapon& w : hud_.hunter.slots) w.loaded = w.magazine;
    HudProp& me = hud_.prop;
    me = {};
    me.form_changes = me.max_form_changes = me.decoys = me.max_decoys = 3;
    me.flashes = me.max_flashes = 1;
    me.choosing = team == Team::kProps;
    const std::vector<int> forms = forms_of(menu_.map);
    for (size_t i = 0; i < 4 && i < forms.size(); ++i) {
        do me.offered[i] = random_form();
        while (std::find(me.offered.begin(), me.offered.begin() + long(i), me.offered[i]) != me.offered.begin() + long(i));
    }
    me.form = me.offered[0];
    me.health = me.max_health = form_table()[size_t(me.form)].health;
    for (HudPlayer& p : hud_.players) {
        p.team = (p.colour < 6) == (team == Team::kHunters) ? Team::kHunters : Team::kProps;
        p.alive = true;
        p.form = p.team == Team::kProps && team == Team::kProps ? random_form() : -1;
    }
    count_props();
    begin(Stage::kHiding, kHiding);
}

void SampleMatch::end_round(Team winner) {
    HudRoundEnd& e = hud_.round_end;
    e.winner = winner;
    e.won = winner == hud_.team;
    e.seconds_to_spare = max(hud_.seconds_left, 0.f);
    if (winner == Team::kProps) {
        e.found_by.clear();
        for (const HudPlayer& p : hud_.players)
            if (p.team == Team::kProps && p.alive) e.last_prop = p.name, e.last_form = p.form >= 0 ? p.form : random_form();
    }
    (e.won ? hud_.my_wins : hud_.their_wins) += 1;
    const bool done = max(hud_.my_wins, hud_.their_wins) >= hud_.wins_needed;
    hud_.won_match = hud_.my_wins > hud_.their_wins;
    begin(done ? Stage::kMatchOver : Stage::kRoundOver, done ? 25 : kRoundOver);
}

void SampleMatch::say(HudFeedRow::What what, std::string hunter, std::string prop, int form) { hud_.feed.insert(hud_.feed.begin(), {what, std::move(hunter), std::move(prop), form, false, 0}); }

void SampleMatch::pop_someone() {
    std::vector<HudPlayer*> hunters, props;
    for (HudPlayer& p : hud_.players)
        if (!p.you) (p.team == Team::kHunters ? hunters : props).push_back(&p);
    std::erase_if(props, [](HudPlayer* p) { return !p->alive; });
    if (props.empty() || hunters.empty()) return;
    HudPlayer& hunter = *hunters[size_t(random(int(hunters.size())))];
    if (random(3) == 0) {
        hunter.decoys_popped++;
        return say(HudFeedRow::What::kPoppedDecoy, hunter.name, "", random_form());
    }
    HudPlayer& prop = *props[size_t(random(int(props.size())))];
    prop.alive = false;
    hunter.pops++;
    const int form = prop.form >= 0 ? prop.form : random_form();
    say(HudFeedRow::What::kPoppedProp, hunter.name, prop.name, form);
    count_props();
    if (!hud_.props_hiding) hud_.round_end.last_prop = prop.name, hud_.round_end.last_form = form, hud_.round_end.found_by = hunter.name;
}

// Tess, with the AK-47, which reaches a level by it.
void SampleMatch::catch_someone() {
    for (HudPlayer& p : hud_.players)
        if (p.name == "Tess") p.alive = false;
    count_props();
    say(HudFeedRow::What::kPoppedProp, "You", "Tess", find_form("cheese-wheel"));
    hud_.hunter.hit_marks = {{HitKind::kPop, 24, 0}};
    hud_.caught[size_t(find_weapon("ak-47"))] = 1;
}

void SampleMatch::tick_hunter(float seconds, const ControlState& c) {
    HudHunter& h = hud_.hunter;
    const auto weapons = weapon_table();
    const float running = min(length(c.move), 1.f);
    for (HudHitMark& m : h.hit_marks) m.age += seconds;
    std::erase_if(h.hit_marks, [](const HudHitMark& m) { return m.age > 1.2f; });
    if (h.waiting_to_start) return;
    const int before = h.held;
    if (c.is_pressed(Action::kPrimary)) h.held = 0;
    if (c.is_pressed(Action::kSidearm)) h.held = 1;
    if (c.is_pressed(Action::kMelee)) h.held = 2;
    if (c.is_pressed(Action::kNextWeapon)) h.held = (h.held + 1) % 3;
    if (c.is_pressed(Action::kPreviousWeapon)) h.held = (h.held + 2) % 3;
    if (h.held != before) h.full_auto = false;
    if (h.held != before) h.reloading = h.inspecting = false, next_shot_ = 0.3f;
    HudWeapon& slot = h.slots[size_t(h.held)];
    const Weapon& w = weapons[size_t(max(slot.weapon, 0))];
    h.selector = w.full_auto > 0;
    if (h.selector && c.is_pressed(Action::kFireMode) && !h.reloading) h.full_auto = !h.full_auto, next_shot_ = kModeTime;
    const bool aim = c.is_held(Action::kAim) && w.magazine > 0;
    h.aim = saturate(h.aim + seconds / max(w.aim_time, 0.05f) * (aim ? 1.f : -1.f));
    if (c.is_pressed(Action::kInspect)) h.inspecting = !h.inspecting;
    if (aim || running > 0.1f || c.is_held(Action::kFire)) h.inspecting = false;
    if (c.is_pressed(Action::kReload) && slot.loaded < slot.magazine && !h.reloading) h.reloading = true, h.reload_done = 0;
    if (h.reloading) {
        h.reload_done += seconds / max(w.one_at_a_time ? w.reload * float(w.magazine) : w.reload, 0.1f);
        if (h.reload_done >= 1) h.reloading = false, slot.loaded = slot.magazine;
    }
    next_shot_ -= seconds;
    h.spread_degrees = max(h.spread_degrees - 9 * seconds, w.hip_spread + w.moving_spread * running);
    const bool pull = w.automatic || h.full_auto ? c.is_held(Action::kFire) : c.is_pressed(Action::kFire);
    if (!pull || next_shot_ > 0 || h.reloading) return;
    if (w.magazine && !slot.loaded) return void((h.reloading = true, h.reload_done = 0));
    next_shot_ = 60 / max(h.full_auto ? w.full_auto : w.shots_per_minute, 30.f);
    if (w.magazine) slot.loaded--;
    h.spread_degrees = min(h.spread_degrees + w.shot_spread, w.hip_spread + w.moving_spread + w.max_shot_spread);
    // Every shot hits something, so each of the four marks comes round.
    static const HitKind order[] = {HitKind::kScenery, HitKind::kScenery, HitKind::kDecoy, HitKind::kScenery, HitKind::kProp, HitKind::kProp, HitKind::kPop, HitKind::kScenery};
    const HitKind kind = order[size_t(shots_++ % 8)];
    h.hit_marks.push_back({kind, kind == HitKind::kScenery ? 0 : int(w.damage * float(w.pellets) + 0.5f), 0});
    if (h.hit_marks.size() > 6) h.hit_marks.erase(h.hit_marks.begin());
}

void SampleMatch::tick_prop(float seconds, const ControlState& c) {
    HudProp& me = hud_.prop;
    me.hurt_age += seconds;
    clock_ += seconds;
    auto become = [&](int form) {
        me.form = form;
        me.health = me.max_health = form_table()[size_t(form)].health;
    };
    if (me.choosing) {
        const Action picks[] = {Action::kChoose1, Action::kChoose2, Action::kChoose3, Action::kChoose4};
        for (size_t i = 0; i < 4; ++i)
            if (c.is_pressed(picks[i]) && me.offered[i] >= 0) become(me.offered[i]);
    } else {
        if (c.is_pressed(Action::kChangeForm) && me.form_changes > 0 && !me.locked) me.form_changes--, become(random_form());
        if (c.is_pressed(Action::kCopy) && me.form_changes > 0 && me.pointing_at >= 0) me.form_changes--, become(me.pointing_at);
        if (c.is_pressed(Action::kDecoy) && me.decoys > 0) me.decoys--;
        if (c.is_pressed(Action::kFlash) && me.flashes > 0) me.flashes--, me.hunters_dazzled = 2, clock_ = 0;
        if (clock_ > 2.5f) me.hunters_dazzled = 0;
        me.pointing_at = std::fmod(hud_.stage_age, 14.f) > 8 ? me.offered[2] : -1;
    }
    if (c.is_pressed(Action::kLock)) me.locked = !me.locked;
    if (length(c.move) > 0.3f) me.locked = false;
    if (hud_.stage == Stage::kHunt || hud_.stage == Stage::kFrenzy) {
        if (me.whistle_in < 0 && !me.whistling) me.whistle_in = me.whistle_every = 22;
        me.whistle_in -= seconds;
        me.whistling = me.whistle_in < 0;
        if (me.whistle_in < -1.8f) me.whistle_in = me.whistle_every = 22, me.whistling = false;
        if (me.whistling) hud_.sounds = {{HudSound::What::kWhistle, 0.4f, 1, -me.whistle_in}};
    }
}

void SampleMatch::update(float seconds, const ControlState& c) {
    if (held_) return;
    seconds = min(seconds, 0.1f);
    if (menu_.finding) {
        menu_.finding_seconds += seconds;
        if (menu_.finding_seconds > kFinding) {
            menu_.finding = false;
            menu_.in_lobby = true;
            menu_.your_team = Team::kHunters;
            menu_.starts_in = -1;
            menu_.starts_from = kLobby;
            ready_steps_ = 0;
            clock_ = 0;
            fill_lobby();
        }
    }
    if (menu_.in_lobby && !hud_.in_match) {
        clock_ += seconds;
        for (; ready_steps_ < int(clock_ / 0.8f); ++ready_steps_) {  // The others get ready one by one.
            std::vector<MenuPlayer*> waiting;
            for (auto* team : {&menu_.hunters, &menu_.props})
                for (MenuPlayer& m : *team)
                    if (!m.ready && !m.you) waiting.push_back(&m);
            if (!waiting.empty()) waiting[size_t(random(int(waiting.size())))]->ready = true;
        }
        if (menu_.starts_in < 0 && clock_ > 2) menu_.starts_in = menu_.starts_from;
        else if (menu_.starts_in >= 0) menu_.starts_in -= seconds;
        if (menu_.starts_in >= 0 && menu_.starts_in <= seconds) {
            hud_ = {};
            hud_.in_match = true;
            hud_.map_name = map_name(menu_.map);
            for (const auto* team : {&menu_.hunters, &menu_.props})
                for (const MenuPlayer& m : *team) hud_.players.push_back({.number = m.number, .name = m.name, .colour = m.colour, .honours = kHonours[m.colour], .you = m.you, .muted = m.muted, .ping_ms = kPings[m.colour]});
            take_weapons(profile_);
            begin_round(menu_.your_team);
            menu_.in_lobby = false;
        }
    }
    if (!hud_.in_match) return;

    hud_.seconds_left -= seconds;
    hud_.stage_age += seconds;
    if (hud_.results_age >= 0) hud_.results_age = hud_.stage_age;
    for (HudFeedRow& f : hud_.feed) f.age += seconds;
    for (HudSound& s : hud_.sounds) s.age += seconds;
    std::erase_if(hud_.sounds, [](const HudSound& s) { return s.age > 2.4f; });
    const bool playing = hud_.stage == Stage::kHiding || hud_.stage == Stage::kHunt || hud_.stage == Stage::kFrenzy;
    if (playing) {
        if (hud_.team == Team::kHunters) tick_hunter(seconds, c);
        else if (hud_.alive) tick_prop(seconds, c);
    }
    if (hud_.stage == Stage::kHunt || hud_.stage == Stage::kFrenzy) {
        for (HudPlayer& p : hud_.players) p.talking = !p.you && !p.muted && p.alive && int(hud_.stage_age * 0.5f + float(p.colour) * 1.7f) % 9 == 0;
        if (hud_.team == Team::kHunters && std::fmod(hud_.stage_age, 22.f) < seconds && hud_.stage_age > 5)
            hud_.sounds = {{HudSound::What::kWhistle, 0.7f, 0.9f, 0}, {HudSound::What::kWhistle, -1.4f, 0.3f, 0}};
        if (your_catch_ >= 0 && (your_catch_ -= seconds) < 0) catch_someone();
        next_event_ -= seconds;
        if (next_event_ <= 0) next_event_ = 9, pop_someone();
        if (!hud_.props_hiding) return end_round(Team::kHunters);
    }
    if (hud_.stage == Stage::kHunt && hud_.seconds_left <= kFrenzy) {
        const float left = hud_.seconds_left;
        begin(Stage::kFrenzy, left);
    }
    if (hud_.seconds_left > 0) return;
    switch (hud_.stage) {
        case Stage::kHiding:
            hud_.hunter.waiting_to_start = hud_.prop.choosing = false;
            begin(Stage::kHunt, kHunt);
            break;
        case Stage::kFrenzy: end_round(Team::kProps); break;
        case Stage::kRoundOver: begin_round(hud_.team == Team::kHunters ? Team::kProps : Team::kHunters); break;
        case Stage::kMatchOver: hud_.seconds_left = 0; break;
        default: break;
    }
}

void SampleMatch::answer(const Request& r, Interface& ui) {
    using W = Request::What;
    const Profile& profile = ui.profile;
    switch (r.what) {
        case W::kFindMatch:
        case W::kHostMatch: {
            profile_ = profile;
            menu_.team_size = profile.team_size;
            std::vector<MapId> wanted;
            for (int m = 0; m < kMapCount; ++m)
                if (profile.maps >> m & 1) wanted.push_back(MapId(m));
            if (r.what == W::kHostMatch) menu_.map = MapId(profile.friends_map);
            else if (!wanted.empty()) menu_.map = wanted[size_t(random(int(wanted.size())))];
            menu_.finding = true, menu_.joining = false;
            menu_.invite_code.clear(), menu_.problem.clear();
            menu_.finding_seconds = r.what == W::kHostMatch ? kFinding : 0;  // Your own lobby opens at once.
            break;
        }
        case W::kStopFinding: menu_.finding = false; break;
        case W::kReady:
            for (auto* team : {&menu_.hunters, &menu_.props})
                for (MenuPlayer& m : *team)
                    if (m.you) m.ready = r.value != 0;
            break;
        case W::kSwapTeam: {
            auto& from = menu_.your_team == Team::kHunters ? menu_.hunters : menu_.props;
            auto& to = menu_.your_team == Team::kHunters ? menu_.props : menu_.hunters;
            const auto you = std::find_if(from.begin(), from.end(), [](const MenuPlayer& m) { return m.you; });
            if (you == from.end() || to.empty()) break;
            std::swap(*you, to.front());
            std::rotate(from.begin(), from.begin() + (you - from.begin()), from.end());
            menu_.your_team = menu_.your_team == Team::kHunters ? Team::kProps : Team::kHunters;
            for (auto* team : {&menu_.hunters, &menu_.props})
                for (MenuPlayer& m : *team) m.can_mute = !m.you && (team == &menu_.hunters) == (menu_.your_team == Team::kHunters);
            break;
        }
        case W::kMute:
            for (auto* team : {&menu_.hunters, &menu_.props})
                for (MenuPlayer& m : *team)
                    if (m.number == r.value) m.muted = !m.muted;
            for (HudPlayer& p : hud_.players)
                if (p.number == r.value) p.muted = !p.muted;
            break;
        case W::kLeaveMatch: hud_ = {}, menu_.in_lobby = menu_.finding = false; break;
        case W::kPlayAgain:
            for (HudPlayer& p : hud_.players)
                if (p.you || p.colour % 3 == 1) p.wants_rematch = p.you ? r.value != 0 : true;
            break;
        case W::kLoadoutChanged: take_weapons(profile); break;
        case W::kAccount:
            switch (AccountState& a = menu_.account; AccountWish(r.value)) {
                case AccountWish::kMake:
                case AccountWish::kUseCode: a = sample_account(""), a.name = r.value == int(AccountWish::kMake) ? r.text : a.name; break;
                case AccountWish::kRename: a.name = r.text, a.number = 1 + random(9999); break;
                case AccountWish::kMacCode: a.mac_code = "7QF2MK3XBD", a.mac_code_seconds = 600; break;
                case AccountWish::kRescueCode: a.rescue_code = "H4TKB9QX2MWD7NRC5JVE", a.has_rescue = true; break;
                case AccountWish::kOnlyThisMac: a.macs = 1; break;
                case AccountWish::kMeetAgain: std::erase(a.avoided, r.text); break;
                case AccountWish::kDelete: a = {.link = AccountState::Link::kNew}; break;
                case AccountWish::kTryAgain: a.link = AccountState::Link::kHere, a.unanswered = false; break;
                case AccountWish::kForgetCodes: a.mac_code.clear(), a.rescue_code.clear(); break;
                case AccountWish::kHistory: break;
            }
            break;
        case W::kInvite:
            if (!menu_.in_lobby) answer({W::kHostMatch}, ui);
            menu_.invite_code = "K7QF-2MXA-9PTD-4WHB-8JRC-5NVE";
            break;
        case W::kJoinMatch:
            menu_.problem.clear();
            answer({W::kFindMatch}, ui);
            menu_.joining = true;
            break;
        default: break;
    }
}

// --- The designed screens ---

const std::vector<std::string>& SampleMatch::scenes() {
    static const std::vector<std::string> all = {
        "main", "finding", "opening", "friends", "friends-join", "friends-invite", "friends-online", "friends-online-join", "friends-online-invite", "problem", "main-account", "hello", "hello-code", "account", "account-matches", "account-rename", "account-mac", "account-rescue", "account-delete", "account-avoided", "account-away", "account-banned", "account-copy", "play-official", "play-official-friends", "play-fun", "lobby-official", "lobby-fun", "player", "player-report", "play", "play-many", "lobby", "loadout", "loadout-weapons", "loadout-many", "loadout-close", "loadout-in-hand", "loadout-gloves", "loadout-gloves-close", "loadout-gloves-in-hand", "loadout-prop", "loadout-prop-smoke", "loadout-prop-burst", "loadout-prop-laugh", "hunters", "hunters-many", "settings-graphics", "settings-controls", "settings-crosshair", "settings-sound", "settings-accessibility", "settings-credits", "pause",
        "hunter-hiding", "hunter-hunt", "hunter-whistle", "hunter-frenzy", "hunter-inspect", "hunter-weapon-level", "hunter-catch", "scoreboard", "scoreboard-official",
        "prop-hiding", "prop-hunt", "prop-locked", "prop-whistle", "prop-hit", "prop-popped", "prop-replay", "round-headline", "last-catch", "round-over", "match-over", "match-over-official", "match-over-fun", "match-counting", "match-xp", "match-level", "match-level-scores", "match-level-up", "rewards", "rewards-wanted", "rewards-wanted-done", "rewards-badges", "rewards-mastery", "year", "barrel-pick", "barrel-pick-bounty", "barrel-pick-poster", "barrel", "barrel-open", "barrel-kept", "barrel-complete", "barrel-surprise", "barrel-hunter",
        "inventory", "inventory-rarity", "inventory-search", "inventory-nothing", "inventory-empty", "inventory-skin", "inventory-gloves", "inventory-prop", "inventory-hunters"};
    return all;
}

bool SampleMatch::set_scene(std::string_view name, Interface& ui, bool hold) {
    const std::vector<std::string>& all = scenes();
    if (std::find(all.begin(), all.end(), name) == all.end()) return false;
    auto is = [&](std::string_view s) { return name == s; };
    auto open = [&](Screen screen) { ui.show(screen), ui.settle(menu_, hud_); return true; };
    auto form = [](const char* id) { return std::max(find_form(id), 0); };
    held_ = hold && !is("hunter-catch");            // That one is for a film.
    your_catch_ = is("hunter-catch") ? 1.6f : -1;
    dice_ = 0x9e3779b9;
    const bool online = name.starts_with("friends-online"), inviting = name.starts_with("friends") && name.ends_with("invite");
    menu_.online = online || is("opening");
    menu_.finding = is("finding") || is("opening");
    menu_.opening = is("opening");
    menu_.finding_seconds = 23;
    menu_.map = MapId::kVillage;
    menu_.team_size = 6;
    const bool lobby = name.starts_with("lobby") || name.starts_with("player");
    menu_.in_lobby = lobby || inviting;
    menu_.account = sample_account(name);
    menu_.official = menu_.account.ours() && !name.ends_with("fun");
    menu_.can_let_everyone_in = is("lobby-official"), menu_.everyone_may_come = false;
    menu_.invite_code = !inviting ? "" : online ? "K7QF2M" : "K7QF-2MXA-9PTD-4WHB-8JRC-5NVE";
    menu_.invite_link = inviting && online ? "https://play.example.com/j/K7QF2M" : "";
    menu_.problem = "";
    menu_.joining = false;
    ui.close_dialog();
    hud_ = {};

    menu_.today = kToday;
    const bool everything = ui.progress.everything;
    ui.progress = sample_progress(name);
    ui.progress.everything = everything;

    if (is("main") || is("main-account") || is("finding") || is("opening")) return open(Screen::kMain);
    if (name.starts_with("hello")) {
        open(Screen::kMain), ui.open_hello();
        if (is("hello-code")) ui.show_code_page();
        ui.enter_text(is("hello") ? "Ada" : "7QF2MK3");
        return open(Screen::kMain);
    }
    if (is("account-copy")) return open(Screen::kMain), ui.open_account(Dialog::kChanged), open(Screen::kMain);
    if (is("account-away") || is("account-banned")) return open(Screen::kMain), ui.open_account(is("account-away") ? Dialog::kAway : Dialog::kBanned), open(Screen::kMain);
    if (name.starts_with("account")) {
        ui.open_account(is("account-matches"));
        if (is("account-rename")) ui.open_account(Dialog::kRename), ui.enter_text("Ada");
        if (is("account-mac")) ui.open_account(Dialog::kMacCode);
        if (is("account-rescue")) ui.open_account(Dialog::kRescue);
        if (is("account-delete")) ui.open_account(Dialog::kDelete);
        if (is("account-avoided")) ui.open_account(Dialog::kAvoided);
        return ui.settle(menu_, hud_), true;
    }
    if (name.starts_with("play-official") || is("play-fun")) return ui.map_copies = 1, ui.play_kind(!is("play-fun"), name.ends_with("friends")), open(Screen::kPlay);
    if (is("rewards")) return open(Screen::kRewards);
    if (name.starts_with("rewards-wanted")) return open(Screen::kRewards), ui.show_rewards(RewardsPage::kWanted), true;
    if (is("rewards-badges")) return open(Screen::kRewards), ui.show_rewards(RewardsPage::kWall), true;
    if (is("rewards-mastery")) return open(Screen::kRewards), ui.show_rewards(RewardsPage::kMastery), true;
    if (is("year")) return open(Screen::kYear);
    if (name.starts_with("inventory")) {
        Wanted wanted;
        if (is("inventory-rarity")) wanted.sort = Sort::kRarity, wanted.paints = 1 << int(NameColour::kRare) | 1 << int(NameColour::kLegendary);
        if (is("inventory-search") || is("inventory-skin")) wanted.words = is("inventory-skin") ? "kraken ak" : "ak";
        if (is("inventory-nothing")) wanted.words = "banana";
        if (is("inventory-gloves")) wanted.type = kGloveType;
        if (is("inventory-hunters")) wanted.type = kHunterType;
        if (is("inventory-prop")) wanted.type = kPropType;
        if (is("inventory-empty")) ui.progress.everything = false;
        open(Screen::kInventory);
        ui.show_inventory(wanted, is("inventory-skin") || is("inventory-gloves") || is("inventory-prop") ? 0 : -1);
        return ui.settle(menu_, hud_), true;
    }
    if (name.starts_with("barrel-pick")) return open(Screen::kBarrel), ui.pick_barrel(is("barrel-pick-bounty") ? find_barrel("level") : is("barrel-pick-poster") ? find_barrel("market") : find_barrel("deep")), true;
    if (name.starts_with("barrel")) return open(Screen::kBarrel), ui.show_barrel(is("barrel") || is("barrel-surprise") ? 0 : 3, is("barrel-kept") || is("barrel-complete") || is("barrel-hunter") ? 0 : -1), true;
    if (name.starts_with("friends") && !inviting) {
        ui.show(Screen::kMain), ui.settle(menu_, hud_);
        const bool join = name.ends_with("join");
        ui.open_friends(join, !join ? "" : online ? "K7QF" : "K7QF2MXA9PTD4W");
        return open(Screen::kMain);
    }
    if (is("problem")) {
        menu_.joining = true;
        menu_.problem = "The host did not answer.";
        return open(Screen::kMain);
    }
    if (is("play") || is("play-many")) return ui.map_copies = is("play-many") ? 3 : 1, open(Screen::kPlay);  // As it would be with 24 maps.
    if (name.starts_with("loadout")) {
        ui.weapon_copies = is("loadout-many") ? 6 : 1;  // As it would be with 18 rifles.
        const int slot = name.starts_with("loadout-gloves") ? Interface::kGloveSlot : name.starts_with("loadout-prop") ? Interface::kPropSlot : ui.loadout_slot() >= Interface::kGloveSlot ? 0 : ui.loadout_slot();
        const PropPart part = is("loadout-prop-laugh") ? PropPart::kLaugh : is("loadout-prop") || is("loadout-prop-burst") ? PropPart::kBurst : PropPart::kSmoke;
        if (slot == Interface::kPropSlot) ui.profile.prop.which = {uint8_t(find_prop_part(PropPart::kSmoke, "rose")), uint8_t(find_prop_part(PropPart::kBurst, "lemon")), uint8_t(find_prop_part(PropPart::kLaugh, "yoo-hoo"))};
        ui.show_loadout({.slot = slot, .category = is("loadout-weapons") || is("loadout-many") ? WeaponCategory::kRifle : WeaponCategory::kNone,
                         .close = name.ends_with("close") || name.ends_with("in-hand"), .in_hands = name.ends_with("in-hand"), .part = part, .tried = is("loadout-prop-smoke") || is("loadout-prop-burst")});
        return ui.settle(menu_, hud_), true;
    }
    if (is("hunters") || is("hunters-many")) {
        if (is("hunters-many"))  // As the list would be with 24 of them.
            for (size_t real = ui.hunter_kinds.size(); real > 0 && ui.hunter_kinds.size() < 24;) ui.hunter_kinds.push_back(ui.hunter_kinds[ui.hunter_kinds.size() % real]), ui.hunter_kinds.back().id += "-again";
        return open(Screen::kHunters);
    }
    if (lobby || inviting) {
        fill_lobby();
        menu_.props.pop_back();
        if (menu_.account.ours())
            for (auto* team : {&menu_.hunters, &menu_.props})
                for (MenuPlayer& m : *team)
                    if (!m.you) m.can_report = true, m.level = 1 + (m.colour * 7) % 30, m.note = "Level " + std::to_string(m.level), m.name += m.colour % 2 ? " #0934" : " #7710";
        for (auto* team : {&menu_.hunters, &menu_.props})
            for (MenuPlayer& m : *team) m.ready = !m.you && m.name != "June" && m.name != "Kit", m.talking = m.name == "Maya", m.muted = m.name == "Otto";
        menu_.starts_from = 20, menu_.starts_in = 12;
        clock_ = 3, ready_steps_ = 3;
        open(Screen::kLobby);
        if (inviting) ui.open_friends(false), ui.settle(menu_, hud_);
        if (name.starts_with("player")) {
            ui.open_player(menu_.hunters[1].number, menu_.hunters[1].name);
            if (is("player-report")) ui.ask_reason();
            ui.settle(menu_, hud_);
        }
        return true;
    }
    static const char* const pages[] = {"settings-graphics", "settings-controls", "settings-crosshair", "settings-sound", "settings-accessibility", "settings-credits"};
    for (int i = 0; i < int(SettingsPage::kCount); ++i)
        if (is(pages[i])) return open(Screen::kMain), ui.show_settings(SettingsPage(i)), ui.settle(menu_, hud_), true;

    // The rest are in a match.
    fill_lobby();
    const bool prop = name.starts_with("prop"), over = name.starts_with("match-over") || is("match-counting") || is("match-xp") || name.starts_with("match-level");
    hud_.in_match = true;
    hud_.map_name = map_name(menu_.map);
    for (const auto* team : {&menu_.hunters, &menu_.props})
        for (const MenuPlayer& m : *team) hud_.players.push_back({.number = m.number, .name = m.name, .colour = m.colour, .honours = m.you ? ui.progress.honours() : kHonours[m.colour], .you = m.you, .muted = m.muted, .ping_ms = kPings[m.colour]});
    take_weapons(profile_);
    hud_.round = 4;
    begin_round(prop ? Team::kProps : Team::kHunters);
    // The designs show you with your own colour on both sides.
    if (prop) {
        for (HudPlayer& p : hud_.players) {
            p.team = (p.colour > 5 && p.name != "Zeke") || p.you ? Team::kProps : Team::kHunters;
            p.form = p.team == Team::kProps ? random_form() : -1;
        }
        count_props();
    }
    hud_.my_wins = 2, hud_.their_wins = 2;
    auto pop = [&](std::initializer_list<const char*> names) {
        for (const char* n : names)
            if (HudPlayer* p = find(n)) p->alive = false;
        count_props();
    };
    auto stage = [&](Stage s, float left, float age) { hud_.stage = s, hud_.seconds_left = left, hud_.stage_age = hud_.results_age = age, hud_.hunter.waiting_to_start = hud_.prop.choosing = false; };
    using F = HudFeedRow::What;
    auto feed = [&](F what, const char* hunter, const char* who, const char* id) {
        say(what, hunter, who, form(id));
        hud_.feed.front().age = 1;
    };
    HudHunter& h = hud_.hunter;
    HudProp& me = hud_.prop;
    auto as = [&](const char* id) { me.form = form(id), me.health = me.max_health = form_table()[size_t(me.form)].health; };
    as("wine-barrel");
    h.spread_degrees = 1.2f;
    if (HudPlayer* talker = find(prop ? "Tess" : is("hunter-frenzy") ? "Otto" : "Maya")) talker->talking = is("prop-locked") || (!prop && !over);
    if (is("hunter-hiding")) hud_.seconds_left = 14, hud_.stage_age = 8;
    if (is("hunter-hunt") || is("pause")) stage(Stage::kHunt, 161, 49), pop({"Lou"}), feed(F::kPoppedProp, "Maya", "Lou", "hay-bale"), h.slots[0].loaded = 24;
    if (is("hunter-whistle")) {
        stage(Stage::kHunt, 112, 98), pop({"Lou", "Tess"});
        feed(F::kPoppedProp, "Maya", "Lou", "hay-bale"), feed(F::kPoppedDecoy, "Otto", "", "amphora"), feed(F::kPoppedProp, "You", "Tess", "cheese-wheel");
        h.slots[0].loaded = 11;
        h.breath.left = 0.55f;
        h.hit_marks = {{HitKind::kProp, 24, 0.13f}};
        ui.settings.show_sounds = ui.settings.show_sounds || hold;
        hud_.sounds = {{HudSound::What::kWhistle, 0.7f, 1, 0.5f}, {HudSound::What::kWhistle, -1.9f, 0.2f, 0.5f}};
    }
    if (is("hunter-frenzy")) {
        stage(Stage::kFrenzy, 27, 1.6f), pop({"Lou", "Tess", "Bo", "Kit"});
        feed(F::kPoppedDecoy, "Otto", "", "amphora"), feed(F::kPoppedProp, "You", "Tess", "cheese-wheel");
        h.held = 1, h.slots[1].loaded = 2;
    }
    if (is("hunter-weapon-level") || is("hunter-catch")) {
        stage(Stage::kHunt, 112, 98), pop({"Lou"});
        h.slots[0] = {find_weapon("ak-47"), 19, 30, "krakens-toll", 0.03f};
        feed(F::kPoppedProp, "Maya", "Lou", "hay-bale");
        if (is("hunter-weapon-level")) catch_someone(), h.hit_marks[0].age = 0.13f;
    }
    if (is("hunter-inspect")) {
        stage(Stage::kHunt, 161, 49), h.inspecting = true;
        for (size_t i = 0; i < weapon_table().size(); ++i)
            if (std::string_view(weapon_table()[i].id) == "ak-47") h.slots[0] = {int(i), 30, 30, "krakens-toll", 0.03f};
    }
    if (name.starts_with("scoreboard")) {
        stage(Stage::kHunt, 96, 114), pop({"Tess", "Ines", "Zeke"});
        hud_.round = 5;
        const int found[12] = {2, 1, 0, 0, 0, 0}, fooled[12] = {1, 0, 3, 1, 0, 2}, hid[12] = {0, 0, 0, 0, 0, 0, 84, 114, 71, 114, 114, 51}, baited[12] = {0, 0, 0, 0, 0, 0, 2, 1, 3, 0, 1, 2};
        for (HudPlayer& p : hud_.players) p.pops = found[p.colour], p.decoys_popped = fooled[p.colour], p.seconds_survived = hid[p.colour], p.shots_baited = baited[p.colour], p.talking = p.name == "Maya", p.muted = p.name == "Otto";
    }
    if (is("prop-hiding")) {
        hud_.seconds_left = 22, hud_.stage_age = 8;
        me.offered = {form("wine-barrel"), form("amphora"), form("watering-can"), form("cheese-wheel")};
    }
    if (prop && !is("prop-hiding")) {
        stage(Stage::kHunt, 161, 49), pop({"Lou"});
        feed(F::kPoppedProp, "Maya", "Lou", "hay-bale");
        me.whistle_every = 22, me.whistle_in = 15;
        me.decoys = 2;
        if (is("prop-locked")) hud_.seconds_left = 139, me.locked = true, me.whistle_in = 3, me.form_changes = 1, as("amphora");
        if (is("prop-whistle")) {
            hud_.seconds_left = 118, pop({"Kit"}), hud_.feed.clear();
            me.locked = true, me.whistle_in = -0.6f, me.whistling = true, me.form_changes = me.decoys = 1, as("rubber-duck");
        }
        if (is("prop-hit")) {
            me.breath = {0.2f, true};
            stage(Stage::kFrenzy, 24, 6), as("cheese-wheel"), pop({"Tess", "Bo", "Kit"});
            hud_.feed.clear(), feed(F::kPoppedDecoy, "Maya", "", "amphora"), feed(F::kPoppedProp, "June", "Bo", "amphora");
            me.max_health = 60, me.health = 21, me.hurt_age = 0.15f, me.hurt_amount = 24, me.hurt_from = -1.2f, me.hunters_dazzled = 2;
            me.whistle_in = 9, me.decoys = 1, me.form_changes = 0, me.flashes = 0;
        }
        if (is("prop-popped") || is("prop-replay")) {
            stage(Stage::kFrenzy, 11, 19), pop({"Tess", "Bo", "You"});
            hud_.feed.clear(), feed(F::kPoppedProp, "June", "You", "cheese-wheel");
            hud_.alive = false, hud_.watching = "Ines";
            hud_.popped = {"June", form("cheese-wheel"), 182, 2, 41};
        }
    }
    if (is("round-over") || is("round-headline") || is("last-catch")) {
        stage(Stage::kRoundOver, 5, 3), pop({"Tess", "Bo", "Ines", "Kit", "Lou", "Zeke"});
        hud_.my_wins = 3;
        hud_.round_end = {Team::kHunters, true, "Ines", form("hay-bale"), "You", 8};
    }
    if (is("round-headline") || is("last-catch")) hud_.seconds_left = 14, hud_.stage_age = 1.5f, hud_.results_age = -1;
    if (is("prop-replay") || is("last-catch")) {
        const bool last = is("last-catch");
        HudReplay& r = hud_.replay;
        r = {.on = true, .last_catch = last, .hunter = last ? "You" : "June", .prop = last ? "Ines" : "You", .form = form(last ? "hay-bale" : "cheese-wheel")};
        if (const HudPlayer* by = find(r.hunter)) r.hunter_colour = by->colour;
        r.eyes.slots = h.slots;
        r.eyes.spread_degrees = 1.6f;
        r.age = last ? 5.1f : 3, r.left = last ? 2 : 3.2f, r.shown = last ? 0.84f : 0.48f, r.caught_at = 0.81f, r.caught = last;
        if (last) r.eyes.hit_marks = {{HitKind::kPop, 24, 0.13f}};
        else r.eyes.slots[0] = {find_weapon("ak-47"), 21, 30, "krakens-toll", 0.03f};
    }
    if (over) {
        stage(Stage::kMatchOver, 20, 4);
        hud_.my_wins = 4, hud_.their_wins = 2, hud_.won_match = true;
        const int found[12] = {4, 5, 2, 4, 1, 2, 4, 2, 2, 3, 1, 4}, hidden[12] = {495, 451, 362, 588, 320, 536, 400, 432, 524, 598, 273, 358}, fooled[12] = {5, 3, 14, 6, 2, 8, 6, 9, 2, 4, 7, 5};
        for (HudPlayer& p : hud_.players) p.pops = found[p.colour], p.seconds_survived = hidden[p.colour], p.decoys_popped = fooled[p.colour], p.wants_rematch = p.colour >= 1 && p.colour <= 8;
    }
    if (menu_.account.ours())
        for (HudPlayer& p : hud_.players)
            if (!p.you) p.can_report = true, p.can_mute = p.team == hud_.team, p.name += p.colour % 2 ? " #0934" : " #7710";
    ui.hold_scores(name.starts_with("scoreboard"));
    open(is("pause") ? Screen::kPause : Screen::kMatch);
    if (is("match-xp")) ui.show_pay(hold);
    if (is("match-counting")) ui.show_pay(false);
    if (is("match-level") || is("match-level-up")) ui.show_pay(false);  // As it is for a player, from the start,
    if (is("match-level-up")) ui.show_rise(1.9f);                       // or in its full light.
    return true;
}

}  // namespace ph
