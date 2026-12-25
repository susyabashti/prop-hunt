#include "audio/voices.h"

#include <algorithm>

namespace ph {
namespace {

constexpr int kQuestionsAFrame = 4;      // About how many sounds may ask what is in the way. The rest wait their turn.
constexpr float kAnswerHolds = 0.15f;    // Seconds.
constexpr float kLoopRises = 0.4f;       // Seconds until a loop is all there.
constexpr float kRises = 0.1f, kFalls = 0.12f;  // Seconds, for what somebody does for a while.

}  // namespace

float Voices::random() {
    random_ ^= random_ << 13;
    random_ ^= random_ >> 17;
    random_ ^= random_ << 5;
    return float(random_ >> 8) / 16777216.f;
}

int Voices::pick(int sound, int takes) {
    if (last_take_.size() < bank_.sounds().size()) last_take_.assign(bank_.sounds().size(), -1);
    int& last = last_take_[size_t(sound)];
    if (takes == 1) return last = 0;
    const int step = last < 0 ? 0 : last + 1 + min(int(random() * float(takes - 1)), takes - 2);
    return last = (last < 0 ? min(int(random() * float(takes)), takes - 1) : step % takes);
}

float Voices::blocked(float3 at) {
    if (!solids_) return 0;
    const Answer* nearest = nullptr;
    for (const Answer& a : answers_)
        if (length(a.at - at) < 0.75f && length(a.ear - ears_.at) < 0.5f && (!nearest || length(a.at - at) < length(nearest->at - at))) nearest = &a;
    if (nearest) return nearest->blocked;
    ++questions_;
    answers_.push_back({at, ears_.at, blocked_between(*solids_, ears_.at, at), 0});
    return answers_.back().blocked;
}

uint32_t Voices::begin(int sound, bool placed, float3 at, const How& how, float fade_in) {
    const Sound& s = bank_.sounds()[size_t(sound)];
    const float distance = placed ? length(at - ears_.at) : 0;
    if (distance >= s.reach.far) return 0;
    const int take = how.take >= 0 ? how.take % int(s.files.size()) : pick(sound, int(s.files.size()));
    Start start;
    start.clip = bank_.clip(sound, take);
    if (!start.clip) return 0;
    start.bus = s.bus;
    start.gain = s.gain * from_db(how.db);
    start.rate = how.pitch * (how.exact ? 1 : 1 + s.pitch * (2 * random() - 1));
    start.loop = s.loop;
    start.fade_in = fade_in;
    start.placed = placed;
    // What is near matters more than what is far, and all of it less than the next step of priority.
    start.importance = float(s.priority) + 0.9f * (1 - distance / s.reach.far);
    if (!placed) {
        const float turn = (how.side + 1) * kPi / 4;
        start.placement.gain[0] = cos(turn) * 1.4142f;
        start.placement.gain[1] = sin(turn) * 1.4142f;
        start.placement.room = s.placed ? 0.35f * how.room : 0;
        return mixer_.play(start);
    }
    Placed p;
    p.sound = sound;
    p.at = at;
    p.room = how.room;
    p.blocked = p.blocked_to = blocked(at);
    start.placement = hear(ears_, at, s.reach, p.blocked);
    start.placement.room *= p.room;
    p.voice = mixer_.play(start);
    if (p.voice) placed_.push_back(p);
    return p.voice;
}

uint32_t Voices::play(std::string_view id, const How& how) {
    const int sound = bank_.find(id);
    if (sound < 0) return 0;
    if (how.after > 0) return later_.push_back({sound, false, {}, how}), 0;
    return begin(sound, false, {}, how, bank_.sounds()[size_t(sound)].loop ? kLoopRises : 0);
}

uint32_t Voices::play_at(std::string_view id, float3 at, const How& how) {
    const int sound = bank_.find(id);
    if (sound < 0) return 0;
    if (how.after > 0) return later_.push_back({sound, true, at, how}), 0;
    return begin(sound, true, at, how, bank_.sounds()[size_t(sound)].loop ? kLoopRises : 0);
}

void Voices::keep(std::string_view id, float3 at) {
    const int sound = bank_.find(id);
    if (sound >= 0) kept_.push_back({sound, at});
}

void Voices::go_on(int who, std::string_view id, float3 at, bool own, const How& how) {
    const int sound = bank_.find(id);
    if (sound < 0) return;
    const Sound& s = bank_.sounds()[size_t(sound)];
    auto l = std::find_if(lasting_.begin(), lasting_.end(), [&](const Lasting& other) { return other.who == who; });
    if (l != lasting_.end() && l->sound != sound) {
        mixer_.stop(l->voice, kFalls);
        lasting_.erase(l);
        l = lasting_.end();
    }
    if (l == lasting_.end()) {
        lasting_.push_back({.who = who, .sound = sound, .pitch = 1 + s.pitch * (2 * random() - 1)});
        l = lasting_.end() - 1;
    }
    l->called = true;
    How now = how;
    now.pitch *= l->pitch;
    now.exact = true;
    if (!mixer_.playing(l->voice)) {             // Not yet, too far away until now, or it had to make way.
        l->voice = begin(sound, !own, at, now, kRises);
        l->age = 0;
        return;
    }
    for (Placed& p : placed_)
        if (p.voice == l->voice) p.at = at;
    mixer_.set_gain(l->voice, s.gain * from_db(now.db), max(kRises - l->age, 0.04f));
    mixer_.set_rate(l->voice, now.pitch);
}

void Voices::call_off(int owner) {
    std::erase_if(later_, [&](const Later& l) { return l.how.owner == owner; });
}

void Voices::silence(float seconds) {
    for (const Placed& p : placed_) mixer_.stop(p.voice, seconds);
    for (const Lasting& l : lasting_) mixer_.stop(l.voice, seconds);
    placed_.clear();
    kept_.clear();
    lasting_.clear();
    later_.clear();
    answers_.clear();
}

void Voices::listen(const Ears& ears, const Solids* solids, float seconds) {
    ears_ = ears;
    if (solids != solids_) answers_.clear();
    solids_ = solids;
    questions_ = 0;
    for (Answer& a : answers_) a.age += seconds;
    std::erase_if(answers_, [&](const Answer& a) { return a.age > kAnswerHolds; });

    for (Lasting& l : lasting_) {
        if (!l.called) mixer_.stop(l.voice, kFalls);
        l.age += seconds;
    }
    std::erase_if(lasting_, [](const Lasting& l) { return !l.called; });
    for (Lasting& l : lasting_) l.called = false;

    std::erase_if(placed_, [&](const Placed& p) { return !mixer_.playing(p.voice); });
    // Those that waited longest ask first.
    for (Placed& p : placed_) p.age += seconds;
    std::sort(placed_.begin(), placed_.end(), [](const Placed& a, const Placed& b) { return a.age > b.age; });
    for (Placed& p : placed_) {
        if (questions_ >= kQuestionsAFrame || p.age < 0.05f) break;
        p.blocked_to = blocked(p.at);
        p.age = 0;
    }
    for (Placed& p : placed_) {
        const Sound& s = bank_.sounds()[size_t(p.sound)];
        p.blocked += (p.blocked_to - p.blocked) * (1 - exp(-seconds * 10));
        Placement place = hear(ears_, p.at, s.reach, p.blocked);
        place.room *= p.room;
        mixer_.place(p.voice, place);
    }
    for (Kept& k : kept_) {
        const float distance = length(k.at - ears_.at), far = bank_.sounds()[size_t(k.sound)].reach.far;
        if (mixer_.playing(k.voice)) {
            if (distance > far + 1) mixer_.stop(k.voice, 0.3f), k.voice = 0;
        } else if (distance < far) {
            k.voice = begin(k.sound, true, k.at, {}, kLoopRises);
        }
    }
    std::vector<Later> due;
    for (Later& l : later_)
        if ((l.how.after -= seconds) <= 0) due.push_back(l);
    std::erase_if(later_, [](const Later& l) { return l.how.after <= 0; });
    for (Later& l : due) l.how.after = 0, begin(l.sound, l.placed, l.at, l.how, bank_.sounds()[size_t(l.sound)].loop ? kLoopRises : 0);
}

}  // namespace ph
