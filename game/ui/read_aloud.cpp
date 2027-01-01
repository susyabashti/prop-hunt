// Menus read aloud, for players who cannot see them well: which screen is open, what has the focus, and what happens.
//
// Every widget knows its own words (Ui::Words). Here they are put in order with everything that is not a widget. The rule
// is that a voice says what the screen shows and nothing else, so nobody learns more than the others by listening.
// What moves with every step or shot stays silent: the aim point, hits, and what a Prop could copy.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"

namespace ph {

namespace {

const char* screen_name(Screen s) {
    switch (s) {
        case Screen::kMain: return "Main menu";
        case Screen::kPlay: return "Play";
        case Screen::kLobby: return "Lobby";
        case Screen::kLoadout: return "Loadout";
        case Screen::kHunters: return "Choose your Hunter";
        case Screen::kSettings: return "Settings";
        case Screen::kPause: return "Paused";
        case Screen::kRewards: return "Rewards";
        case Screen::kBarrel: return "A barrel";
        case Screen::kYear: return "The badge of the year";
        case Screen::kAccount: return "Your account";
        case Screen::kInventory: return "Inventory";
        case Screen::kMatch:
        case Screen::kCount: break;
    }
    return "";
}
const char* page_name(SettingsPage p) {
    static const char* const names[] = {"Graphics", "Controls", "Crosshair", "Sound", "Accessibility", "Credits", ""};
    return names[size_t(p)];
}
constexpr int kHeadline = 2;  // The part of a place that is open while the results wait for the last catch.
constexpr int kPay = 3;       // And the one after the scores.
bool in_play(Stage s) { return s == Stage::kHiding || s == Stage::kHunt || s == Stage::kFrenzy; }

}  // namespace

void Interface::speak(std::string words, bool at_once) {
    if (!settings.read_aloud) return;
    if (at_once) lines_.clear();  // They would have been cut off anyway.
    if (at_once || !words.empty()) lines_.push_back({std::move(words), at_once});
}

std::vector<SpokenLine> Interface::take_lines() {
    // Hunters find Props by their whistles. Whatever can wait does not talk over one.
    if (hud_ && in_match_ && screen_ == Screen::kMatch && hud_->team == Team::kHunters && std::none_of(lines_.begin(), lines_.end(), [](const SpokenLine& l) { return l.at_once; }))
        for (const HudSound& s : hud_->sounds)
            if (s.what == HudSound::What::kWhistle && s.age < 2) return {};
    std::vector<SpokenLine> lines = std::exchange(lines_, {});
    for (SpokenLine& l : lines) l.text = for_the_ear(l.text);
    return lines;
}

void Interface::read_aloud() {
    if (!settings.read_aloud) {
        lines_.clear();
        if (aloud_.on && aloud_.started) lines_.push_back({"Read menus aloud, off", true});  // The last words.
        aloud_ = {.started = true};
        return;
    }
    Aloud& a = aloud_;
    // Turned on in Settings, the switch itself says so. Nobody has to hear again where they are.
    const bool quietly = !a.on && a.started;
    a.on = a.started = true;
    a.open += ui_.seconds();

    // In a match another stage is another place, and so is every round.
    Place place{screen_, dialog_};
    if (dialog_ == Dialog::kFriends) place.part[0] = in_lobby_ ? 3 + !menu_.invite_code.empty() : joining_ ? 1 : menu_.opening ? 2 : 0;
    else if (screen_ == Screen::kMain) place.part[0] = menu_.finding + menu_.joining + 2 * menu_.opening;
    else if (screen_ == Screen::kPlay) place.part[0] = friends_only_, place.part[1] = menu_.account.ours() && official_;
    else if (dialog_ == Dialog::kMacCode || dialog_ == Dialog::kRescue) place.part[0] = menu_.account.mac_code.empty() && menu_.account.rescue_code.empty();
    else if (screen_ == Screen::kBarrel) place.part[0] = box_.asked >= 0;
    else if (screen_ == Screen::kMatch && hud_) {
        // The results can come after their headline. While a replay is on, whatever else happens has to wait for its end.
        if (hud_->replay.on && a.place.screen == screen_ && a.place.dialog == dialog_) place = a.place;
        else place = {screen_, dialog_, {hud_->round, int(hud_->stage), int(hud_->team), in_play(hud_->stage) ? hud_->alive : hud_->results_age < 0 ? kHeadline : pay_ ? kPay : 1}};
    }
    if (place != a.place) {
        const Place before = std::exchange(a.place, place);
        a.open = 0;
        ui_.hint_words.clear();
        if (!quietly) read_place(before);
        if (hud_) a.feed = hud_->feed, a.seconds = int(std::ceil(hud_->seconds_left));
    }

    if (dialog_ == Dialog::kNone) read_menu_news();
    if (hud_ && in_match_ && screen_ == Screen::kMatch) read_match_news(*hud_);
    const bool by_hand = ui_.by_hand();
    if (std::string words = ui_.take_words(); !words.empty()) {
        speak(std::move(words), by_hand);
        if (by_hand) a.hints = false;
    }

    if (a.page && a.open > 0.35f) speak(words_for_place()), a.page = false;

    // Then the keys, for anyone who has not found their own way by now.
    if (std::string keys = std::exchange(ui_.hint_words, {}); !keys.empty() && a.hints) speak(std::move(keys)), a.hints = false;
    ui_.wants_hints = a.hints && a.open > 0.4f;
}

void Interface::read_place(const Place& before) {
    Aloud& a = aloud_;
    // Another page of the same thing, such as the other kind of match: the control that turned it says so first.
    const bool same = before.screen == screen_ && before.dialog == dialog_, turned = same && (dialog_ == Dialog::kFriends ? !in_lobby_ : screen_ == Screen::kPlay);
    // Back from a panel, the name is enough.
    const bool again = before.screen == screen_ && before.dialog != Dialog::kNone && dialog_ == Dialog::kNone && screen_ != Screen::kMatch;
    a.hints = !turned && !again && dialog_ == Dialog::kNone;
    a.page = turned;
    if (turned) return;
    a.headline = same && screen_ == Screen::kMatch && before.part[3] == kHeadline && before.part[0] == a.place.part[0] && before.part[1] == a.place.part[1];
    ui_.forget_words();
    std::string words = again ? screen_name(screen_) : words_for_place();
    if (before.screen == Screen::kCount && screen_ == Screen::kMain) words = "A Fistful of Props. " + words;  // The game starts.
    speak(std::move(words), true);
    if (hud_ && screen_ == Screen::kMatch && dialog_ == Dialog::kNone && up(*hud_) && !pay_) read_scores(*hud_, true);
}

// The title of what is open, and the text on it that belongs to no control.
std::string Interface::words_for_place() const {
    std::string out;
    if (dialog_ >= Dialog::kHello) return words_for_account();
    if (dialog_ == Dialog::kProblem) return problem_title_ + ". " + problem_;
    if (dialog_ == Dialog::kFriends) {
        constexpr std::string_view kNetwork = "For now, codes only work between computers on the same network.";
        if (in_lobby_ && menu_.invite_code.empty()) return "Invite friends. Only the player who opened this lobby can invite more friends.";
        const bool online = in_lobby_ ? !menu_.invite_link.empty() : menu_.online;
        if (in_lobby_) {
            out = online ? "Invite friends. Send your friends the link, or tell them the code. They can join from anywhere." : "Invite friends. Send this code to your friends. Anyone who has it can join.";
            std::string code;
            for (const char c : menu_.invite_code) add_words(code, c == '-' ? std::string_view("then") : std::string_view(&c, 1), ", ");
            add_words(out, code);
        } else if (joining_) {
            out = online ? "Type the code your friend sent, or paste it. It has six letters. You can paste a link too." : "Type the code your friend sent, or paste it.";
            if (!code_.empty()) add_words(out, "So far: " + spelled(code_));
        } else {
            if (!aloud_.page) out = "Play with friends.";
            if (menu_.opening) add_words(out, "Opening your lobby. Only a few seconds.");
            else if (online) add_words(out, "Open a lobby and you get a link to send to your friends. They can join from anywhere. Bots fill any empty places.");
            else add_words(out, "Open a lobby and you get a code to send to your friends. Bots fill any empty places.");
        }
        if (!online) add_words(out, kNetwork);
        return out;
    }
    if (!aloud_.page) out = screen_name(screen_);
    switch (screen_) {
        case Screen::kMain:
            if (menu_.joining) return menu_.online ? "Joining a friend. Looking for their lobby." : "Joining a friend. Waiting for their computer.";
            if (menu_.opening) return "Opening a lobby. Only a few seconds.";
            if (menu_.finding) return "Finding a match. Usually under a minute.";
            break;
        case Screen::kPlay:
            add_words(out, friends_only_ ? "Pick the map. Your friends join your lobby." : "Pick one or more maps, or play on any map. You join the first match that opens.");
            if (menu_.account.ours()) add_words(out, words_about_kind()), add_words(out, words_about_online());
            break;
        case Screen::kLobby: return words_for_lobby();
        case Screen::kAccount: return words_for_account();
        case Screen::kLoadout: add_words(out, words_for_loadout()); break;
        case Screen::kHunters: add_words(out, "All Hunters play the same. Teammates can pick the same one."); break;
        case Screen::kSettings: add_words(out, page_name(page_)); break;
        case Screen::kPause:
            add_words(out, "The match keeps going without you.");
            if (hud_) add_words(out, spoken_time(hud_->seconds_left) + " left");
            break;
        case Screen::kRewards: add_words(out, words_for_rewards()); break;
        case Screen::kBarrel: add_words(out, box_.asked >= 0 ? "One moment" : box_.hunter >= 0 ? "A new Hunter is in it. Pop it to see who it is" : "Three smaller barrels are in it. Pop them, and keep one of the skins"); break;
        case Screen::kYear: add_words(out, words_about_year()); break;
        case Screen::kInventory: add_words(out, words_for_inventory()); break;
        case Screen::kMatch: return hud_ ? words_for_stage(*hud_) : "";
        default: break;
    }
    return out;
}

std::string Interface::words_for_lobby() const {
    std::string out = std::string("Lobby. ") + map_name(menu_.map);
    if (menu_.account.ours()) add_words(out, menu_.official ? "An official match" : "Just for fun");
    add_words(out, std::to_string(menu_.team_size) + " v " + std::to_string(menu_.team_size) + ", first to " + std::to_string(menu_.rounds_to_win) + " rounds");
    const bool hunters = menu_.your_team == Team::kHunters;
    add_words(out, hunters ? "You are with the Hunters. Your team hunts first" : "You are with the Props. Your team hides first");
    const auto names = [&](const std::vector<MenuPlayer>& team, std::string_view title) {
        std::string list;
        for (const MenuPlayer& m : team)
            if (!m.you) add_words(list, m.name + (m.ready ? "" : ", not ready"), "; ");
        if (!list.empty()) add_words(out, std::string(title) + ": " + list);
    };
    names(hunters ? menu_.hunters : menu_.props, "With you");
    names(hunters ? menu_.props : menu_.hunters, "Other team");
    add_words(out, menu_.starts_in >= 0 ? "Starting in " + spoken_time(menu_.starts_in) : "Waiting for players");
    return out;
}

std::string Interface::words_for_replay(const HudState& hud) const {
    const HudReplay& r = hud.replay;
    bool hunter_you = false, prop_you = false;
    const std::string hunter = player_name(hud, r.hunter, hunter_you), prop = player_name(hud, r.prop, prop_you);
    return (r.last_catch ? "Last catch. " + hunter + " found " + (prop_you ? "you" : prop) : "Replay. How " + hunter + " found you") + " as " + form_with_article(r.form);
}

std::string Interface::words_for_stage(const HudState& hud) const {
    if (hud.replay.on) return words_for_replay(hud);
    const bool hunters = hud.team == Team::kHunters;
    const std::string left = spoken_time(hud.seconds_left);
    const std::string wins = "Your team " + std::to_string(hud.my_wins) + ", other team " + std::to_string(hud.their_wins);
    std::string out;
    bool you = false;
    switch (hud.stage) {
        case Stage::kWaiting: return "Get ready";
        case Stage::kHiding:
            out = "Round " + std::to_string(hud.round) + ". " + hud.map_name;
            if (hunters) return add_words(out, "You are a Hunter. Props are hiding. No peeking. You go in when the clock runs out, in " + left + ". Last chance to switch your weapon"), out;
            add_words(out, "You are a Prop. Hide, you have " + left);
            if (!hud.prop.choosing) break;
            add_words(out, "What will you be?");
            for (size_t i = 0; i < hud.prop.offered.size(); ++i) {
                const int form = hud.prop.offered[i];
                if (form < 0 || form >= int(form_table().size())) continue;
                const Form& f = form_table()[size_t(form)];
                add_words(out, std::to_string(i + 1) + ", " + form_name(form) + (form == hud.prop.form ? ", chosen" : "") + ", " + tier_name(f.tier) + ", " + std::to_string(f.health) + " health, " + tier_speed_name(f.tier));
            }
            break;
        case Stage::kHunt:
        case Stage::kFrenzy:
            if (!hunters && !hud.alive) {
                out = "You got popped. " + player_name(hud, hud.popped.by, you) + " found you as " + form_with_article(hud.popped.form);
                add_words(out, "Hidden for " + spoken_time(std::floor(hud.popped.seconds_hidden)));
                return add_words(out, count_of(hud.popped.decoys_shot, "decoy", "decoys") + " shot, " + count_of(hud.popped.shots_missed, "bullet", "bullets") + " dodged"), out;
            }
            out = hud.stage == Stage::kFrenzy ? "Final Frenzy" : "The hunt is on";
            if (hud.stage == Stage::kFrenzy) add_words(out, hunters ? "You run faster. You reload faster" : "Hunters are faster now");
            add_words(out, left + " left");
            if (hud.props_total > 0) add_words(out, std::to_string(hud.props_hiding) + " hiding");
            if (!hunters) add_words(out, std::string("You are ") + form_with_article(hud.prop.form) + ", " + std::to_string(std::max(hud.prop.health, 0)) + " health");
            break;
        case Stage::kRoundOver: {
            const HudRoundEnd& end = hud.round_end;
            const bool found = end.winner == Team::kHunters;
            if (!aloud_.headline) out = found ? "Hunters win. Every Prop found with " + spoken_time(end.seconds_to_spare) + " left" : "Props win. " + count_of(hud.props_hiding, "Prop was", "Props were") + " never found";
            if (hud.results_age < 0) break;
            add_words(out, wins);
            if (!end.last_prop.empty()) {
                const std::string prop = player_name(hud, end.last_prop, you);
                add_words(out, "Last one standing: " + prop + (end.last_form >= 0 ? std::string(", as ") + form_with_article(end.last_form) : ""));
                const std::string hunter = player_name(hud, end.found_by, you);
                add_words(out, end.found_by.empty() ? "Never found" : "Found by " + (you ? "you" : hunter));
            }
            add_words(out, std::string("Swap sides. You ") + (hunters ? "hide" : "hunt") + " next, in " + left);
            break;
        }
        case Stage::kMatchOver:
            if (pay_) return words_for_pay();
            if (!aloud_.headline) out = hud.won_match ? "You win!" : "Good game", add_words(out, wins);
            if (hud.results_age >= 0) add_words(out, pays() ? "Next: your XP" : "Just for fun, so nothing was earned");
            break;
    }
    return out;
}

std::string Interface::words_for_pay() const {
    const MatchPay& pay = progress.match;
    std::string out = grouped(pay.total) + " XP";
    if (!pay.reached.empty()) add_words(out, "You reached level " + std::to_string(pay.reached.back()));
    for (const PayCard& card : pay_cards()) {
        std::string list;
        for (const PayLine& line : card.lines) add_words(list, line.words + ", " + (line.xp < 0 ? "minus " : "") + grouped(std::abs(line.xp)), "; ");
        add_words(out, std::string(card.title) + ": " + (list.empty() ? "nothing this time" : list));
    }
    for (const News& n : news_of_match()) add_words(out, n.poster >= 0 ? "Wanted poster, " + n.name + ": " + n.what : n.hunter && n.who < 0 ? "A new Hunter waits in a barrel" : n.hunter || n.what == "New badge" ? n.what + ": " + n.name : n.name + ", now " + n.what.substr(4));
    if (progress.level >= kTopLevel) add_words(out, "The badge of the year is yours to take");
    if (progress.waiting()) add_words(out, count_of(progress.waiting(), "barrel waits", "barrels wait"));
    return out;
}

std::string Interface::words_for_rewards() const {
    if (rewards_page_ == RewardsPage::kMastery) return "Mastery";
    if (rewards_page_ == RewardsPage::kWanted) return "Wanted posters. A new one comes every day, and a big one every week";
    if (rewards_page_ == RewardsPage::kWall) return "Badges. You have " + std::to_string(std::count_if(progress.badge_days.begin(), progress.badge_days.end(), [](int day) { return day > 0; })) + " of " + std::to_string(kBadges) + ". Choose up to three for your name card";
    std::string out = "Level " + std::to_string(progress.level);
    if (progress.level < kTopLevel) add_words(out, grouped(xp_to_next(progress.level) - progress.xp) + " XP to level " + std::to_string(progress.level + 1));
    const int left = progress.doubled_left(menu_.today);
    add_words(out, left ? "Your next " + grouped(left) + " XP this week count double" : "XP count double again on Monday");
    if (progress.level >= kTopLevel) add_words(out, "The badge of the year is yours to take");
    if (progress.waiting()) add_words(out, count_of(progress.waiting(), "barrel waits", "barrels wait"));
    return out;
}

// What changes on a menu by itself.
void Interface::read_menu_news() {
    Aloud& a = aloud_;
    const bool fresh = a.open == 0;
    const int party = int(menu_.party.size());
    if (!fresh && screen_ == Screen::kMain && party != a.party) speak("Your party: " + place_of(party - 1, menu_.party_limit));
    a.party = party;
    if (screen_ != Screen::kLobby) return;

    int ready = 0, total = 0;
    for (const auto* team : {&menu_.hunters, &menu_.props})
        for (const MenuPlayer& m : *team) ready += m.ready, ++total;
    // Several players often get ready together.
    const int now = ready * 100 + total;
    if (fresh) a.ready = now;
    a.ready_steady = now == a.ready ? 0 : a.ready_steady + ui_.seconds();
    if (a.ready_steady > 1) a.ready = now, speak(std::to_string(ready) + " of " + std::to_string(total) + " are ready");

    const int left = menu_.starts_in < 0 ? -1 : int(std::ceil(menu_.starts_in));
    if (!fresh && left != a.countdown) {
        if (left < 0) speak("Waiting for players");
        else if (a.countdown < 0) speak("Starting in " + spoken_time(float(left)));
        else if (left == 10 || (left > 0 && left <= 3)) speak(left == 10 ? spoken_time(10) : std::to_string(left), left <= 3);
    }
    a.countdown = left;
    if (!fresh && menu_.your_team != a.team) speak(menu_.your_team == Team::kHunters ? "You are with the Hunters now" : "You are with the Props now", true);
    a.team = menu_.your_team;
}

void Interface::read_match_news(const HudState& hud) {
    Aloud& a = aloud_;
    const HudProp& me = hud.prop;
    const HudHunter& h = hud.hunter;
    const bool fresh = a.open == 0, prop = hud.team == Team::kProps && hud.alive;
    const float dt = ui_.seconds();

    // How somebody was caught. It has the screen for itself, and one key.
    if (hud.replay.on) {
        if (!a.replay && !fresh) speak(words_for_replay(hud));
        if (!a.replay) a.replay = a.hints = true;
        return;
    }
    a.replay = false;

    // Holding the scores open reads them. Letting go stops it.
    a.scores_open = scores_ && in_play(hud.stage) ? a.scores_open + dt : 0;
    if (a.scores_open > 0.25f && !a.scores) read_scores(hud, false), a.scores = true;
    if (a.scores_open == 0 && a.scores) speak("", true), a.scores = false;

    if (hud.reconnecting && !a.reconnecting) speak("Finding the server again");
    a.reconnecting = hud.reconnecting;

    // Who found whom.
    if (!fresh)
        for (const HudFeedRow& f : hud.feed) {  // The newest comes first, and the others only got older.
            if (std::any_of(a.feed.begin(), a.feed.end(), [&](const HudFeedRow& o) { return o.what == f.what && o.hunter == f.hunter && o.prop == f.prop && o.age <= f.age; })) break;
            if (f.what == HudFeedRow::What::kHitProp) continue;
            bool you = false;
            const std::string hunter = player_name(hud, f.hunter, you), found = player_name(hud, f.prop, you);
            if (f.what == HudFeedRow::What::kPoppedDecoy) speak(hunter + " shot a decoy");
            else if (!you) speak(hunter + " found " + found + (f.form >= 0 ? std::string(", ") + form_with_article(f.form) : "") + ". " + std::to_string(hud.props_hiding) + " hiding");
        }
    a.feed = hud.feed;

    // The clock.
    const int left = int(std::ceil(hud.seconds_left));
    if (!fresh && in_play(hud.stage) && left != a.seconds)
        for (const int mark : {60, 30, 10})
            if (left == mark && a.seconds > mark) speak(spoken_time(float(mark)) + " left");
    a.seconds = left;

    if (hud.team == Team::kProps && !hud.alive) {
        if (!hud.watching.empty() && hud.watching != a.watching) speak("Watching " + hud.watching, !fresh);
        a.watching = hud.watching;
    }
    if (prop && in_play(hud.stage)) {
        if (!fresh) {
            if (me.form != a.form) {
                std::string words = form_name(me.form) + std::string(", ") + std::to_string(std::max(me.health, 0)) + " health";
                if (!me.choosing && me.form_changes != a.changes) add_words(words, count_of(me.form_changes, "change", "changes") + " left");
                speak(words, true);
                a.health = a.health_said = me.health;
            }
            if (me.locked != a.locked) speak(me.locked ? "Locked" : "Unlocked", true);
            if (me.room_denied && !a.denied) speak("No room to change here", true);
            if (me.hunters_dazzled > a.dazzled) speak(me.hunters_dazzled == 1 ? "A Hunter is dazzled. Run!" : "Hunters are dazzled. Run!", true);
            if (me.decoys < a.decoys) speak(count_of(me.decoys, "decoy", "decoys") + " left");
            if (me.flashes < a.flashes) speak(count_of(me.flashes, "flash", "flashes") + " left");
            const bool soon = me.whistle_in > 0 && me.whistle_in <= 5 && !me.whistling;
            if (soon && !a.whistle_soon) speak("You whistle in " + spoken_time(me.whistle_in));
            a.whistle_soon = soon;
            // Shots come in bursts. One number after the last of them is enough.
            a.health_steady = me.health == a.health ? a.health_steady + dt : 0;
            if (me.health < a.health_said && a.health_steady > 0.35f) speak("Hit. " + std::to_string(std::max(me.health, 0)) + " health left", true), a.health_said = me.health;
        } else {
            a.health_said = me.health, a.whistle_soon = false;
        }
        a.health = me.health;
        a.form = me.form, a.locked = me.locked, a.denied = me.room_denied, a.dazzled = me.hunters_dazzled;
        a.decoys = me.decoys, a.flashes = me.flashes, a.changes = me.form_changes;
    }
    if (hud.team == Team::kHunters && in_play(hud.stage) && !h.waiting_to_start) {
        const HudWeapon& held = h.slots[size_t(std::clamp(h.held, 0, 2))];
        const std::string weapon = held.weapon >= 0 ? weapon_table()[size_t(held.weapon)].name : "";
        const bool low = held.magazine > 0 && held.loaded * 10 <= held.magazine * 3 && !h.reloading;
        if (!fresh && h.held != a.held) speak(weapon + (held.magazine > 0 ? ", " + count_of(held.loaded, "round", "rounds") : ""), true);
        else if (!fresh && low && !a.low) speak("Reload. " + count_of(held.loaded, "round", "rounds") + " left");
        if (h.inspecting && !a.inspecting) {
            const int finish = find_finish(held.finish);
            speak(finish >= 0 ? finish_table()[size_t(finish)].name + std::string(", ") + weapon + ", " + condition_name(held.wear) : weapon, true);
        }
        if (!fresh && h.held == a.held && h.full_auto != a.full_auto) speak(h.full_auto ? "Full auto" : "Single shots", true);
        a.full_auto = h.full_auto;
        a.held = h.held, a.low = low, a.inspecting = h.inspecting;
    }
}

// Everybody's row, your team first. Each is a line of its own.
void Interface::read_scores(const HudState& hud, bool whole_match) {
    if (!whole_match) {
        std::string first = "Scores. Round " + std::to_string(hud.round) + ", first to " + std::to_string(hud.wins_needed);
        add_words(first, "Your team " + std::to_string(hud.my_wins) + ", other team " + std::to_string(hud.their_wins));
        add_words(first, spoken_time(hud.seconds_left) + " left, " + std::to_string(hud.props_hiding) + " hiding");
        speak(first, true);
    } else {
        for (const Honour& honour : honours(hud))
            if (honour.player) speak(honour.what + std::string(": ") + (honour.player->you ? "You" : honour.player->name) + ". " + honour.did);
    }
    const Team other = hud.team == Team::kHunters ? Team::kProps : Team::kHunters;
    for (const Team team : {hud.team, other}) {
        speak(whole_match ? team == hud.team ? "Your team" : "Other team" : team == Team::kHunters ? "Hunters" : "Props");
        for (const HudPlayer& m : hud.players) {
            if (m.team != team) continue;
            std::string row = m.you ? "You" : m.name;
            const std::string hid = spoken_time(float(m.seconds_survived));
            if (whole_match) row += ", found " + std::to_string(m.pops) + ", hidden " + hid + ", fooled " + std::to_string(m.decoys_popped);
            else if (team == Team::kHunters) row += ", found " + std::to_string(m.pops) + ", fooled " + std::to_string(m.decoys_popped);
            else row += (m.alive ? "" : ", popped") + std::string(", hid for ") + hid + ", baited " + std::to_string(m.shots_baited);
            if (!m.connected) row += ", lost connection";
            if (m.muted) row += ", muted";
            speak(row);
        }
    }
}

}  // namespace ph
