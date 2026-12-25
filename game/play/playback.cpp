#include "play/playback.h"

#include <algorithm>

namespace ph {
namespace {

constexpr float kSlow = 0.35f;     // The pace around the catch.
constexpr float kPatience = 1.5f;  // Seconds. If the end takes longer than this to arrive, it is left out.

// Through b and c, with a and d on either side, so that a turn of the head has no corners in it.
float smooth_way(float a, float b, float c, float d, float t) {
    const float from = (c - a) * 0.5f, to = (d - b) * 0.5f, t2 = t * t, t3 = t2 * t;
    return b * (2 * t3 - 3 * t2 + 1) + from * (t3 - 2 * t2 + t) + c * (3 * t2 - 2 * t3) + to * (t3 - t2);
}

}  // namespace

Playback::Playback(std::shared_ptr<const Replay> replay, bool last_catch) : replay_(std::move(replay)), last_catch_(last_catch), at_(double(replay_->views.front().tick)) {
    draw_up();
}

double Playback::end() const { return replay_->whole ? double(std::min(replay_->views.back().tick, replay_->to)) : double(replay_->to); }

float Playback::share(double at) const {
    const double from = double(replay_->views.front().tick);
    return saturate(float((at - from) / std::max(end() - from, 1.0)));
}

bool Playback::over() const { return at_ >= end() || stuck_ > kPatience; }

float Playback::pace_at(double at) const {
    if (!last_catch_) return 1;
    const float s = float(at - double(replay_->popped)) / kStepsPerSecond;
    return mix(1.f, kSlow, smoothstep(-0.30f, -0.10f, s) * (1 - smoothstep(0.10f, 0.50f, s)));
}

float Playback::left() const {
    float seconds = 0;
    for (double at = at_; at < end(); at += 1) seconds += float(std::min(end() - at, 1.0)) / (kStepsPerSecond * pace_at(at));
    return seconds;
}

void Playback::advance(float seconds) {
    age_ += seconds;
    // In small pieces, because the pace changes on the way.
    for (float rest = seconds; rest > 0; rest -= 0.004f) at_ += double(min(rest, 0.004f) * pace_at(at_) * kStepsPerSecond);
    const double known = double(replay_->views.back().tick);
    stuck_ = !replay_->whole && at_ > known ? stuck_ + seconds : 0;
    at_ = std::min(at_, replay_->whole ? end() : known);
    draw_up();
}

void Playback::draw_up() {
    const std::vector<View>& views = replay_->views;
    while (view_ + 1 < views.size() && double(views[view_ + 1].tick) <= at_) ++view_;
    const size_t next = std::min(view_ + 1, views.size() - 1), before = view_ > 0 ? view_ - 1 : 0, after = std::min(next + 1, views.size() - 1);
    const View &a = views[view_], &b = views[next];
    const float t = next == view_ ? 0 : clamp(float((at_ - double(a.tick)) / double(b.tick - a.tick)), 0, 1);

    things_.clear(), hunters_.clear();
    show_between(a, b, at_, [](uint16_t) { return false; }, things_, hunters_);
    me_ = a.me;
    me_.motion.position = mix(a.me.motion.position, b.me.motion.position, t);
    me_.motion.velocity = mix(a.me.motion.velocity, b.me.motion.velocity, t);
    me_.aim = mix(a.me.aim, b.me.aim, t);
    me_.blind = mix(a.me.blind, b.me.blind, t);
    me_.shot_heat = mix(a.me.shot_heat, b.me.shot_heat, t);
    // Where the eye ends up is what has to be smooth. What it is made of may jump from one part to another in a step.
    const Eye from = hunter_eye(a.me), to = hunter_eye(b.me);
    const float yaw_before = wrap_angle(hunter_eye(views[before].me).yaw - from.yaw), yaw_to = wrap_angle(to.yaw - from.yaw), yaw_after = yaw_to + wrap_angle(hunter_eye(views[after].me).yaw - to.yaw);
    eye_.at = mix(from.at, to.at, t);
    eye_.yaw = wrap_angle(from.yaw + smooth_way(yaw_before, 0, yaw_to, yaw_after, t));
    eye_.pitch = smooth_way(hunter_eye(views[before].me).pitch, from.pitch, to.pitch, hunter_eye(views[after].me).pitch, t);
    eye_.direction = look_towards(eye_.yaw, eye_.pitch);

    events_.clear();
    for (; event_ < replay_->events.size() && double(replay_->events[event_].first) <= at_; ++event_) events_.push_back(replay_->events[event_].second);
}

}  // namespace ph
