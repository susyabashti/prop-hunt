#include "play/session.h"

#include <algorithm>

#include "sim/map_file.h"

namespace ph {
namespace {

constexpr float kSteepest = 88 * kPi / 180;
constexpr double kKeepTrying = 55;      // Seconds. The server keeps the place for 60.

// Replays, in seconds.
constexpr float kSeeItHappen = 1.4f;    // You see yourself pop before you see how it came to that.
constexpr float kHeadline = 2;          // Who won, before the last catch.
constexpr float kWorthTheWait = 2;      // After that the results come up without it.
constexpr float kDarkens = 0.14f, kClears = 0.25f;  // Before and after the picture jumps.
constexpr float kNoSkip = 0.5f;         // Whoever is still firing does not mean to skip.

const char* words_for(Refusal why) {
    switch (why) {
        case Refusal::kFull: return "This match is full.";
        case Refusal::kOtherVersion: return "The host has a different version of the game.";
        case Refusal::kElsewhere: return "You left for another match.";
        case Refusal::kBanned: return "You cannot play on our servers right now.";
        default: return "The host has ended the match.";
    }
}

ServerOptions options_for(const MatchSetup& setup, Map map) {
    ServerOptions o;
    o.map = std::move(map);
    if (o.map.hunt_seconds > 0) o.rules.hunt_seconds = o.map.hunt_seconds;
    o.rules.team_size = std::clamp(setup.team_size, 1, kMaxPlayers / 2);
    o.seed = setup.seed;
    o.bot_skill = setup.bot_skill;
    return o;
}

}  // namespace

Session::Session(const PlayerCard& card, const std::string& content) : card_(card), content_(content) {
    wish_.loadout = card.loadout;
    wish_.outfit = card.outfit;
    wish_.honours = card.honours;
    last_wish_ = wish_;
}
Session::~Session() {
    if (client_ && !hosted_) client_->say_goodbye();
}

std::unique_ptr<Session> Session::practice(const PlayerCard& card, const MatchSetup& setup) {
    std::unique_ptr<Session> s = host(card, setup, nullptr);
    s->wish_.ready = true;
    return s;
}

std::unique_ptr<Session> Session::host(const PlayerCard& card, const MatchSetup& setup, std::unique_ptr<ServerLink> far) {
    std::unique_ptr<Session> s(new Session(card, setup.content));
    MapFile map;
    if (!find_map(setup.content, setup.map, map, s->problem_)) {
        s->state_ = State::kOver;
        return s;
    }
    s->hosted_ = std::make_unique<HostedMatch>(options_for(setup, std::move(map.rules)), std::move(far));
    s->connect_ = [hosted = s->hosted_.get()] { return hosted->join(); };
    s->connect();
    return s;
}

std::unique_ptr<Session> Session::join(const PlayerCard& card, const std::string& content, Connect connect) {
    std::unique_ptr<Session> s(new Session(card, content));
    s->connect_ = std::move(connect);
    s->connect();
    return s;
}

void Session::connect() {
    std::unique_ptr<ClientLink> link = connect_();
    if (!link) {
        state_ = State::kOver;
        problem_ = "There is no network connection.";
        return;
    }
    Hello hello;
    hello.name = card_.name;
    hello.loadout = wish_.loadout;
    hello.outfit = wish_.outfit;
    hello.honours = wish_.honours;
    hello.token = token_;
    client_ = std::make_unique<Client>(std::move(link), hello, content_);
    last_wish_ = {};
    last_wish_.loadout = wish_.loadout;
    last_wish_.outfit = wish_.outfit;
    last_wish_.honours = wish_.honours;
    lives_ = 0;
}

void Session::take_side(int side) {
    if (client_ && client_->state() == Client::State::kPlaying) {
        Wish w = wish_;
        w.side = int8_t(side);
        client_->wish(w);
    }
}

void Session::change_side() {
    if (has_picture()) take_side(client_->roster()[size_t(client_->player())].side ^ 1);
}

bool Session::hunts(int player) const {
    const RosterRow& row = client_->roster()[size_t(player)];
    const bool next_round = hud_.stage == Stage::kRoundOver && results_age_ >= 0;  // Until then the last catch is still to come.
    return row.present && row.side == (client_->round().hunting_side ^ (next_round ? 1 : 0));
}

void Session::set_card(const PlayerCard& card) {
    card_.skins = card.skins;
    card_.loadout = wish_.loadout = card.loadout;
    card_.outfit = wish_.outfit = card.outfit;
    card_.honours = card.honours;
    wish_.honours = card.honours;
}

void Session::mute(int player, bool on) {
    if (player < 0 || player >= kMaxPlayers || player == my_number()) return;
    if (on) muted_[player] = client_->roster()[size_t(player)].name;
    else muted_.erase(player);
}

Input Session::next_input() {
    Input in;
    if (playback_) {
        // You stand still while you watch.
        in.set_look(yaw_, pitch_);
        pressed_ = 0;
        choose_ = 0;
        return in;
    }
    in.set_move(now_.move);
    in.buttons = uint16_t(now_.held | pressed_ | take_over(client_->me(), yaw_, pitch_));
    in.set_look(yaw_, pitch_);
    in.choice = uint8_t(choose_);
    pressed_ = 0;
    choose_ = 0;
    return in;
}

void Session::advance(double seconds, const FrameInput& input) {
    events_.clear();
    heard_.clear();
    if (state_ == State::kOver) return;
    now_ = input;
    pressed_ |= input.pressed;
    if (input.choose) choose_ = input.choose;

    const Actor& before = client_->me();
    if (client_->ready() && before.alive && before.team == Team::kHunters) {
        if (input.next_weapon) choose_ = 1 + (before.slot + (input.next_weapon > 0 ? 1 : kWeaponSlots - 1)) % kWeaponSlots;
        choose_ = min(choose_, kWeaponSlots);
    }
    // Aiming down the sights slows the view by as much as it magnifies it.
    const float slower = camera_.first_person ? camera_.zoom : 1.f;
    if (!playback_) {
        yaw_ = wrap_angle(yaw_ + input.turn.x * slower);
        pitch_ = clamp(pitch_ + input.turn.y * slower, -kSteepest, kSteepest);
    }

    client_->advance(seconds, [this] { return next_input(); });

    const Client::State now = client_->state();
    if (now == Client::State::kRefused) {
        state_ = State::kOver;
        problem_ = words_for(client_->refusal());
        return;
    }
    if (now == Client::State::kLost || (state_ == State::kPlaying && client_->silent_for() > 8)) {
        // Come back to the same place, if there is one.
        away_ += seconds;
        waited_ += seconds;
        hud_.reconnecting = true;
        if (!token_ || away_ > kKeepTrying || client_->gone()) {
            state_ = State::kOver;
            const std::string why = client_->why_lost();
            problem_ = token_ ? "The connection was lost." : why.empty() ? "The host did not answer." : why;
        } else if (waited_ > 2) {
            waited_ = 0;
            connect();
        }
        return;
    }
    if (!client_->ready()) {
        if (token_) away_ += seconds;
        return;
    }
    state_ = State::kPlaying;
    token_ = client_->token();
    away_ = waited_ = 0;

    if (Stage(client_->round().stage) != Stage::kMatchOver) wish_.rematch = false;
    if (!(wish_ == last_wish_)) {
        client_->wish(wish_);
        last_wish_ = wish_;
    }
    if (client_->lives() != lives_) {
        lives_ = client_->lives();
        yaw_ = client_->spawn_yaw();
        pitch_ = 0;
        watching_ = -1;
    }
    events_ = client_->take_events();
    std::erase_if(muted_, [&](const auto& m) {
        const RosterRow& row = client_->roster()[size_t(m.first)];
        return !row.present || row.bot || row.name != m.second;
    });
    heard_ = client_->take_talk();
    std::erase_if(heard_, [&](const Talk& t) { return muted_.contains(t.player); });
    me_ = client_->me_smooth(yaw_, pitch_);
    choose_picture(float(seconds));
    place_camera(float(seconds));
    keeper_.fill({*client_, me_, events_, card_.skins, muted_, watching_, seconds, playback_.get(), dark_, results_age_}, hud_);
}

// Live, or a replay.
void Session::choose_picture(float seconds) {
    const RoundFacts& r = client_->round();
    const Stage stage = client_->stage();
    const double now = client_->server_now();
    const auto since = [&](Tick tick) { return float((now - double(tick)) / kStepsPerSecond); };
    const bool over = stage == Stage::kRoundOver || stage == Stage::kMatchOver;
    const bool caught = !me_.alive && me_.team == Team::kProps && (stage == Stage::kHunt || stage == Stage::kFrenzy);
    const auto cut = [&] { ++cuts_, since_cut_ = 0; };
    since_cut_ += seconds;
    next_ = nullptr;
    browse_ = playback_ ? 0 : int((now_.pressed & kFire) != 0) - int((now_.pressed & kAim) != 0);  // A press that skips a replay is not for anything else.

    if (playback_) {
        playback_->advance(seconds);
        const bool skipped = (now_.pressed & (kFire | kJump)) && playback_->age() > kNoSkip;
        if (skipped || playback_->over() || !(playback_->last_catch() ? over : caught)) playback_.reset(), cut();
    }
    if (!over) had_last_catch_ = client_->rules().last_catch_seconds <= 0, results_age_ = 0;
    float wait = 0;
    if (playback_) {
        wait = playback_->left();
    } else if (over && !had_last_catch_) {
        next_ = client_->last_catch();
        wait = kHeadline - since(r.stage_began);
        // Nobody was caught, it does not arrive, or there is no time left for it.
        if (r.found_by == kNobody || (!next_ && wait < -kWorthTheWait) || (r.stage_ends && -since(r.stage_ends) < kReplayBefore + kReplayAfter + 1)) had_last_catch_ = true, next_ = nullptr;
    } else if (caught && client_->own_catch() != had_) {
        next_ = client_->own_catch();
        if (next_) wait = kSeeItHappen - since(next_->popped);
    }
    if (next_ && wait <= 0) {
        had_ = next_;
        playback_ = std::make_unique<Playback>(std::move(next_), over);
        next_ = nullptr;
        had_last_catch_ = had_last_catch_ || over;
        wait = playback_->left();
        cut();
    }
    if (over) results_age_ = !had_last_catch_ || playback_ ? -1 : r.found_by == kNobody ? since(r.stage_began) : max(results_age_, 0.f) + seconds;
    const bool changes_soon = playback_ || next_;
    dark_ = max(changes_soon ? 1 - wait / kDarkens : 0.f, 1 - since_cut_ / kClears);
    dark_ = saturate(dark_);
}

// Behind a Prop. The camera comes closer at once when a wall is in the way, and goes back gently.
void Session::look_past(const Actor& prop, uint16_t object, float seconds) {
    const bool same = camera_.behind && camera_.object == object;
    const float3 size = prop.form >= 0 ? form_table()[size_t(prop.form)].size : float3(0.6f, 1.7f, 0.6f);
    const Eye eye = prop_eye(prop, client_->solids());
    const float3 body = prop.motion.position + float3(0, size.y * 0.5f, 0), off = eye.at - body;
    const float room = length(float2(off.x, off.z)) / max(0.1f, cos(eye.pitch)), up = off.y + room * eye.direction.y;
    camera_up_ = same ? mix(up, camera_up_, exp(-seconds * 14)) : up;
    camera_room_ = same ? min(room, mix(room, camera_room_, exp(-seconds * 9))) : room;
    // On its way up or down it may still have something behind it that it will clear later.
    const float3 above = body + float3(0, camera_up_, 0);
    camera_room_ = min(camera_room_, clear_way(client_->solids(), above, -eye.direction, room));
    camera_ = {};
    camera_.at = above - eye.direction * camera_room_;
    camera_.yaw = eye.yaw;
    camera_.pitch = eye.pitch;
    camera_.behind = true;
    camera_.object = object;
    camera_.body = body;
}

void Session::place_camera(float seconds) {
    if (playback_) {
        const Eye& eye = playback_->eye();
        const Actor& hunter = playback_->me();
        camera_ = {};
        camera_.at = eye.at;
        camera_.yaw = eye.yaw;
        camera_.pitch = eye.pitch;
        camera_.zoom = mix(1.f, hunter.weapon().aimed_view, hunter.aim);
        camera_.first_person = true;
        return;
    }
    if (me_.alive) {
        if (me_.team == Team::kHunters) {
            const Eye eye = hunter_eye(me_);
            camera_ = {};
            camera_.at = eye.at;
            camera_.yaw = eye.yaw;
            camera_.pitch = eye.pitch;
            camera_.zoom = mix(1.f, me_.weapon().aimed_view, me_.aim);
            camera_.first_person = true;
        } else {
            look_past(me_, 0, seconds);
        }
        return;
    }
    // Popped: follow a teammate who is still hiding. Fire moves on to the next one, and Aim back to the one before.
    const std::vector<SeenMate>& mates = client_->mates();
    const SeenMate* follow = nullptr;
    for (const SeenMate& m : mates)
        if (m.player == watching_) follow = &m;
    if (!mates.empty() && browse_ < 0) {
        const auto before = std::find_if(mates.rbegin(), mates.rend(), [&](const SeenMate& m) { return int(m.player) < watching_; });
        follow = before != mates.rend() ? &*before : &mates.back();
    } else if (!mates.empty() && (!follow || browse_ > 0)) {
        const auto next = std::find_if(mates.begin(), mates.end(), [&](const SeenMate& m) { return int(m.player) > watching_; });
        follow = next != mates.end() ? &*next : &mates.front();
    }
    watching_ = follow ? follow->player : -1;
    const Client::Thing* thing = follow ? client_->thing(follow->object) : nullptr;
    Actor other = me_;
    if (thing) {
        other.form = int16_t(thing->form);
        other.motion.position = thing->pose.position;
        other.turn = thing->pose.turn;
    }
    if (thing || me_.team != Team::kNone) {
        look_past(other, thing ? follow->object : 0, seconds);
        return;
    }
    // In the lobby: over the middle of the map, turning slowly.
    const Map& m = client_->map();
    camera_ = {};
    camera_.yaw = float(std::fmod(client_->server_now() / kStepsPerSecond * 0.05, 2 * double(kPi)));
    camera_.pitch = radians(-14);
    camera_.at = float3((m.lo.x + m.hi.x) / 2, max(m.lo.y, 0.f) + 5.5f, (m.lo.z + m.hi.z) / 2) - look_towards(camera_.yaw, 0) * 6.f;
}

}  // namespace ph
