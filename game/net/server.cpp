#include "net/server.h"

#include <algorithm>

#include "sim/map_file.h"

namespace ph {
namespace {

// Each message of talk holds 20 ms. Clocks differ a little, and some arrive in a bunch.
constexpr float kTalksPerStep = 55.f / kStepsPerSecond;
constexpr float kMostTalksAtOnce = 25;
constexpr Tick kTalkShows = kStepsPerSecond / 4;  // How long the mark beside a name stays after the last one.

constexpr int kMostSaid = 40;                     // By one player, about everybody together.

constexpr Tick kPieceEvery = 3;                   // Steps. That is 20 KB a second, and a whole replay in little more than one.

const char* const kBotNames[] = {"Clementine", "Buck", "Juniper", "Silas", "Marigold", "Hank", "Opal", "Wyatt", "Hazel", "Otis", "Dolly", "Amos"};

}  // namespace

Server::Server(ServerLink& link, const ServerOptions& options)
    : link_(link), options_(options), match_(options.map, options.rules, uint32_t(options.seed ^ options.seed >> 32)), random_state_(options.seed * 0x9E3779B97F4A7C15ull + 1) {
    sight_ = std::make_shared<const Sight>(match_.map());
    if (options.bots) paths_ = paths_around(match_.map());
}

uint64_t Server::random_bits() {
    uint64_t z = random_state_ += 0x9E3779B97F4A7C15ull;
    z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ z >> 27) * 0x94D049BB133111EBull;
    return z ^ z >> 31;
}

int Server::people() const {
    int n = 0;
    for (const Seat& s : seats_) n += s.person && s.here;
    return n;
}

int Server::seat_of(PeerId peer) const {
    for (int i = 0; i < kMaxPlayers; ++i)
        if (seats_[size_t(i)].here && seats_[size_t(i)].peer == peer) return i;
    return -1;
}

void Server::step() {
    std::erase_if(leaving_, [&](const auto& l) { return match_.now() >= l.second && (link_.drop(l.first), true); });
    happenings_.clear();
    link_.receive(happenings_);
    for (const ServerLink::Happening& h : happenings_) {
        if (h.kind == ServerLink::Happening::Kind::kMessage) read(h.peer, h.bytes);
        if (h.kind == ServerLink::Happening::Kind::kLeft) leave(seat_of(h.peer));
    }
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        s.talk_left = min(s.talk_left + kTalksPerStep, kMostTalksAtOnce);
        Player& p = match_.players()[size_t(i)];
        if (p.talking && match_.now() - s.talked_at > kTalkShows) p.talking = false;
    }
    // Places are kept for a while, but not in the lobby, where nobody has anything to lose.
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        if (!s.person || s.here) continue;
        const Stage stage = match_.round().stage;
        const bool idle = stage == Stage::kWaiting || stage == Stage::kMatchOver;
        if (!idle && match_.now() - s.left_at < Tick(ticks(options_.keep_place_seconds))) continue;
        match_.remove_player(i);
        s = {};
    }
    keep_bots();

    for (int i = 0; i < kMaxPlayers; ++i) match_.players()[size_t(i)].look = outfits_[size_t(i)].prop;
    std::array<Input, kMaxPlayers> inputs;
    for (int i = 0; i < kMaxPlayers; ++i) inputs[size_t(i)] = input_for(i);
    match_.step(inputs);
    recorder_.watch(match_, inputs);
    deeds_.watch(match_, inputs, people());
    watch_forms();
    give_out_replays();
    give_out_deeds();
    for (int i = 0; i < kMaxPlayers; ++i)
        if (seats_[size_t(i)].here) send_to(i);
    link_.flush();
}

void Server::close() {
    for (const Seat& s : seats_)
        if (s.here) link_.send(s.peer, write_refused(Refusal::kClosing), Delivery::kInOrder);
    link_.flush();
}

void Server::keep_bots() {
    if (!options_.bots) return;
    if (people() == 0) return;
    while (true) {
        const int i = match_.add_player("", true);
        if (i < 0) break;
        // A name nobody here has yet.
        std::string name;
        do name = kBotNames[bots_made_++ % int(std::size(kBotNames))];
        while (std::any_of(match_.players().begin(), match_.players().end(), [&](const Player& p) { return p.present && p.name == name; }));
        match_.players()[size_t(i)].name = name;
        outfits_[size_t(i)] = {};
        bots_[size_t(i)] = std::make_unique<Bot>(paths_, uint32_t(random_bits()), options_.bot_skill);
    }
}

Input Server::input_for(int player) {
    const Player& p = match_.players()[size_t(player)];
    if (!p.present) return {};
    if (Input told; p.bot && director_ && director_(match_, player, told)) return told;
    if (p.bot) return bots_[size_t(player)] ? bots_[size_t(player)]->think(match_, player) : Input{};
    Seat& s = seats_[size_t(player)];
    if (!s.here) {
        // Stand still, looking the same way.
        Input still = s.last;
        still.buttons = 0;
        still.right = still.forward = 0;
        still.choice = 0;
        still.seen = 0;
        return still;
    }
    const Tick due = match_.now() + 1;
    // One input for each step, whatever arrives, so nobody can move faster by sending more.
    if (s.input_tick[due % 64] == due) s.last = s.inputs[due % 64];
    else s.last.seen += 256;  // Late or lost: carry on as before.
    return s.last;
}

void Server::read(PeerId peer, const Bytes& bytes) {
    if (bytes.empty() || bytes.size() > 1200) return;
    BitReader in(bytes);
    const FromPlayer kind = kind_from_player(in);
    const int player = seat_of(peer);
    if (kind == FromPlayer::kHello) {
        Hello hello;
        if (player >= 0 || !read_hello(in, hello)) return;
        if (hello.protocol != kProtocol) {
            link_.send(peer, write_refused(Refusal::kOtherVersion), Delivery::kInOrder);
            return;
        }
        welcome(peer, hello);
        return;
    }
    if (player < 0) return;
    Seat& s = seats_[size_t(player)];
    if (kind == FromPlayer::kGoodbye) {
        match_.remove_player(player);
        s = {};
        link_.drop(peer);
    } else if (kind == FromPlayer::kInputs) {
        InputPacket packet;
        if (!read_inputs(in, packet)) return;
        const Tick now = match_.now();
        if (packet.has_view > s.has_view && packet.has_view <= now) s.has_view = packet.has_view;
        for (size_t i = 0; i < packet.inputs.size(); ++i) {
            const Tick tick = packet.newest - Tick(i);
            if (tick <= now || tick > now + 60 || s.input_tick[tick % 64] == tick) continue;
            s.inputs[tick % 64] = packet.inputs[i];
            s.input_tick[tick % 64] = tick;
        }
        // Also measured when it came too late, so the player's machine learns to run further ahead.
        if (int32_t(packet.newest - s.newest_input) > 0 && packet.newest <= now + 600) s.newest_input = packet.newest;
    } else if (kind == FromPlayer::kWish) {
        Wish wish;
        if (!read_wish(in, wish)) return;
        Player& p = match_.players()[size_t(player)];
        p.ready = wish.ready;
        p.wants_rematch = wish.rematch && match_.round().stage == Stage::kMatchOver;
        s.asked = wish.outfit;
        if (!s.account) s.honours = wish.honours;
        wear(player);
        if (allowed(wish.loadout) && !(wish.loadout == p.loadout)) {
            p.loadout = wish.loadout;
            // Hunters may still change their mind while they wait.
            if (p.actor.alive && p.actor.team == Team::kHunters && match_.round().stage == Stage::kHiding) give_weapons(p.actor, p.loadout);
        }
        if (wish.side >= 0) match_.set_side(player, wish.side);
    } else if (kind == FromPlayer::kTalk) {
        Talk talk;
        if (read_talk(in, talk)) pass_on(player, talk);
    } else if (kind == FromPlayer::kSay) {
        Say say;
        if (read_say(in, say)) listen(player, say);
    }
}

// --- People with an account ---

void Server::expect(uint64_t account, Guest guest) {
    guests_[account] = std::move(guest);
    for (int i = 0; i < kMaxPlayers; ++i) {
        if (seats_[size_t(i)].account != account || !account) continue;
        match_.players()[size_t(i)].name = clean_name(guests_[account].name);
        seats_[size_t(i)].honours = guests_[account].honours;
        wear(i);
    }
}

void Server::throw_out(uint64_t account, Refusal why) {
    if (!account) return;
    guests_.erase(account);
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        if (s.account != account) continue;
        if (s.here) {
            link_.send(s.peer, write_refused(why), Delivery::kInOrder);
            leaving_.push_back({s.peer, match_.now() + kStepsPerSecond});  // Once they have heard why.
        }
        match_.remove_player(i);
        s = {};
    }
}

// Puts on what they asked for, as far as it is theirs.
void Server::wear(int player) {
    const Seat& s = seats_[size_t(player)];
    Outfit outfit = s.asked;
    if (s.account) {
        const auto guest = guests_.find(s.account);
        if (guest != guests_.end() && guest->second.dress) guest->second.dress(outfit);
        else outfit = {};
    }
    outfits_[size_t(player)] = std::move(outfit);
}

void Server::listen(int player, const Say& say) {
    Seat& s = seats_[size_t(player)];
    const Seat& other = seats_[say.about];
    if (!s.account || !other.account || say.about == player || ++s.says > kMostSaid) return;
    const Score& score = match_.players()[say.about].score;
    const Stage stage = match_.round().stage;
    const bool going_on = stage == Stage::kHiding || stage == Stage::kHunt || stage == Stage::kFrenzy;  // Otherwise it is in the sums already.
    const DeedWatcher::Aim aim = going_on ? deeds_.aim(say.about) : DeedWatcher::Aim{};
    const auto fact = [](const char* name, int value) { return std::string(" ") + name + "=" + std::to_string(value); };
    said_.push_back({s.account, other.account, say.what, match_count_,
                     "round=" + std::to_string(match_.round().round) + fact("catches", score.pops) + fact("hits", other.hits + aim.hits) + fact("shots", other.shots + aim.shots) +
                         fact("decoys", score.decoys_popped) + fact("survived", score.rounds_survived) + fact("hidden", score.ticks_survived / kStepsPerSecond)});
}

void Server::watch_forms() {
    const Stage stage = match_.round().stage;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        const Actor& a = match_.players()[size_t(i)].actor;
        if (stage == Stage::kHiding) s.forms.clear();
        else if ((stage == Stage::kHunt || stage == Stage::kFrenzy) && s.account && a.alive && a.team == Team::kProps && a.form >= 0) ++s.forms[a.form];
    }
}

// Only to their own team, in the lobby as well.
void Server::pass_on(int player, Talk& talk) {
    Seat& s = seats_[size_t(player)];
    if (s.talk_left < 1) return;
    s.talk_left -= 1;
    if (const auto guest = guests_.find(s.account); guest != guests_.end() && guest->second.silent) return;
    s.talked_at = match_.now();
    std::array<Player, kMaxPlayers>& players = match_.players();
    players[size_t(player)].talking = true;
    talk.player = uint8_t(player);
    Bytes bytes;
    for (int i = 0; i < kMaxPlayers; ++i) {
        if (i == player || !seats_[size_t(i)].here || players[size_t(i)].side != players[size_t(player)].side) continue;
        if (bytes.empty()) bytes = write_talk_from(talk);
        link_.send(seats_[size_t(i)].peer, bytes, Delivery::kNewest);
    }
}

void Server::welcome(PeerId peer, const Hello& hello) {
    int player = -1;
    bool fresh = false;
    const uint64_t account = link_.account(peer);
    const auto guest = guests_.find(account);
    if (account && guest == guests_.end()) {
        link_.send(peer, write_refused(Refusal::kElsewhere), Delivery::kInOrder);
        return;
    }
    // Someone coming back to the place that was kept for them. An account has one place, whatever their game remembers.
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Seat& s = seats_[size_t(i)];
        if (s.person && s.account == account && (account || (hello.token && s.token == hello.token))) player = i;
    }
    if (player >= 0) {
        Seat& s = seats_[size_t(player)];
        if (s.here) link_.drop(s.peer);
        s.inputs = {};
        s.input_tick = {};
        s.has_view = 0;
        s.last_roster.clear();
        s.told_kits = {};
    } else {
        const std::string name = clean_name(guest != guests_.end() ? guest->second.name : hello.name);
        player = match_.add_player(name);
        if (player < 0) {
            // A bot gives up its place, on the side with fewer people.
            int on_side[2] = {0, 0};
            for (const Player& p : match_.players())
                if (p.present && !p.bot) ++on_side[p.side];
            const int side = on_side[1] < on_side[0] ? 1 : 0;
            int bot = -1;
            for (int i = 0; i < kMaxPlayers; ++i) {
                const Player& p = match_.players()[size_t(i)];
                if (p.present && p.bot && (bot < 0 || p.side == side)) bot = i;
            }
            if (bot >= 0) {
                match_.remove_player(bot);
                bots_[size_t(bot)].reset();
                player = match_.add_player(name);
            }
        }
        if (player < 0) {
            link_.send(peer, write_refused(Refusal::kFull), Delivery::kInOrder);
            return;
        }
        fresh = true;
        seats_[size_t(player)] = {};
        seats_[size_t(player)].token = random_bits() | 1;
        deeds_.forget(player);
    }
    Seat& s = seats_[size_t(player)];
    s.person = s.here = true;
    s.peer = peer;
    s.account = account;
    s.newest_input = match_.now();
    s.honours = guest != guests_.end() ? guest->second.honours : hello.honours;
    s.asked = hello.outfit;
    s.knowledge = std::make_unique<Knowledge>(sight_, uint32_t(random_bits()));
    Player& p = match_.players()[size_t(player)];
    p.connected = true;
    wear(player);
    if (allowed(hello.loadout)) p.loadout = hello.loadout;
    if (fresh && p.actor.alive && p.actor.team == Team::kHunters) give_weapons(p.actor, p.loadout);
    link_.send(peer, write_welcome({uint8_t(player), s.token, match_.map().id, fingerprint(match_.map()), match_.rules()}), Delivery::kInOrder);
}

void Server::leave(int player) {
    if (player < 0) return;
    Seat& s = seats_[size_t(player)];
    s.here = false;
    s.left_at = match_.now();
    match_.players()[size_t(player)].connected = false;
    match_.players()[size_t(player)].ready = false;
    match_.players()[size_t(player)].talking = false;
}

Roster Server::roster_for(int viewer) const {
    Roster roster;
    const std::array<Player, kMaxPlayers>& players = match_.players();
    const Team mine = players[size_t(viewer)].actor.team;
    const Stage stage = match_.round().stage;
    const bool playing = stage == Stage::kHiding || stage == Stage::kHunt || stage == Stage::kFrenzy;
    for (int i = 0; i < kMaxPlayers; ++i) {
        const Player& p = players[size_t(i)];
        RosterRow& r = roster[size_t(i)];
        if (!p.present) continue;
        r.present = true;
        r.bot = p.bot;
        r.connected = p.connected;
        r.alive = p.actor.alive;
        r.ready = p.ready;
        r.rematch = p.wants_rematch;
        r.talking = p.talking && p.side == players[size_t(viewer)].side;
        r.name = p.name;
        r.side = p.side;
        r.colour = p.colour;
        const Seat& s = seats_[size_t(i)];
        r.honours = s.honours;
        r.known = s.account != 0;
        r.ping_ms = uint16_t(s.here ? clamp(float(link_.ping_ms(s.peer) + 5) / 10, 0, 999) * 10 : 0);
        r.pops = uint16_t(p.score.pops);
        r.prop_hits = uint16_t(p.score.prop_hits);
        r.decoys_popped = uint16_t(p.score.decoys_popped);
        r.rounds_survived = uint16_t(p.score.rounds_survived);
        r.seconds_survived = uint16_t(p.score.ticks_survived / kStepsPerSecond);
        // Watching this climb would tell a Hunter that a shot had passed close to someone.
        r.shots_baited = uint16_t(playing && mine == Team::kHunters && p.actor.team == Team::kProps ? 0 : p.score.shots_baited);
    }
    return roster;
}

void Server::send_to(int player) {
    Seat& s = seats_[size_t(player)];
    const Tick now = match_.now();

    if (now % 6 == Tick(player) % 6 || s.last_roster.empty()) {
        Bytes roster = write_roster(roster_for(player));
        if (roster != s.last_roster) {
            link_.send(s.peer, roster, Delivery::kInOrder);
            s.last_roster = std::move(roster);
        }
        for (size_t i = 0; i < outfits_.size(); ++i) {
            Kit kit{outfits_[i], match_.players()[i].loadout};
            if (kit == s.told_kits[i]) continue;
            link_.send(s.peer, write_kit(int(i), kit), Delivery::kInOrder);
            s.told_kits[i] = std::move(kit);
        }
    }
    std::vector<Event> events;
    s.knowledge->listen(match_, player, events);
    // Forty at most fit in one network packet.
    for (size_t from = 0; from < events.size(); from += 40)
        link_.send(s.peer, write_events(now, {events.begin() + long(from), events.begin() + long(std::min(events.size(), from + 40))}), Delivery::kInOrder);

    static const View kNothing;
    const View& kept = s.views[s.has_view % kViewsKept];
    const bool known = s.has_view && kept.tick == s.has_view && now - s.has_view < kViewsKept;
    const View& base = known ? kept : kNothing;
    View view;
    s.knowledge->look(match_, player, base, kNewObjects, view);
    UpdateHead head;
    head.tick = now;
    head.base = known ? base.tick : 0;
    head.lead = int8_t(clamp(float(int32_t(s.newest_input - now)), -100, 100));
    link_.send(s.peer, write_update(head, view, base), Delivery::kNewest);
    s.views[now % kViewsKept] = std::move(view);
}

// Every living Prop is in a replay. Those who have popped know where their team is, and may see at once how they were
// caught. A Hunter only learns it when there is nobody left to find.
void Server::give_out_replays() {
    const Stage stage = match_.round().stage;
    const bool over = stage == Stage::kRoundOver || stage == Stage::kMatchOver, hunting = stage == Stage::kHunt || stage == Stage::kFrenzy;
    const std::shared_ptr<const Recorder::Take> last = match_.rules().last_catch_seconds > 0 ? recorder_.last() : nullptr;
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        if (!hunting && !(s.parcel && s.parcel->last_catch && over)) s.parcel.reset();
        if (!over) s.had_last_catch = false;
        if (!s.here) {
            s.parcel.reset();
            s.had_last_catch = false;
            continue;
        }
        if (over && last && !s.had_last_catch) s.parcel = {last, true}, s.had_last_catch = true;
        // Whoever was caught last sees it together with everyone else.
        for (const auto& take : recorder_.fresh())
            if (hunting && take->replay.prop == i && match_.living_props() > 0) s.parcel = {take, false};
        if (s.parcel && match_.now() % kPieceEvery == Tick(i) % kPieceEvery) send_piece(i);
    }
}

// Everyone hears what they did themselves in the round that is over, also those who come back a little later.
void Server::give_out_deeds() {
    if (deeds_.round_ended()) {
        const int round = match_.round().round;
        if (round <= last_round_) ++match_count_;  // Also after one that everybody left before its end.
        last_round_ = round;
        for (int i = 0; i < kMaxPlayers; ++i) {
            Seat& s = seats_[size_t(i)];
            if (!s.person || !s.account) continue;
            const int side = match_.players()[size_t(i)].side;
            const auto longest = std::max_element(s.forms.begin(), s.forms.end(), [](const auto& a, const auto& b) { return a.second < b.second; });
            earned_.push_back({s.account, match_count_, deeds_.deeds(i), match_.round().wins[size_t(side)], match_.round().wins[size_t(1 - side)],
                               longest == s.forms.end() ? "" : form_table()[size_t(longest->first)].id});
            const DeedWatcher::Aim aim = deeds_.aim(i);
            if (round == 1) s.shots = s.hits = 0;
            s.shots += aim.shots, s.hits += aim.hits;
        }
    }
    for (int i = 0; i < kMaxPlayers; ++i) {
        Seat& s = seats_[size_t(i)];
        if (deeds_.round_ended() && s.person) s.deeds.push_back(deeds_.deeds(i));
        if (!s.here) continue;
        for (const RoundDeeds& d : s.deeds) link_.send(s.peer, write_deeds(d), Delivery::kInOrder);
        s.deeds.clear();
    }
}

void Server::send_piece(int player) {
    Seat& s = seats_[size_t(player)];
    Seat::Parcel& p = *s.parcel;
    if (p.part >= p.take->ready) return;  // It has yet to happen.
    const Bytes& part = p.take->parts[size_t(p.part)];
    const size_t to = std::min(part.size(), p.sent + kReplayPiece);
    link_.send(s.peer, write_replay_piece({p.take->number, uint8_t(p.part), p.last_catch, to == part.size(), {part.begin() + long(p.sent), part.begin() + long(to)}}), Delivery::kInOrder);
    p.sent = to;
    if (to < part.size()) return;
    p.sent = 0;
    if (++p.part == kReplayParts) s.parcel.reset();
}

}  // namespace ph
