#include "audio/sound_bank.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iterator>

#include "core/json.h"

namespace ph {
namespace {

bool read_file(const std::string& path, std::vector<uint8_t>& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    out.assign(std::istreambuf_iterator<char>(in), {});
    return true;
}

bool find_bus(const std::string& name, Bus& out) {
    static const std::pair<const char*, Bus> names[] = {{"whistle", Bus::kWhistles}, {"steps", Bus::kSteps}, {"weapons", Bus::kWeapons}, {"impacts", Bus::kImpacts}, {"hits", Bus::kHits},
                                                        {"world", Bus::kWorld}, {"ambience", Bus::kPlaces}, {"music", Bus::kMusic}, {"interface", Bus::kInterface}};
    for (const auto& [n, bus] : names)
        if (name == n) return out = bus, true;
    return false;
}

}  // namespace

float from_db(float decibels) { return std::pow(10.f, decibels / 20); }

SoundBank::~SoundBank() {
    stop_ = true;
    wait();
}

bool SoundBank::open(const std::string& folder, std::string& error) {
    std::vector<uint8_t> bytes;
    const std::string list = folder + "/sounds.json";
    if (!read_file(list, bytes)) return error = list + " is missing", false;
    Json json;
    if (!Json::parse({reinterpret_cast<const char*>(bytes.data()), bytes.size()}, json, error)) return error = list + ": " + error, false;
    if (json["format"].as_index() != 1) return error = list + " has a format this version cannot read", false;
    for (const Json& j : json["sounds"].items) {
        Sound s;
        s.id = j["id"].text;
        for (const Json& f : j["files"].items) s.files.push_back(f.text);
        if (s.id.empty() || s.files.empty()) return error = list + ": a sound needs an id and at least one file", false;
        if (!find_bus(j["bus"].text, s.bus)) return error = list + ": " + s.id + " has the unknown bus " + j["bus"].text, false;
        s.gain = from_db(j["gain"].as_float(0));
        s.reach.near = std::max(j["near"].as_float(1.5f), 0.1f);
        s.reach.far = std::max(j["far"].as_float(40), s.reach.near + 0.1f);
        s.reach.falls = std::clamp(j["falls"].as_float(0.85f), 0.f, 2.f);
        s.reach.walls = std::clamp(j["walls"].as_float(1), 0.f, 1.f);
        s.pitch = std::clamp(j["pitch"].as_float(0), 0.f, 0.5f);
        s.priority = int(j["priority"].as_float(5));
        s.lead = std::clamp(j["lead"].as_float(0), 0.f, 1.f);
        s.loop = j["loop"].as_bool(false);
        s.placed = j["placed"].as_bool(true);
        first_file_.push_back(int(files_.size()));
        for (const std::string& f : s.files) {
            files_.push_back(std::make_unique<File>());
            files_.back()->path = folder + "/" + f + ".ogg";
            order_.push_back(int(files_.size()) - 1);
        }
        sounds_.push_back(std::move(s));
    }
    if (sounds_.empty()) return error = list + " has no sounds", false;
    for (int i = 0; i < int(sounds_.size()); ++i) by_name_.push_back(i);
    std::sort(by_name_.begin(), by_name_.end(), [&](int a, int b) { return sounds_[size_t(a)].id < sounds_[size_t(b)].id; });

    // What the first screen needs comes first, and the rest of the music last.
    std::vector<int> rank(files_.size());
    for (size_t i = 0; i < sounds_.size(); ++i) {
        const Sound& s = sounds_[i];
        const int r = s.bus == Bus::kInterface ? 0 : s.id == "music/menu" ? 1 : s.bus == Bus::kMusic ? 4 : s.bus == Bus::kPlaces ? 3 : 2;
        for (size_t f = 0; f < s.files.size(); ++f) rank[size_t(first_file_[i]) + f] = r;
    }
    std::stable_sort(order_.begin(), order_.end(), [&](int a, int b) { return rank[size_t(a)] < rank[size_t(b)]; });
    const int hands = std::clamp(int(std::thread::hardware_concurrency()) - 2, 1, 4);
    for (int i = 0; i < hands; ++i) loaders_.emplace_back([this] { load_files(); });
    return true;
}

void SoundBank::load_files() {
    std::vector<uint8_t> bytes;
    while (!stop_) {
        const size_t n = next_++;
        if (n >= order_.size()) return;
        File& f = *files_[size_t(order_[n])];
        auto clip = std::make_unique<SoundClip>();
        std::string error = "is missing";
        if (read_file(f.path, bytes) && decode_clip(bytes, *clip, error)) {
            f.clip = std::move(clip);
            f.ready.store(f.clip.get(), std::memory_order_release);
        } else {
            f.problem = f.path + " " + error;
        }
        ++done_;
    }
}

void SoundBank::wait() {
    for (std::thread& t : loaders_) t.join();
    loaders_.clear();
}

std::string SoundBank::problem() const {
    if (loaded() < 1) return {};
    for (const auto& f : files_)
        if (!f->problem.empty()) return f->problem;
    return {};
}

float SoundBank::loaded() const { return files_.empty() ? 0 : float(done_.load()) / float(files_.size()); }

int SoundBank::find(std::string_view id) const {
    const auto at = std::lower_bound(by_name_.begin(), by_name_.end(), id, [&](int a, std::string_view b) { return sounds_[size_t(a)].id < b; });
    return at != by_name_.end() && sounds_[size_t(*at)].id == id ? *at : -1;
}

const SoundClip* SoundBank::clip(int sound, int take) const {
    if (sound < 0 || sound >= int(sounds_.size()) || take < 0 || take >= int(sounds_[size_t(sound)].files.size())) return nullptr;
    return files_[size_t(first_file_[size_t(sound)] + take)]->ready.load(std::memory_order_acquire);
}

void SoundBank::put(int sound, int take, SoundClip clip) {
    File& f = *files_[size_t(first_file_[size_t(sound)] + take)];
    f.clip = std::make_unique<SoundClip>(std::move(clip));
    f.ready.store(f.clip.get(), std::memory_order_release);
}

}  // namespace ph
