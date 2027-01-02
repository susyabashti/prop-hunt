// The player's account on our servers, from this computer's side. It asks the service in services/lobby for everything, one
// thing after the other, and never decides by itself what the player owns.
#pragma once
#include <deque>
#include <functional>
#include <memory>
#include <string>

#include "core/json.h"
#include "network/lobby_service.h"
#include "progress/progress.h"
#include "ui/account_state.h"
#include "ui/interface.h"

namespace ph {

class OurAccount {
public:
    // `kept` is what `keep` got the last time on this computer, and empty for somebody new. It has the key to the account, so
    // the platform has to put it where no other user of this computer can read it.
    OurAccount(OurAccount&&) = delete;
    OurAccount(LobbyService service, const std::string& kept, std::function<void(const std::string& kept)> keep);

    static Progress progress_in(const std::string& kept);  // What the player owned then. Nothing for somebody new.

    void update(float seconds);
    const AccountState& state() const { return state_; }
    void wish(AccountWish what, const std::string& text = {});
    // For what the player earned, such as "keep 1". See `wishes` in services/lobby/progress.go.
    void order(const std::string& what);
    // A round of an official match has ended, so the service will soon have paid for it.
    void round_over();

    const std::string& key() const { return key_; }
    // Whenever the service has said something new about what the player owns. Not while it has yet to hear of something
    // that they just did.
    bool take_progress(Progress& progress);

    // --- Between the account, the match and the screens ---
    // Once per frame, after the match has moved on and before the screens are drawn. True when the player owns other things
    // than before, so what they chose to wear may have changed.
    bool keep_up(float seconds, MatchFlow& flow, Interface& ui);
    void answer(const Request& request);         // The ones that are about the account. It leaves the others alone.
    bool used() const { return bool(service_); }  // This game knows servers of ours.

private:
    struct Job {
        enum class Kind { kLook, kArrive, kChange, kOrder, kCode, kHistory, kDelete } kind;
        std::string path, more;              // `more` is what to say besides the key.
        bool rescue = false;
    };
    void begin(Job job);
    void hear(const Job& job, const HttpAnswer& answer);
    void learn(const Json& account);
    void forget(std::string why);
    void keep() const;
    bool orders_left() const;

    struct Mail;
    LobbyService service_;
    std::function<void(const std::string&)> keep_;
    AccountState state_;
    std::string key_, progress_;
    bool fresh_ = false;                     // progress_ has not been taken.
    std::deque<Job> jobs_;                   // The first one is on its way, if asked_.
    bool asked_ = false;
    std::shared_ptr<Mail> mail_;
    float since_look_ = 1e9f;
    float pay_wait_ = -1, pay_next_ = 0;     // Seconds since the round ended, or below 0.
};

}  // namespace ph
