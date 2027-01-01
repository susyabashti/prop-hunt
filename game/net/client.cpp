#include "net/client.h"

#include <algorithm>

#include "sim/map_file.h"

namespace ph {

Client::Client(std::unique_ptr<ClientLink> link, const Hello& hello, std::string content)
    : link_(std::move(link)), hello_(hello), content_(std::move(content)) {}

void Client::wish(const Wish& wish) {
    if (state_ == State::kPlaying) link_->send(write_wish(wish), Delivery::kInOrder);
}

void Client::say_goodbye() {
    if (state_ != State::kPlaying) return;
    link_->send(write_goodbye(), Delivery::kInOrder);
    link_->flush();
}

void Client::talk(const Talk& talk) {
    if (state_ == State::kPlaying) link_->send(write_talk(talk), Delivery::kNewest);
}

void Client::say(const Say& say) {
    if (state_ == State::kPlaying) link_->send(write_say(say), Delivery::kInOrder);
}

Stage Client::stage_at(Tick tick) const {
    // The server says when each stage ends, so the next one starts on time here too.
    const RoundFacts& r = newest_view().round;
    const Stage stage = Stage(r.stage);
    if (!r.stage_ends || tick < r.stage_ends) return stage;
    if (stage == Stage::kHiding) return Stage::kHunt;
    if (stage == Stage::kHunt) return Stage::kFrenzy;
    return stage;
}

void Client::advance(double seconds, const std::function<Input()>& sample) {
    const double steps = min(float(seconds), 0.25f) * double(kStepsPerSecond);
    clock_ += steps;
    if (state_ == State::kRefused || state_ == State::kLost) return;
    if (link_->state() == ClientLink::State::kOpen && !greeted_) {
        greeted_ = true;
        last_heard_ = clock_;
        link_->send(write_hello(hello_), Delivery::kInOrder);
    }
    inbox_.clear();
    link_->receive(inbox_);
    for (const Bytes& b : inbox_) read(b);
    if (link_->state() == ClientLink::State::kClosed && state_ != State::kRefused) {
        state_ = State::kLost;
        return;
    }
    if (ready()) {
        keep_time(steps);
        while (my_time_ >= double(my_tick_) + 1) take_step(sample);
        draw_up();
    }
    link_->flush();
}

void Client::read(const Bytes& bytes) {
    BitReader in(bytes);
    last_heard_ = clock_;
    switch (kind_from_server(in)) {
        case FromServer::kWelcome: {
            if (state_ != State::kJoining || !read_welcome(in, welcome_)) return;
            MapFile map;
            std::string error;
            if (!find_map(content_, welcome_.map, map, error) || fingerprint(map.rules) != welcome_.map_print) {
                refusal_ = Refusal::kOtherVersion;
                state_ = State::kRefused;
                return;
            }
            map_ = std::make_unique<Map>(std::move(map.rules));
            solids_ = std::make_unique<Solids>(map_->solids, match_shapes(), map_->waters);
            state_ = State::kPlaying;
            break;
        }
        case FromServer::kRefused:
            if (read_refused(in, refusal_)) state_ = State::kRefused;
            break;
        case FromServer::kRoster: {
            Roster roster;
            if (read_roster(in, roster)) roster_ = roster;
            break;
        }
        case FromServer::kKit: {
            int player = 0;
            Kit kit;
            if (read_kit(in, player, kit)) kits_[size_t(player)] = kit;
            break;
        }
        case FromServer::kEvents: {
            Tick tick = 0;
            std::vector<Event> events;
            if (state_ != State::kPlaying || !read_events(in, tick, events)) return;
            for (const Event& e : events) {
                // What was done by you or to you is shown at once. The rest waits for the picture to catch up.
                const bool yours = e.player == welcome_.player && (e.what == What::kImpact || e.what == What::kPropHurt || e.what == What::kPropPopped || e.what == What::kBlinded);
                if (yours || e.what == What::kStageBegan) fresh_.push_back(e);
                else to_come_.push_back({tick, e});
            }
            break;
        }
        case FromServer::kTalk: {
            Talk talk;
            if (read_talk_from(in, talk) && talk_.size() < 500) talk_.push_back(std::move(talk));
            break;
        }
        case FromServer::kReplay: {
            ReplayPieces::Piece piece;
            if (state_ == State::kPlaying && read_replay_piece(in, piece)) (piece.last_catch ? last_catch_ : own_catch_).add(piece);
            break;
        }
        case FromServer::kDeeds: {
            RoundDeeds deeds;
            if (read_deeds(in, deeds) && deeds_.size() < 50) deeds_.push_back(std::move(deeds));
            break;
        }
        case FromServer::kUpdate:
            if (state_ == State::kPlaying) read_update(in);
            break;
    }
}

void Client::read_update(BitReader& in) {
    UpdateHead head;
    if (!read_update_head(in, head)) return;
    if (newest_ && head.tick + kViewsKept / 2 < newest_) return;
    static const View kNothing;
    const View& base = head.base ? views_[head.base % kViewsKept] : kNothing;
    if (base.tick != head.base || views_[head.tick % kViewsKept].tick == head.tick) return;
    View view;
    view.tick = head.tick;
    if (!read_view(in, view, base)) return;
    ++health_.updates;

    // How the server's clock compares with ours, and how unevenly its messages arrive.
    const double sample = double(head.tick) - clock_;
    if (timed_ == 0) offset_ = sample;
    ++timed_;
    if (std::abs(sample - offset_) > 30) {
        offset_ = sample;
        timed_ = 1;
    }
    jitter_ += (std::abs(sample - offset_) - jitter_) * 0.05;
    offset_ += (sample - offset_) * std::max(0.02, 1.0 / timed_);

    const bool newer = head.tick > newest_;
    const bool first = newest_ == 0;
    views_[head.tick % kViewsKept] = std::move(view);
    if (!newer) return;
    newest_ = head.tick;
    if (first) {
        screen_ = double(newest_) - 3;
        lead_ = 0;
        my_tick_ = newest_ + Tick(link_->ping_ms() * kStepsPerSecond / 1000) + 2;
        my_time_ = my_tick_;
        me_ = newest_view().me;
        jumped_at_ = clock_;
        for (Tick t = newest_; t <= my_tick_; ++t) steps_[t % kKept] = {t, {}, me_};
    } else {
        lead_ += (double(head.lead) - lead_) * 0.1;
    }
    if (const Stage stage = Stage(newest_view().round.stage); stage == Stage::kWaiting || stage == Stage::kHiding) own_catch_.forget(), last_catch_.forget();
    settle(newest_view());
}

// Compares where the server says you were with what was guessed for that step.
void Client::settle(const View& view) {
    std::vector<Body>& bodies = solids_->bodies();
    bodies.clear();
    for (const SeenObject& o : view.objects) {
        if (o.id == view.my_object) continue;
        const bool mate = std::any_of(view.mates.begin(), view.mates.end(), [&](const SeenMate& m) { return m.object == o.id; });
        bodies.push_back({o.id, o.form, from_grid(o.pose), mate});
    }
    if (view.me.alive && (view.round.round != last_round_ || !me_.alive || me_.team != view.me.team)) {
        ++lives_;
        spawn_yaw_ = view.me.yaw;
        last_round_ = view.round.round;
    }
    if (my_tick_ <= view.tick) {
        // Fell behind the server. Carry on from its answer.
        me_ = view.me;
        steps_[view.tick % kKept] = {view.tick, steps_[my_tick_ % kKept].input, me_};
        my_tick_ = view.tick;
        my_time_ = std::max(my_time_, double(my_tick_));
        slip_ = {};
        return;
    }
    const Step& guessed = steps_[view.tick % kKept];
    if (guessed.tick == view.tick && same(guessed.after, view.me)) return;
    // Start again from the server's answer and repeat every step since.
    const float3 before = me_.motion.position;
    const bool was = me_.alive && me_.team == view.me.team;
    Actor me = view.me;
    std::vector<Event> ignored;
    steps_[view.tick % kKept].after = me;
    steps_[view.tick % kKept].tick = view.tick;
    for (Tick t = view.tick + 1; t <= my_tick_; ++t) {
        Step& s = steps_[t % kKept];
        if (s.tick != t) s.input = steps_[(t - 1) % kKept].input;
        s.tick = t;
        ignored.clear();
        step_actor(me, s.input, around(t), ignored);
        s.after = me;
    }
    me_ = me;
    const float3 moved = before - me.motion.position;
    if (!was || length(moved) > 2.5f) {
        slip_ = {};
        return;
    }
    if (length(moved) > 0.0005f) {
        ++health_.corrections;
        health_.largest_correction = max(health_.largest_correction, length(moved));
    }
    slip_ = slip_ + moved;
}

void Client::keep_time(double steps) {
    // Your own clock runs just far enough ahead for each input to reach the server as it is needed.
    const double wanted = 1.5 + 2.5 * jitter_;
    const double off = lead_ - wanted;
    const int32_t round_trip = link_->ping_ms() * kStepsPerSecond / 1000;
    if (std::abs(off) > 12 && clock_ - jumped_at_ > round_trip + 40) {
        jumped_at_ = clock_;
        ++health_.jumps;
        const double to = std::max(double(newest_), my_time_ - off);
        // The steps in between keep the last input.
        for (Tick t = my_tick_ + 1; double(t) <= to; ++t) steps_[t % kKept] = {t, steps_[(t - 1) % kKept].input, me_};
        my_time_ = to;
        my_tick_ = Tick(to);
        lead_ = wanted;
    }
    my_time_ += steps * (1 - std::clamp(off * 0.02, -0.06, 0.06));

    // The moment on screen trails the server's clock by enough to bridge a late or lost message.
    const double delay = std::clamp(2.5 + 3 * jitter_, 3.0, 9.0);
    const double target = clock_ + offset_ - delay;
    screen_ += steps;
    const double behind = target - screen_;
    screen_ = std::abs(behind) > 20 ? target : screen_ + std::clamp(behind, -0.1 * steps, 0.1 * steps);
    health_.lead = float(lead_);
    health_.delay = float(delay);
    health_.jitter = float(jitter_);
    slip_ = slip_ * exp(-12.f * float(steps) * kStepSeconds);
}

void Client::take_step(const std::function<Input()>& sample) {
    ++my_tick_;
    Input input = sample();
    // What was on screen when this was decided, so that the server can judge a shot fairly.
    input.seen = uint32_t(std::max(0.0, std::min(screen_, double(newest_))) * 256.0);
    std::vector<Event> events;
    step_actor(me_, input, around(my_tick_), events);
    steps_[my_tick_ % kKept] = {my_tick_, input, me_};
    for (Event& e : events) {
        e.player = welcome_.player;
        fresh_.push_back(e);
    }
    send_inputs();
}

void Client::send_inputs() {
    InputPacket packet;
    packet.has_view = newest_;
    packet.newest = my_tick_;
    for (int i = 0; i < kInputsPerMessage; ++i) {
        const Step& s = steps_[(my_tick_ - Tick(i)) % kKept];
        if (s.tick != my_tick_ - Tick(i)) break;
        packet.inputs.push_back(s.input);
    }
    link_->send(write_inputs(packet), Delivery::kNewest);
}

Actor Client::me_smooth(float yaw, float pitch) const {
    Actor me = me_;
    const Step& last = steps_[(my_tick_ - 1) % kKept];
    if (last.tick == my_tick_ - 1 && last.after.alive == me.alive && last.after.team == me.team && length(last.after.motion.position - me.motion.position) < 2) {
        const float t = clamp(float(my_time_ - double(my_tick_)), 0, 1);
        me.motion.position = mix(last.after.motion.position, me.motion.position, t);
        me.turn = blend(last.after.turn, me.turn, t);
        // The view may have taken over part of the kick in this very step.
        const float2 from = steps_[my_tick_ % kKept].input.buttons & kTakenOver ? last.after.kicked - last.after.countered : last.after.kicked;
        me.kicked = from + (me.kicked - from) * t;
        me.aim = mix(last.after.aim, me.aim, t);
        me.low = mix(last.after.low, me.low, t);
        me.crouch = mix(last.after.crouch, me.crouch, t);
        me.breath = mix(last.after.breath, me.breath, t);
        me.blind = mix(last.after.blind, me.blind, t);
    }
    me.motion.position = me.motion.position + slip_;
    me.yaw = yaw;
    me.pitch = pitch;
    return me;
}

const Client::Thing* Client::thing(uint16_t id) const {
    for (const Thing& t : things_)
        if (t.id == id) return &t;
    return nullptr;
}

void show_between(const View& a, const View& b, double at, const std::function<bool(uint16_t object)>& without, std::vector<Client::Thing>& things, std::vector<Client::Figure>& hunters) {
    const float gap = float(b.tick - a.tick);
    const float t = gap > 0 ? clamp(float(at - double(a.tick)) / gap, 0, 1) : 0;
    for (const SeenObject& o : a.objects) {
        if (without(o.id)) continue;
        Client::Thing thing{o.id, o.form, from_grid(o.pose), o.smoke};
        const SeenObject* next = &a == &b ? nullptr : b.object(o.id);
        if (next && next->form == o.form && !(next->pose == o.pose)) {
            const Pose to = from_grid(next->pose);
            // Too far for one step means it was moved, not that it ran.
            if (length(to.position - thing.pose.position) < 0.3f + 0.3f * gap) {
                thing.pose.position = mix(thing.pose.position, to.position, t);
                thing.pose.turn = blend(thing.pose.turn, to.turn, t);
            }
        }
        things.push_back(thing);
    }
    for (const SeenHunter& h : a.hunters) {
        Client::Figure f{h.player, h.position(), {}, h.yaw_radians(), h.pitch_radians(), h.weapon, h.aiming, h.grounded, h.reloading, h.dazzled, h.sliding, h.crouching, h.winded, float(h.breath) / 15, h.empty};
        for (const SeenHunter& next : b.hunters) {
            if (next.player != h.player || &a == &b) continue;
            const float3 way = next.position() - f.position;
            if (length(way) > 0.3f + 0.3f * gap) continue;
            f.velocity = way * (kStepsPerSecond / gap);
            f.position = f.position + way * t;
            f.yaw += wrap_angle(next.yaw_radians() - f.yaw) * t;
            f.pitch = mix(f.pitch, next.pitch_radians(), t);
        }
        hunters.push_back(f);
    }
}

// Works out the picture for the moment on screen.
void Client::draw_up() {
    const View *a = nullptr, *b = nullptr;
    for (const View& v : views_) {
        if (!v.tick || v.tick + kViewsKept <= newest_) continue;
        if (double(v.tick) <= screen_) a = !a || v.tick > a->tick ? &v : a;
        else b = !b || v.tick < b->tick ? &v : b;
    }
    if (!a) a = b;
    if (!b) b = a;
    things_.clear();
    figures_.clear();
    if (a) show_between(*a, *b, screen_, [&](uint16_t id) { return id == a->my_object || id == b->my_object || id == newest_view().my_object; }, things_, figures_);
    for (size_t i = 0; i < to_come_.size();) {
        if (double(to_come_[i].first) > screen_) {
            ++i;
            continue;
        }
        fresh_.push_back(to_come_[i].second);
        to_come_.erase(to_come_.begin() + long(i));
    }
}

std::vector<Event> Client::take_events() {
    std::vector<Event> out;
    out.swap(fresh_);
    return out;
}

}  // namespace ph
