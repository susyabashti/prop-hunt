// Checks talking to your team, from the microphone to the speakers: what is sent and when, who gets it, and how it
// sounds after a bad connection.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <map>

#include "audio/game_audio.h"
#include "check.h"
#include "net/local_link.h"
#include "net/server.h"

using namespace ph;

namespace {

uint32_t seed = 12345;
float random() {
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return float(seed >> 8) / 16777216.f;
}

// Something like a person: a buzz of 130 to 170 Hz through two mouth shapes, four syllables a second, and a breath of
// air. `level` is how loud the syllables are, from 0 to 1. Without `syllables` it is one long vowel.
std::vector<float> speech(float seconds, float level, bool syllables = true) {
    const double rate = kSampleRate;
    std::vector<float> out(size_t(seconds * rate));
    double phase = 0;
    float a[2] = {}, b[2] = {};
    for (size_t i = 0; i < out.size(); ++i) {
        const double t = double(i) / rate;
        phase += (150 + 20 * std::sin(t * 5)) / rate;
        if (phase >= 1) phase -= 1;
        const float buzz = float(phase < 0.1 ? 1 - phase * 10 : 0) + 0.02f * (random() - 0.5f);
        const auto ring = [&](float* s, float hz) {
            const float r = std::exp(-float(300 / rate)), c = 2 * r * float(std::cos(2 * 3.14159265 * hz / rate));
            const float y = buzz + c * s[0] - r * r * s[1];
            s[1] = s[0], s[0] = y;
            return y;
        };
        const float syllable = syllables ? float(std::pow(std::sin(3.14159265 * 4 * t), 2)) : 1.f;
        out[i] = level * 0.015f * syllable * (ring(a, 600) + 0.5f * ring(b, 1700));
    }
    return out;
}

float level_of(const float* s, size_t n) {
    double sum = 0;
    for (size_t i = 0; i < n; ++i) sum += double(s[i]) * double(s[i]);
    return 10 * float(std::log10(sum / double(std::max<size_t>(n, 1)) + 1e-12));
}
float level_of(const std::vector<float>& s, float from = 0) { return level_of(s.data() + size_t(from * kSampleRate), s.size() - size_t(from * kSampleRate)); }

std::vector<float> decoded(const std::vector<Talk>& talks) {
    SpeechDecoder d;
    std::vector<float> out(talks.size() * kSpeechFrame);
    for (size_t i = 0; i < talks.size(); ++i) d.decode(talks[i].sound, &out[i * kSpeechFrame]);
    return out;
}

// Says something into the microphone, 60 frames a second.
std::vector<Talk> say(MyVoice& v, TeamVoice how, bool held, const std::vector<float>& sound, double rate = kSampleRate) {
    std::vector<Talk> out;
    const double each = rate / 60;
    for (double at = 0; at + each <= double(sound.size()); at += each) {
        v.feed(sound.data() + size_t(at), int(size_t(at + each) - size_t(at)), rate);
        v.update(how, held, 1.f / 60, out);
    }
    return out;
}

void nothing_is_sent_unasked() {
    const std::vector<float> talk = speech(2, 1), hush(kSampleRate, 0.f);
    MyVoice v;
    CHECK(!v.wants_microphone(), "the microphone should be closed at first");
    CHECK(say(v, TeamVoice::kOff, true, talk).empty() && !v.wants_microphone() && !v.talking(), "something was sent while team voice is off");
    CHECK(say(v, TeamVoice::kHold, false, talk).empty() && !v.wants_microphone(), "something was sent without the key");
    const std::vector<Talk> said = say(v, TeamVoice::kHold, true, talk);
    CHECK(said.size() >= 98 && said.size() <= 100 && v.wants_microphone() && said[0].first && !said[1].first, "%zu messages for 2 seconds", said.size());
    size_t bytes = 0;
    for (const Talk& t : said) {
        bytes += t.sound.size();
        CHECK(t.sound.size() <= kLargestTalk, "%zu bytes in one message", t.sound.size());
    }
    printf("  a voice takes %zu bytes a second\n", bytes / 2);
    CHECK(bytes / 2 < 4500, "%zu bytes a second", bytes / 2);
    const std::vector<Talk> after = say(v, TeamVoice::kHold, false, talk);
    CHECK(after.size() <= 5 && v.wants_microphone() && !v.talking(), "%zu messages after the key came up", after.size());
    // The microphone closes by itself some time after the key was last used.
    for (int i = 0; i < 32; ++i) CHECK(say(v, TeamVoice::kHold, false, hush).empty(), "something was sent without the key");
    CHECK(!v.wants_microphone(), "the microphone stays open");
    say(v, TeamVoice::kHold, true, talk);
    CHECK(say(v, TeamVoice::kOff, true, talk).empty() && !v.wants_microphone(), "turning it off has to work at once");
}

void an_open_line_only_sends_speech() {
    MyVoice v;
    std::vector<float> air(size_t(kSampleRate) * 5);
    for (float& s : air) s = 0.004f * (random() - 0.5f);  // A quiet room.
    CHECK(say(v, TeamVoice::kAlways, false, air).size() <= 2, "a quiet room was sent");
    std::vector<float> talk = speech(3, 0.5f);
    const std::vector<Talk> said = say(v, TeamVoice::kAlways, false, talk);
    CHECK(said.size() >= 146, "%zu of 150 messages were sent, so the first word was cut off", said.size());
    const size_t more = say(v, TeamVoice::kAlways, false, air).size();
    CHECK(more >= 10 && more <= 35, "%zu messages after the last word", more);
    CHECK(!v.talking(), "the line stays open");
}

void every_voice_is_as_loud() {
    for (const float level : {0.03f, 0.2f, 1.f}) {
        MyVoice v;
        const std::vector<float> in = speech(8, level), out = decoded(say(v, TeamVoice::kHold, true, in));
        printf("  said at %.0f dB, heard at %.0f dB\n", double(level_of(in)), double(level_of(out, 5)));
        CHECK(std::fabs(level_of(out, 5) + 21) < 5, "%.1f dB", double(level_of(out, 5)));
        CHECK(*std::max_element(out.begin(), out.end()) < 1.1f, "it is distorted");
    }
}

void any_microphone_will_do() {
    for (const double rate : {8000., 16000., 24000., 44100., 48000., 96000.}) {
        MyVoice v;
        std::vector<float> tone(size_t(rate * 3));
        for (size_t i = 0; i < tone.size(); ++i) tone[i] = 0.2f * float(std::sin(2 * 3.14159265 * 440 * double(i) / rate));
        const std::vector<Talk> said = say(v, TeamVoice::kHold, true, tone, rate);
        const std::vector<float> out = decoded(said);
        int turns = 0;
        for (size_t i = size_t(kSampleRate); i + 1 < out.size(); ++i) turns += out[i] < 0 && out[i + 1] >= 0;
        const double hz = turns * double(kSampleRate) / double(out.size() - size_t(kSampleRate));
        CHECK(said.size() >= 147 && said.size() <= 150 && std::fabs(hz - 440) < 4, "at %.0f samples a second: %zu messages, %.0f Hz", rate, said.size(), hz);
    }
    MyVoice v;
    const float broken[] = {NAN, INFINITY, -INFINITY, 1e30f};
    v.feed(broken, 4, 48000), v.feed(broken, 4, 0), v.feed(broken, 4, NAN);
    for (float s : decoded(say(v, TeamVoice::kHold, true, speech(0.5f, 1)))) CHECK(std::isfinite(s), "a broken sample came through");
}

// A long vowel over a connection with delay, unevenness and loss, from a computer whose clock runs a little fast.
void a_bad_connection_is_bridged() {
    struct Weather {
        const char* name;
        float delay, uneven, loss, drift;
        float most_gaps;                  // Milliseconds in a minute.
        int frames;
    };
    for (const Weather& w : {Weather{"good", 0.010f, 0.004f, 0, 1.0002f, 0, 120}, Weather{"usual", 0.04f, 0.015f, 0.01f, 0.9998f, 60, 60}, Weather{"bad", 0.075f, 0.04f, 0.04f, 1.0002f, 900, 60},
                             Weather{"good, slow picture", 0.010f, 0.004f, 0, 1.0002f, 40, 20}}) {
        SpeechEncoder encoder;
        TheirVoices ears;
        std::multimap<double, Talk> under_way;
        std::vector<float> heard;
        double said = 0;                  // Seconds.
        uint16_t number = 65000;          // It wraps around on the way.
        size_t place = 0;
        const double minute = 60;
        const std::vector<float> vowel = speech(float(minute) + 0.1f, 1, false);
        const auto start = std::chrono::steady_clock::now();
        for (int i = 0; i < int((minute + 1) * w.frames); ++i) {
            const double now = double(i) / w.frames;
            for (; said < std::min(now, minute) * double(w.drift); said += 0.02) {
                Talk t;
                t.player = 5, t.first = place == 0, t.number = number++, t.sound = encoder.encode(&vowel[place]);
                place = std::min(place + kSpeechFrame, vowel.size() - kSpeechFrame);
                if (random() >= w.loss) under_way.emplace(now + double(w.delay) + double(random() * w.uneven), t);
            }
            for (; !under_way.empty() && under_way.begin()->first <= now; under_way.erase(under_way.begin())) ears.hear(under_way.begin()->second);
            ears.update(1.f / float(w.frames));
            const int due = int((now + 1. / w.frames) * kSampleRate) - int(heard.size());
            std::vector<float> l(size_t(due), 0.f), r(size_t(due), 0.f);
            ears.add(l.data(), r.data(), due);
            heard.insert(heard.end(), l.begin(), l.end());
        }
        const double cost = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        size_t first = 0;
        while (first < heard.size() && std::fabs(heard[first]) < 0.02f) ++first;
        size_t last = heard.size();
        while (last > 0 && std::fabs(heard[last - 1]) < 0.02f) --last;
        float gaps = 0;
        // Without the end, where the voice fades out.
        for (size_t at = first; at + 240 < std::min(last, size_t(minute * kSampleRate)); at += 240) gaps += level_of(&heard[at], 240) < -30 ? 5.f : 0.f;
        const float late = float(first) / kSampleRate, at_the_end = float(last) / kSampleRate - float(minute);
        printf("  %s: heard after %.0f ms, %.0f ms at the end, %.0f ms of gaps in a minute, %.0f ms of work\n", w.name, double(late * 1000), double(at_the_end * 1000), double(gaps), cost * 1000);
        CHECK(late < w.delay + w.uneven + 0.16f && at_the_end < w.delay + w.uneven + 0.26f, "%s: %.0f and %.0f ms late", w.name, double(late * 1000), double(at_the_end * 1000));
        CHECK(gaps <= w.most_gaps, "%s: %.0f ms of gaps", w.name, double(gaps));
        CHECK(ears.speaking() == 0, "%s: it goes on after the end", w.name);
    }
}

void anything_may_arrive() {
    TheirVoices ears;
    SpeechEncoder encoder;
    const std::vector<float> voice = speech(1, 1);
    for (int i = 0; i < 20000; ++i) {
        Talk t;
        t.player = uint8_t(random() * 20), t.first = random() < 0.1f, t.number = uint16_t(random() < 0.8f ? i / 4 : int(random() * 65536));
        if (random() < 0.5f) t.sound = encoder.encode(&voice[size_t(i % 50) * kSpeechFrame]);
        else t.sound.resize(size_t(random() * 220));
        for (int n = int(random() * 4); n > 0 && !t.sound.empty(); --n) t.sound[size_t(random() * float(t.sound.size()))] = uint8_t(random() * 256);
        ears.hear(t);
        if (i % 3 == 0) ears.update(random() * 0.1f);
        float l[800] = {}, r[800] = {};
        ears.add(l, r, 800);
        for (float s : l) CHECK(std::isfinite(s) && std::fabs(s) <= 12, "%g came out", double(s));
        if (i % 5000 == 4999) ears.silence();
    }
}

// Eight people, four on each side.
void only_your_team_hears_you() {
    LocalNetwork network;
    ServerOptions options;
    options.rules.team_size = 4;
    options.rules.waiting_seconds = 0.5f;
    options.rules.hiding_seconds = 1;
    options.bots = false;
    Server server(network.server(), options);
    std::vector<std::unique_ptr<Client>> all;
    for (int i = 0; i < 8; ++i) all.push_back(std::make_unique<Client>(network.join(), Hello{}));
    SpeechEncoder encoder;
    const std::vector<float> voice = speech(1, 1);
    uint16_t number = 0;
    int talks = 0;                        // Messages a step.
    const auto run = [&](int steps) {
        for (int i = 0; i < steps; ++i) {
            for (int n = 0; n < talks; ++n) {
                Talk t;
                t.player = 3;             // A lie. The server knows better.
                t.number = number++, t.sound = encoder.encode(&voice[0]);
                all[0]->talk(t);
            }
            network.advance(1.0 / 60);
            server.step();
            for (auto& c : all) c->advance(1.0 / 60, [] { return Input{}; });
        }
    };
    run(60);
    const auto check = [&](const char* when) {
        for (auto& c : all) c->take_talk();
        talks = 1;
        run(30);
        talks = 0;
        run(2);
        const int me = all[0]->player(), side = all[0]->roster()[size_t(me)].side;
        int friends = 0;
        for (auto& c : all) {
            const std::vector<Talk> heard = c->take_talk();
            const RosterRow& them = c->roster()[size_t(c->player())];
            const bool may = c != all[0] && them.side == side;
            friends += may;
            CHECK(may ? heard.size() >= 25 : heard.empty(), "%s: player %d, on side %d, heard %zu messages from side %d", when, c->player(), them.side, heard.size(), side);
            for (const Talk& t : heard) CHECK(t.player == me, "%s: it seems to come from %d", when, t.player);
            CHECK(c->roster()[size_t(me)].talking == (them.side == side), "%s: the mark beside the name is wrong for player %d", when, c->player());
        }
        CHECK(friends == 3, "%s: %d friends", when, friends);
        run(40);
        for (auto& c : all) CHECK(!c->roster()[size_t(me)].talking, "%s: the mark stays", when);
    };
    check("in the lobby");
    Wish wish;
    wish.ready = true;
    for (auto& c : all) c->wish(wish);
    for (int i = 0; i < 60 * 30 && all[0]->stage() != Stage::kHunt; ++i) run(1);
    CHECK(all[0]->stage() == Stage::kHunt, "the hunt never began");
    check("in the hunt");
    // Nobody can drown the others in messages.
    talks = 10;
    for (auto& c : all) c->take_talk();
    run(120);
    size_t most = 0;
    for (auto& c : all) most = std::max(most, c->take_talk().size());
    CHECK(most > 60 && most < 160, "%zu messages came through in two seconds", most);
}

// The whole way, through the same doors as the app.
void a_friend_is_heard() {
    LocalNetwork network;
    MatchSetup setup;
    setup.seed = 5;
    struct Far : ServerLink {
        ServerLink& to;
        explicit Far(ServerLink& t) : to(t) {}
        void receive(std::vector<Happening>& out) override { to.receive(out); }
        void send(PeerId peer, const Bytes& bytes, Delivery d) override { to.send(peer, bytes, d); }
        void drop(PeerId peer) override { to.drop(peer); }
        int ping_ms(PeerId peer) const override { return to.ping_ms(peer); }
    };
    const std::unique_ptr<Session> host = Session::host({}, setup, std::make_unique<Far>(network.server()));
    host->hosted()->stop_clock();
    const std::unique_ptr<Session> guest = Session::join({}, {}, [&] { return network.join(); });
    GameAudio at_host, at_guest;
    Settings settings;
    CHECK(settings.team_voice == 0, "team voice has to be off until the player turns it on");
    const std::vector<float> voice = speech(3, 0.5f);
    // Everyone's level for a while in which the guest talks.
    const auto play = [&](float seconds, bool held, std::vector<float>& host_hears, std::vector<float>& guest_hears) {
        host_hears.clear(), guest_hears.clear();
        for (int i = 0; i < int(seconds * 60); ++i) {
            at_guest.my_voice().feed(&voice[size_t(i % 180) * 800], 800, kSampleRate);
            network.advance(1.0 / 60);
            host->hosted()->step();
            host->advance(1.0 / 60, {}), guest->advance(1.0 / 60, {});
            at_host.talk(settings, *host, false, 1.f / 60), at_guest.talk(settings, *guest, held, 1.f / 60);
            at_host.in_match(settings, *host, 1.f / 60), at_guest.in_match(settings, *guest, 1.f / 60);
            float out[1600];
            at_host.render(out, 800);
            host_hears.insert(host_hears.end(), out, out + 1600);
            at_guest.render(out, 800);
            guest_hears.insert(guest_hears.end(), out, out + 1600);
        }
    };
    std::vector<float> a, b;
    play(2, false, a, b);
    guest->take_side(host->client()->roster()[size_t(host->my_number())].side);
    play(1, true, a, b);
    CHECK(host->has_picture() && guest->has_picture() && level_of(a) < -90, "%.0f dB were heard while team voice is off", double(level_of(a)));
    settings.team_voice = 1;
    play(2, true, a, b);
    CHECK(level_of(a) > -30 && level_of(b) < -90, "the host hears %.0f dB and the guest %.0f dB", double(level_of(a)), double(level_of(b)));
    const int listening = at_host.my_voice().wants_microphone() + at_guest.my_voice().wants_microphone();
    CHECK(listening == 1, "%d microphones are open", listening);
    // Muting is between the player and their own ears.
    const auto friend_of = [](const Session& s) {
        for (const HudPlayer& p : s.hud().players)
            if (!p.you && !p.bot) return p;
        return HudPlayer{};
    };
    HudPlayer them = friend_of(*host);
    CHECK(them.number == guest->my_number() && them.can_mute && them.talking && !them.muted, "a friend who talks looks like player %d", them.number);
    host->mute(host->my_number(), true);
    host->mute(them.number, true);
    play(1, true, a, b);
    them = friend_of(*host);
    CHECK(level_of(a, 0.5f) < -90 && them.muted && !them.talking, "%.0f dB of somebody who is muted", double(level_of(a, 0.5f)));
    CHECK(!friend_of(*guest).muted, "the one who is muted can tell");
    guest->change_side();
    play(0.5f, true, a, b);
    them = friend_of(*host);
    CHECK(them.muted && !them.can_mute, "changing sides undoes a mute");
    guest->change_side();
    host->mute(them.number, false);
    play(2, true, a, b);
    CHECK(level_of(a, 1) > -30 && !friend_of(*host).muted, "%.0f dB after hearing them again", double(level_of(a, 1)));
    settings.voices = 0;
    play(1, true, a, b);
    CHECK(level_of(a, 1) < -90, "%.0f dB with the voices turned down", double(level_of(a, 1)));
}

}  // namespace

int main() {
    nothing_is_sent_unasked();
    an_open_line_only_sends_speech();
    every_voice_is_as_loud();
    any_microphone_will_do();
    a_bad_connection_is_bridged();
    anything_may_arrive();
    only_your_team_hears_you();
    a_friend_is_heard();
    return report();
}
