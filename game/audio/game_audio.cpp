#include "audio/game_audio.h"

#include <algorithm>

namespace ph {
namespace {

const Settings kUsual;

Ears ears_of(const Settings& s, float3 at, float yaw, float pitch) { return {at, yaw, pitch, s.spatial, s.speakers == 1}; }

}  // namespace

float slider(float value, float usual) {
    if (value <= usual) return pow(max(value, 0.f) / usual, 2.f);
    return from_db(6 * (value - usual) / (1 - usual));
}

GameAudio::GameAudio() : mixer_(std::make_unique<Mixer>()), voices_(*mixer_, bank_), music_(*mixer_, bank_), match_(*mixer_, voices_, music_), breathing_(voices_) {
    std::fill(std::begin(levels_), std::end(levels_), 1.f);
    mixer_->set_live(&theirs_, Bus::kTalk);
}

bool GameAudio::open(const std::string& content, std::string& error) {
    content_ = content;
    std::string no_hunters;
    kinds_ = load_hunter_kinds(content, no_hunters);  // Without them, everyone has the same voice.
    return bank_.open(content + "/audio", error);
}

void GameAudio::set_levels(const Settings& s, float beds, float music) {
    const float all = slider(s.volume, kUsual.volume), cues = all * slider(s.cues, kUsual.cues), weapons = all * slider(s.weapons, kUsual.weapons);
    const auto set = [&](Bus bus, float level) {
        float& now = levels_[int(bus)];
        if (abs(level - now) < 0.004f * max(level, now) || level == now) return;
        if (mixer_->set_bus(bus, level)) now = level;
    };
    set(Bus::kWhistles, cues);
    set(Bus::kSteps, cues);
    set(Bus::kHits, cues);
    set(Bus::kWorld, cues);
    set(Bus::kWeapons, weapons);
    set(Bus::kImpacts, weapons);
    set(Bus::kPlaces, all * beds);
    set(Bus::kMusic, all * slider(s.music, kUsual.music) * music);
    const MusicShares& in = s.music_in;
    std::array<float, Music::kScenes> scenes{};
    const auto share = [&](Music::Scene scene, float value) { scenes[size_t(scene)] = slider(value, 1); };
    using S = Music::Scene;
    share(S::kMenu, in.menu), share(S::kHiding, in.hiding), share(S::kHunt, in.hunt), share(S::kFrenzy, in.last_seconds);
    share(S::kRoundWon, in.round_over), share(S::kRoundLost, in.round_over), share(S::kMatchWon, in.match_over), share(S::kMatchLost, in.match_over);
    music_.set_levels(scenes);
    set(Bus::kInterface, all);
    set(Bus::kTalk, all * slider(s.voices, kUsual.voices));
}

float GameAudio::room_for_words(float seconds) {
    // Down fast, up slowly, or the music would rise between any two lines.
    quiet_ += ((reading ? 0.35f : 1.f) - quiet_) * (1 - exp(-seconds * (reading ? 10.f : 1.5f)));
    return min(hush_, quiet_);
}

void GameAudio::leave_match() {
    if (playing_) match_.end(), breathing_.end();
    playing_ = false;
}

void GameAudio::breathe(const Session& session, float seconds) {
    if (!kBreathingIsHeard) return;
    const auto woman = [&](int player) { return !kinds_.empty() && has_womans_voice(kinds_[hunter_of(kinds_, session.kit(player).outfit.hunter, player)].id); };
    runners_.clear();
    const Actor& me = session.me();
    const int number = session.own_number();
    if (me.alive && me.team == Team::kHunters) runners_.push_back({number, {}, me.breath, me.winded, true, woman(number)});
    for (const Client::Figure& f : session.hunters()) runners_.push_back({f.player, f.position + float3(0, kHunterEye - 0.1f, 0), f.breath, f.winded, false, woman(f.player)});
    breathing_.update(runners_, seconds);
}

void GameAudio::in_menus(const Settings& settings, float seconds) {
    leave_match();
    testing_ = max(0, testing_ - seconds);
    // Music makes room for the test whistle.
    set_levels(settings, 1, min(room_for_words(seconds), testing_ > 0 ? 0.25f : 1));
    voices_.listen(ears_of(settings, {}, 0, 0), nullptr, seconds);
    music_.update(music_waits ? Music::Scene::kSilence : Music::Scene::kMenu, 0);
}

void GameAudio::talk(const Settings& settings, Session& session, bool held, float seconds) {
    for (const Talk& t : session.heard()) theirs_.hear(t);
    theirs_.update(seconds);
    hush_ += ((theirs_.speaking() ? 0.5f : 1.f) - hush_) * (1 - exp(-seconds * 6));
    said_.clear();
    mine_.update(TeamVoice(settings.team_voice), held, seconds, said_);
    for (const Talk& t : said_) session.talk(t);
}

void GameAudio::in_match(const Settings& settings, const Session& session, float seconds) {
    testing_ = max(0, testing_ - seconds);
    if (!session.has_picture()) return in_menus(settings, seconds);
    if (!playing_ || map_.rules.id != session.map().id) {
        std::string problem;
        MapFile file;
        if (!find_map(content_, session.map().id, file, problem)) file = {};
        file.rules.id = session.map().id;
        match_.end();
        map_ = std::move(file);
        match_.begin(map_);
        playing_ = true;
    }
    const Session::Camera& c = session.camera();
    voices_.listen(ears_of(settings, c.at, c.yaw, c.pitch), &session.solids(), seconds);
    match_.soften_flashes = settings.soften_flashes;
    hunters_.clear();
    for (const Client::Figure& f : session.hunters()) hunters_.push_back({f.player, f.position, length(f.velocity), f.sliding, f.grounded});
    if (const Actor& me = session.me(); me.alive && me.team == Team::kHunters)
        hunters_.push_back({session.own_number(), me.motion.position, length(me.motion.velocity), me.slide_for > 0, me.motion.grounded});
    match_.update({session.hud(), session.events(), session.solids(), map_, c.at, c.yaw, c.pitch, session.own_number(), session.me().motion.position, session.frenzy(), hunters_}, seconds);
    breathe(session, seconds);
    set_levels(settings, match_.beds(), min(match_.music_level() * room_for_words(seconds), testing_ > 0 ? 0.25f : 1));
}

void GameAudio::interface(const MenuSounds::Frame& frame, float seconds) {
    for (const MenuSounds::Sound& s : menus_.update(frame, seconds)) interface(s.name, s.take, s.db);
    for (const Request& r : frame.asked)
        if (r.what == Request::What::kTestWhistle) test_whistle();
}

void GameAudio::interface(std::string_view name, int take, float db) {
    voices_.play(MenuSounds::id_of(name), {.db = db, .take = take});
}

void GameAudio::test_whistle() {
    if (testing_ > 0) return;
    // Left, ahead, right, behind, above: once around.
    static const struct {
        const char* id;
        float3 at;                               // To the right, up, back.
    } calls[] = {{"whistles/yoo-hoo", {-4, 0, 0}}, {"whistles/fweet-fweet", {0, 0, -4}}, {"whistles/over-here", {4, 0, 0}}, {"whistles/fweeoo-whit", {0, 0, 4}}, {"whistles/yoo-hoo", {0, 4, -1}}};
    const Ears& e = voices_.ears();
    const float3 right = {cos(e.yaw), 0, -sin(e.yaw)}, back = {sin(e.yaw), 0, cos(e.yaw)};
    float after = 0;
    for (const auto& c : calls) {
        voices_.play_at(c.id, e.at + right * c.at.x + float3(0, c.at.y, 0) + back * c.at.z, {.after = after + 0.01f});
        after += 1.3f;
    }
    testing_ = after;
}

}  // namespace ph
