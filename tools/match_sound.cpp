// Plays a practice match and writes down what the player would have heard, as a .wav file.
//     match_sound OUT.wav [hunter|prop] [seconds] [seed] [content folder] [all|cues|weapons|music]
// Without a Mac this is the way to listen to the game, or to measure it.
#include <cstdio>
#include <cstdlib>
#include <string>

#include "audio/game_audio.h"
#include "play/session.h"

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
    if (argc < 2) return std::fprintf(stderr, "match_sound OUT.wav [hunter|prop] [seconds] [seed] [content folder] [all|cues|weapons|music]\n"), 2;
    const Team side = argc > 2 && std::string(argv[2]) == "prop" ? Team::kProps : Team::kHunters;
    const float seconds = argc > 3 ? float(std::atof(argv[3])) : 120;
    MatchSetup setup;
    setup.seed = argc > 4 ? uint64_t(std::atoll(argv[4])) : 1;
    setup.content = argc > 5 ? argv[5] : PH_CONTENT;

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
    uint32_t dice = uint32_t(setup.seed) * 2654435761u + 1;
    FrameInput in;
    float turn = 0;
    const char* const stages[] = {"waiting", "hiding", "hunt", "frenzy", "round over", "match over"};
    static const char* const happened[] = {"shot", "swing", "dry fire", "reload", "reloaded", "draw", "inspect", "blow", "jump", "land", "step", "locked", "unlocked", "no room", "form change",
                                           "decoy", "flash", "WHISTLE", "impact", "HURT", "PROP POPPED", "decoy popped", "blinded", "stage"};
    Stage last = Stage::kWaiting;
    for (int f = 0; f < int(seconds * 60); ++f) {
        // A player who wanders about, looks around, and shoots a little.
        if (f % 45 == 0) {
            dice ^= dice << 13, dice ^= dice >> 17, dice ^= dice << 5;
            in.move = {0, dice % 5 ? 1.f : 0.f};
            turn = (float(dice >> 8 & 255) / 255 - 0.5f) * 0.05f;
            in.held = side == Team::kHunters && (dice >> 16) % 6 == 0 ? uint16_t(kFire) : (dice >> 16) % 3 == 0 ? uint16_t(kSprint) : uint16_t(0);
        }
        in.turn = {turn, 0};
        in.choose = side == Team::kProps && f == 60 ? 1 : 0;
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
