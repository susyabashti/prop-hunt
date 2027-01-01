#include "network/account.h"

#include <algorithm>
#include <chrono>
#include <mutex>
#include <optional>

#include "core/json.h"
#include "progress/ledger.h"
#include "ui/owned.h"

namespace ph {
namespace {

constexpr float kLookEvery = 60, kTryEvery = 15;  // Seconds. The service counts who is online by this.
constexpr float kPayFirst = 0.4f, kPayLongest = 90;

std::string line_of(std::string_view& text) {
    const size_t end = std::min(text.find('\n'), text.size());
    const std::string line(text.substr(0, end));
    text.remove_prefix(std::min(end + 1, text.size()));
    return line;
}

std::string without_spaces(const std::string& text) {
    std::string out;
    for (const char c : text)
        if (c != ' ' && c != '-' && c != '\n' && c != '\t' && c != '\r') out += c;
    return out;
}

long long whole(const Json& j) { return j.kind == Json::Kind::kNumber ? (long long)(j.number) : 0; }

}  // namespace

struct OurAccount::Mail {
    std::mutex mutex;
    std::optional<HttpAnswer> answer;
};

OurAccount::OurAccount(LobbyService service, const std::string& kept, std::function<void(const std::string&)> keep) : service_(std::move(service)), keep_(std::move(keep)) {
    if (!service_) return;
    service_.key = [this] { return key_; };
    std::string_view rest = kept;
    key_ = line_of(rest);
    state_.link = key_.empty() ? AccountState::Link::kNew : AccountState::Link::kAway;  // Until they answer.
    fresh_ = true;  // For somebody new, that they own nothing yet.
    if (key_.empty()) return;
    state_.name = line_of(rest);
    state_.number = std::atoi(line_of(rest).c_str());
    progress_ = rest;
}

Progress OurAccount::progress_in(const std::string& kept) {
    Progress out;
    std::string_view rest = kept;
    for (int i = 0; i < 3; ++i) line_of(rest);    // The key, the name and its number.
    read_ledger(rest, out);
    return out;
}

void OurAccount::keep() const {
    if (keep_) keep_(key_.empty() ? std::string() : key_ + "\n" + state_.name + "\n" + std::to_string(state_.number) + "\n" + progress_);
}

bool OurAccount::orders_left() const {
    return std::any_of(jobs_.begin(), jobs_.end(), [](const Job& j) { return j.kind == Job::Kind::kOrder; });
}

bool OurAccount::take_progress(Progress& progress) {
    if (!fresh_ || orders_left()) return false;
    fresh_ = false;
    const bool everything = progress.everything;
    progress = {};
    read_ledger(progress_, progress);
    progress.everything = everything;
    return true;
}

void OurAccount::begin(Job job) {
    if (job.kind != Job::Kind::kLook) state_.problem.clear();
    jobs_.push_back(std::move(job));
}

void OurAccount::order(const std::string& what) {
    if (!key_.empty()) begin({Job::Kind::kOrder, "/v1/me/do", ",\"do\":" + json_text(what)});
}

void OurAccount::round_over() {
    if (!key_.empty()) pay_wait_ = 0, pay_next_ = kPayFirst;
}

void OurAccount::wish(AccountWish what, const std::string& text) {
    using K = Job::Kind;
    if (!service_) return;
    if (key_.empty() && what != AccountWish::kMake && what != AccountWish::kUseCode) return;
    switch (what) {
        case AccountWish::kMake:
            if (key_.empty() && jobs_.empty()) begin({K::kArrive, "/v1/accounts", ",\"name\":" + json_text(text)});
            break;
        case AccountWish::kUseCode:
            if (key_.empty() && jobs_.empty()) begin({K::kArrive, "/v1/accounts", ",\"code\":" + json_text(without_spaces(text))});
            break;
        case AccountWish::kRename: begin({K::kChange, "/v1/me/name", ",\"name\":" + json_text(text)}); break;
        case AccountWish::kMacCode: begin({K::kCode, "/v1/me/mac", ""}); break;
        case AccountWish::kRescueCode: begin({K::kCode, "/v1/me/rescue", "", true}); break;
        case AccountWish::kOnlyThisMac: begin({K::kChange, "/v1/me/other-macs", ""}); break;
        case AccountWish::kHistory: begin({K::kHistory, "/v1/me/matches", ""}); break;
        case AccountWish::kMeetAgain: begin({K::kChange, "/v1/me/meet-again", ",\"name\":" + json_text(text)}); break;
        case AccountWish::kDelete: begin({K::kDelete, "/v1/me/delete", ""}); break;
        case AccountWish::kTryAgain: since_look_ = 1e9f; break;
        case AccountWish::kForgetCodes: state_.mac_code.clear(), state_.rescue_code.clear(), state_.mac_code_seconds = 0; break;
    }
}

void OurAccount::update(float seconds) {
    if (!service_) return;
    if (!state_.mac_code.empty() && (state_.mac_code_seconds -= seconds) <= 0) state_.mac_code.clear();
    since_look_ += seconds;
    if (asked_) {
        std::optional<HttpAnswer> answer;
        {
            const std::lock_guard lock(mail_->mutex);
            answer.swap(mail_->answer);
        }
        if (answer) {
            asked_ = false;
            const Job job = std::move(jobs_.front());
            jobs_.pop_front();
            hear(job, *answer);
        }
    }
    if (pay_wait_ >= 0) {
        pay_wait_ += seconds;
        // Soon at first, and then less and less often.
        if (pay_wait_ >= pay_next_ && jobs_.empty()) {
            pay_next_ = pay_wait_ * 2;
            jobs_.push_back({Job::Kind::kLook, "/v1/me", ""});
        }
        if (pay_wait_ > kPayLongest) pay_wait_ = -1;
    }
    if (!key_.empty() && jobs_.empty() && since_look_ >= (state_.link == AccountState::Link::kAway ? kTryEvery : kLookEvery)) jobs_.push_back({Job::Kind::kLook, "/v1/me", ""});
    if (!asked_ && !jobs_.empty()) {
        asked_ = true;
        mail_ = std::make_shared<Mail>();
        const Job& job = jobs_.front();
        service_.post(service_.url + job.path, who_asks(service_) + job.more + "}", [mail = mail_](HttpAnswer answer) {
            const std::lock_guard lock(mail->mutex);
            mail->answer = std::move(answer);
        });
        if (job.kind == Job::Kind::kLook) since_look_ = 0;
    }
    state_.ordering = orders_left(), state_.paying = pay_wait_ >= 0;
    state_.busy = std::any_of(jobs_.begin(), jobs_.end(), [](const Job& j) { return j.kind != Job::Kind::kLook && j.kind != Job::Kind::kOrder; });
}

// This computer has no account any more, or not yet.
void OurAccount::forget(std::string why) {
    key_.clear(), progress_.clear(), jobs_.clear();
    const int online = state_.online, playing = state_.playing;
    state_ = {.link = AccountState::Link::kNew, .online = online, .playing = playing, .problem = std::move(why)};
    fresh_ = true;  // Nothing is owned.
    pay_wait_ = -1;
    keep();
}

void OurAccount::hear(const Job& job, const HttpAnswer& answer) {
    using K = Job::Kind;
    Json said;
    std::string error;
    const bool good = (answer.status == 200 || answer.status == 201) && Json::parse(answer.body, said, error);
    if (answer.status == 0 || (!good && (answer.status >= 500 || answer.status < 300))) {
        // What the player did in the meantime is not known there. So it is as if it had not happened.
        if (orders_left() || job.kind == K::kOrder) fresh_ = true;
        std::erase_if(jobs_, [](const Job& j) { return j.kind != K::kLook; });
        state_.unanswered = true;
        if (!key_.empty()) state_.link = AccountState::Link::kAway;
        if (job.kind != K::kLook) state_.problem = words_for(answer.status == 200 || answer.status == 201 ? HttpAnswer{500, ""} : answer);
        return;
    }
    state_.unanswered = state_.unknown_copy = false;
    if (!key_.empty()) state_.link = AccountState::Link::kHere;
    if (!good) {
        Json::parse(answer.body, said, error);
        const std::string& what = said["error"].text;
        if (what == "unknown_copy") {
            if (orders_left() || job.kind == K::kOrder) fresh_ = true;  // None of that counts.
            jobs_.clear();
            state_.unknown_copy = true;
        } else if (job.kind == K::kArrive) {
            state_.problem = what == "no_account" ? "This code does not work. Codes for another Mac last ten minutes, and work once." : what == "bad_name" ? "A name has 2 to 14 letters, digits and spaces." : words_for(answer);
        } else if (what == "no_account") {
            forget("This Mac is no longer connected to your account.");
        } else if (job.kind == K::kOrder) {
            fresh_ = true;                   // The service knows better what there is.
            std::erase_if(jobs_, [](const Job& j) { return j.kind == K::kOrder; });
            jobs_.push_back({K::kLook, "/v1/me", ""});
        } else if (job.kind != K::kLook) {
            state_.problem = what == "bad_name" ? "A name has 2 to 14 letters, digits and spaces." : what == "not_now" ? "You can change your name once a day." : words_for(answer);
        }
        return;
    }
    switch (job.kind) {
        case K::kArrive:
            key_ = said["key"].text;
            state_ = {.link = AccountState::Link::kHere};
            [[fallthrough]];
        case K::kLook:
        case K::kChange:
        case K::kOrder: learn(said); break;
        case K::kCode:
            if (job.rescue) state_.rescue_code = said["code"].text, state_.has_rescue = true;
            else state_.mac_code = said["code"].text, state_.mac_code_seconds = float(whole(said["seconds"]));
            break;
        case K::kHistory: {
            const auto text_of = [](const Json& j) { return j.text; };
            const Json& n = said["numbers"];
            const auto number = [&](const char* name) { return int(whole(n[name])); };
            state_.numbers = {number("matches"), number("won"), number("rounds"), number("hidings"), number("survived"), number("catches"), number("hidden"), number("longest_hidden"), text_of(n["map"]), text_of(n["disguise"])};
            state_.matches.clear();
            for (const Json& m : said["matches"].items) {
                PlayedMatch p{m["map"].text, whole(m["ended"]), int(whole(m["seconds"])), m["over"].as_bool(false), m["won"].as_bool(false), int(whole(m["our_wins"])), int(whole(m["their_wins"])), int(whole(m["catches"])), int(whole(m["hidden"])), int(whole(m["xp"])), {}};
                for (const Json& w : m["with"].items) p.with.push_back(w.text);
                state_.matches.push_back(std::move(p));
            }
            state_.has_history = true;
            break;
        }
        case K::kDelete: forget({}); break;
    }
}

bool OurAccount::keep_up(float seconds, MatchFlow& flow, Interface& ui) {
    if (!used()) return false;
    update(seconds);
    // What a round paid is up to the service. It hears that from the match server and not from here.
    const std::vector<RoundDeeds> done = flow.take_deeds();
    if (!done.empty() && flow.pays()) round_over();
    flow.menu().account = state_;
    flow.menu().today = int(std::chrono::floor<std::chrono::days>(std::chrono::system_clock::now()).time_since_epoch().count());  // The same day for everybody, as it is there.
    flow.call_player(key_.empty() ? std::string() : state_.full_name());
    if (!take_progress(ui.progress)) return false;
    take_off_unowned(ui.profile, ui.progress, ui.hunter_kinds);
    return true;
}

void OurAccount::answer(const Request& r) {
    if (r.what == Request::What::kOrder) order(r.text);
    if (r.what == Request::What::kAccount) wish(AccountWish(r.value), r.text);
}

void OurAccount::learn(const Json& a) {
    state_.name = a["name"].text, state_.number = int(whole(a["number"])), state_.made = whole(a["made"]);
    state_.macs = int(whole(a["macs"])), state_.has_rescue = a["rescue"].as_bool(false);
    state_.no_voice_until = whole(a["no_voice_until"]), state_.banned_until = whole(a["banned_until"]), state_.ban_reason = a["ban_reason"].text;
    state_.online = int(whole(a["online"])), state_.playing = int(whole(a["playing"])), state_.strangers = a["strangers"].as_bool(false);
    state_.avoided.clear();
    for (const Json& name : a["avoided"].items) state_.avoided.push_back(name.text);
    if (const std::string& text = a["progress"].text; text != progress_) {
        progress_ = text, fresh_ = true;
        pay_wait_ = -1;                      // That was it, if it was waited for.
    }
    keep();
}

}  // namespace ph
