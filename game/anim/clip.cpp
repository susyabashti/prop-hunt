#include "anim/clip.h"

#include <algorithm>

namespace ph {
namespace {

float4 unit(float4 q) {
    const float l = sqrt(dot(q, q));
    return l > 1e-8f ? q / l : float4(0, 0, 0, 1);
}

// Turns at an even speed, the short way round.
float4 turn_between(float4 a, float4 b, float t) {
    float d = dot(a, b);
    if (d < 0) b = b * -1.f, d = -d;
    if (d > 0.9995f) return unit(a + (b - a) * t);
    const float angle = acos(min(d, 1.f)), s = sin(angle);
    return unit(a * (sin((1 - t) * angle) / s) + b * (sin(t * angle) / s));
}

}  // namespace

float4x4 Joint::matrix() const {
    const float x = turn.x, y = turn.y, z = turn.z, w = turn.w;
    float4x4 m;
    m.c[0] = float4(float3(1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)) * scale.x, 0);
    m.c[1] = float4(float3(2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)) * scale.y, 0);
    m.c[2] = float4(float3(2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)) * scale.z, 0);
    m.c[3] = float4(move, 1);
    return m;
}

void Track::sample(float time, float* out) const {
    const size_t n = size_t(width), keys = times.size();
    const size_t stride = between == Between::kCurve ? 3 * n : n, value = between == Between::kCurve ? n : 0;
    const size_t next = size_t(std::upper_bound(times.begin(), times.end(), time) - times.begin());
    if (next == 0 || next == keys || between == Between::kStep) {
        const float* v = &values[(next == 0 ? 0 : next - 1) * stride + value];
        std::copy(v, v + n, out);
        return;
    }
    const float *a = &values[(next - 1) * stride], *b = &values[next * stride];
    const float span = times[next] - times[next - 1], t = (time - times[next - 1]) / span;
    if (between == Between::kCurve) {
        const float t2 = t * t, t3 = t2 * t;
        for (size_t i = 0; i < n; ++i)
            out[i] = (2 * t3 - 3 * t2 + 1) * a[n + i] + (t3 - 2 * t2 + t) * span * a[2 * n + i] + (3 * t2 - 2 * t3) * b[n + i] + (t3 - t2) * span * b[i];
    } else if (part == Part::kTurn) {
        const float4 q = turn_between({a[0], a[1], a[2], a[3]}, {b[0], b[1], b[2], b[3]}, t);
        out[0] = q.x, out[1] = q.y, out[2] = q.z, out[3] = q.w;
    } else {
        for (size_t i = 0; i < n; ++i) out[i] = mix(a[i], b[i], t);
    }
}

Stance Stance::rest(const std::vector<Node>& nodes) {
    Stance p;
    size_t count = 0;
    for (const Node& n : nodes) {
        p.joints.push_back(n.rest);
        p.first_expression.push_back(int(count));
        count += size_t(n.expressions);
    }
    p.expressions.assign(count, 0.f);
    return p;
}

void Stance::mix_in(const Clip& clip, float time, float amount, const std::vector<Node>& nodes) {
    if (amount <= 0) return;
    Stance wanted = rest(nodes);
    float v[kMaxExpressions];
    for (const Track& t : clip.tracks) {
        t.sample(time, v);
        Joint& j = wanted.joints[size_t(t.node)];
        switch (t.part) {
            case Track::Part::kMove: j.move = {v[0], v[1], v[2]}; break;
            case Track::Part::kTurn: j.turn = unit({v[0], v[1], v[2], v[3]}); break;
            case Track::Part::kScale: j.scale = {v[0], v[1], v[2]}; break;
            case Track::Part::kExpressions: std::copy(v, v + t.width, wanted.expressions.begin() + wanted.first_expression[size_t(t.node)]); break;
        }
    }
    if (amount >= 1) {
        *this = std::move(wanted);
        return;
    }
    for (size_t i = 0; i < joints.size(); ++i) {
        Joint &a = joints[i], &b = wanted.joints[i];
        a = {mix(a.move, b.move, amount), turn_between(a.turn, b.turn, amount), mix(a.scale, b.scale, amount)};
    }
    for (size_t i = 0; i < expressions.size(); ++i) expressions[i] = mix(expressions[i], wanted.expressions[i], amount);
}

void Stance::place(const std::vector<Node>& nodes, std::vector<float4x4>& out) const {
    out.resize(joints.size());
    for (size_t i = 0; i < joints.size(); ++i) {
        const float4x4 m = joints[i].matrix();
        out[i] = nodes[i].parent < 0 ? m : out[size_t(nodes[i].parent)] * m;
    }
}

void ClipPlayer::play(const Clip& clip, bool loop, float fade_seconds, float from) {
    next_.clear();
    if (playing_.size() == 4) playing_.erase(playing_.begin());  // Enough for clips started in quick succession.
    playing_.push_back({&clip, min(from, clip.length), playing_.empty() ? 0 : fade_seconds, 0, loop});
}

void ClipPlayer::advance(float seconds, std::vector<const ClipEvent*>* events) {
    while (!next_.empty()) {
        const float left = playing_.empty() ? 0 : max(playing_.back().clip->length - playing_.back().time, 0.f);
        if (left > seconds) break;
        step(left, events);
        seconds -= left;
        playing_ = {{next_.front(), 0, 0, 0, false}};
        next_.erase(next_.begin());
    }
    step(seconds, events);
}

void ClipPlayer::step(float seconds, std::vector<const ClipEvent*>* events) {
    for (size_t i = 0; i < playing_.size(); ++i) {
        Playing& p = playing_[i];
        const float from = p.time, length = p.clip->length;
        // An event at the very start belongs to the first step, so the first step includes its beginning.
        const bool first = !p.begun;
        p.begun = true;
        p.time += seconds;
        if (!p.loop && p.time > length - 1e-4f) p.time = max(p.time, length);  // Rounding must not hide an event at the very end.
        p.age += seconds;
        const bool wrapped = p.loop && length > 0 && p.time >= length;
        if (events && i + 1 == playing_.size())
            for (int lap = 0; lap <= (wrapped ? 1 : 0); ++lap)
                for (const ClipEvent& e : p.clip->events) {
                    const float at = e.time + float(lap) * length;
                    if ((at > from || (first && at == from)) && at <= p.time) events->push_back(&e);
                }
        if (wrapped) p.time = std::fmod(p.time, length);
        else p.time = min(p.time, length);
    }
    // Whatever is under a clip that has fully faded in no longer shows.
    for (size_t i = playing_.size(); i-- > 1;)
        if (playing_[i].age >= playing_[i].fade) {
            playing_.erase(playing_.begin(), playing_.begin() + long(i));
            break;
        }
}

void ClipPlayer::pose(const std::vector<Node>& nodes, Stance& out) const {
    out = Stance::rest(nodes);
    for (const Playing& p : playing_) out.mix_in(*p.clip, p.time, p.fade > 0 ? smoothstep(0, p.fade, p.age) : 1, nodes);
}

}  // namespace ph
