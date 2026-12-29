// Plays a practice match and writes down what the player would have heard, as a .wav file.
//     match_sound OUT.wav [hunter|prop] [seconds] [seed] [content folder] [all|cues|weapons|music] [map number]
// Without a Mac this is the way to listen to the game, or to measure it.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "audio/game_audio.h"
#include "play/session.h"
#include "sim/bots.h"

using namespace ph;

namespace {

void put(FILE* f, uint32_t v, int bytes) {
    for (int i = 0; i < bytes; ++i) std::fputc(int(v >> 8 * i & 255), f);
}

void write_wav(FILE* f, const std::vector<int16_t>& samples) {
    const uint32_t bytes = uint32_t(samples.size() * 2);
    std::fputs("RIFF", f), put(f, 36 + bytes, 4), std::fputs("WAVEfmt ", f);
    put(f, 16, 4), put(f, 1, 2), put(f, 2, 2), put(f, kSampleRate, 4), put(f, kSampleRate * 4, 4), put(f, 4, 2), put(f, 16, 2);
    std::fputs("data", f), put(f, bytes, 4);
    for (int16_t s : samples) put(f, uint16_t(s), 2);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) return std::fprintf(stderr, "match_sound OUT.wav [hunter|prop] [seconds] [seed] [content folder] [all|cues|weapons|music] [map number]\n"), 2;
    const Team side = argc > 2 && std::string(argv[2]) == "prop" ? Team::kProps : Team::kHunters;
    const float seconds = argc > 3 ? float(std::atof(argv[3])) : 120;
    MatchSetup setup;
    setup.seed = argc > 4 ? uint64_t(std::atoll(argv[4])) : 1;
    setup.content = argc > 5 ? argv[5] : PH_CONTENT;

    if (argc > 7) setup.map = MapId(std::clamp(std::atoi(argv[7]), 0, kMapCount - 1));

    GameAudio audio;
    std::string error;
    if (!audio.open(setup.content, error)) return std::fprintf(stderr, "%s\n", error.c_str()), 1;
    audio.bank().wait();
    if (!audio.bank().problem().empty()) return std::fprintf(stderr, "%s\n", audio.bank().problem().c_str()), 1;

    // Try both sides of the match, since either may begin as the Hunters.
    std::unique_ptr<Session> session;
    for (int begin = 0; begin < 2 && !(session && session->hud().team == side); ++begin) {
        session = Session::practice({}, setup);
        session->hosted()->stop_clock();
        for (int i = 0; i < 60 * 20 && !(session->has_picture() && session->hud().stage == Stage::kHiding); ++i) {
            if (i == 60) session->take_side(begin), session->set_ready(true);
            session->hosted()->step(), session->advance(1.0 / 60, {});
        }
    }
    if (session->hud().team != side) return std::fprintf(stderr, "The match did not begin\n"), 1;

    std::vector<int16_t> heard;
    std::vector<float> part(1600);
    Settings settings;
    if (const std::string only = argc > 6 ? argv[6] : "all"; only != "all") {
        if (only != "cues") settings.cues = 0;
        if (only != "weapons") settings.weapons = 0;
        if (only != "music") settings.music = 0;
    }
    Match& match = session->hosted()->server().match();
    Bot player(std::make_shared<const Paths>(match.map()), uint32_t(setup.seed) * 2 + 1, 0.6f);
    uint16_t held = 0;
    uint8_t chosen = 0;
    int next_lock = 0;
    const char* const stages[] = {"waiting", "hiding", "hunt", "frenzy", "round over", "match over"};
    static const char* const happened[] = {"shot", "swing", "dry fire", "reload", "reloaded", "draw", "inspect", "blow", "jump", "land", "step", "slide", "locked", "unlocked", "no room", "form change",
                                           "decoy", "flash", "WHISTLE", "impact", "HURT", "PROP POPPED", "decoy popped", "blinded", "stage"};
    Stage last = Stage::kWaiting;
    for (int f = 0; f < int(seconds * 60); ++f) {
        // A computer player holds the controls.
        const Input wish = player.think(match, session->my_number());
        FrameInput in;
        in.move = wish.move();
        in.turn = {std::remainder(wish.yaw_radians() - session->me().yaw, 2 * kPi), wish.pitch_radians() - session->me().pitch};
        in.held = wish.buttons;
        // It sees the match a moment late here, and would lock and unlock without end.
        if (in.held & kLock && f < next_lock) in.held &= uint16_t(~kLock);
        else if (in.held & kLock) next_lock = f + 40;
        in.pressed = uint16_t(in.held & ~held);
        in.choose = wish.choice != chosen ? wish.choice : 0;
        held = in.held, chosen = wish.choice;
        session->hosted()->step();
        session->advance(1.0 / 60, in);
        audio.in_match(settings, *session, 1.f / 60);
        audio.render(part.data(), 800);
        for (float x : part) heard.push_back(int16_t(x * 32767));
        const Stage stage = session->hud().stage;
        if (stage != last) std::printf("%7.2f %s\n", double(f) / 60, stages[int(stage)]);
        last = stage;
        for (const Event& e : session->events()) {
            const bool often = e.what == What::kFootstep || e.what == What::kReloaded || e.what == What::kStageBegan;
            if (!often) std::printf("%7.2f %s%s, %.0f m\n", double(f) / 60, int(e.player) == session->my_number() ? "you: " : "", happened[int(e.what)], double(length(e.at - session->camera().at)));
        }
    }
    FILE* out = std::fopen(argv[1], "wb");
    if (!out) return std::fprintf(stderr, "Cannot write %s\n", argv[1]), 1;
    write_wav(out, heard);
    std::fclose(out);
    return 0;
}
