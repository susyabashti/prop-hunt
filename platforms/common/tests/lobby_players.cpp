// Friends who meet through a real lobby service, over real sockets, with the same code as in the app. The tests of the
// service run this: services/lobby/players_test.go. By hand: lobby_players http://127.0.0.1:8080 content
#include <chrono>
#include <thread>

#include "network/services.h"
#include "plain_http.h"
#include "tests/check.h"

using namespace ph;

namespace {

using What = Request::What;

struct Person {
    MatchFlow flow;
    Profile profile;
    ControlState controls;

    Person(const std::string& url, const std::string& content, const char* name) : flow(online_services(content, name, {url, plain_http()})) {
        profile.team_size = 4;
        profile.maps = 1 << int(MapId::kVillage);
    }
    const MenuState& menu() const { return flow.menu(); }
    void ask(What what, int value = 0, const std::string& text = {}) { flow.answer({what, value, text}, profile); }
    void frame() {
        flow.map_on_show(flow.wanted_map(profile));
        flow.update(1.f / 60, controls, profile);
    }
    int people() const {
        int count = 0;
        for (const auto* team : {&menu().hunters, &menu().props})
            for (const MenuPlayer& p : *team) count += !p.bot;
        return count;
    }
};

using Group = std::vector<Person*>;

template <class Until>
bool wait(double seconds, const Group& people, const Until& until) {
    using Clock = std::chrono::steady_clock;
    const auto began = Clock::now();
    for (auto next = began; std::chrono::duration<double>(Clock::now() - began).count() < seconds;) {
        if (until()) return true;
        for (Person* p : people) p->frame();
        next += std::chrono::microseconds(16667);
        std::this_thread::sleep_until(next);
    }
    return until();
}

bool playing(const Person& p) { return p.flow.session() != nullptr; }

void friends(const std::string& url, const std::string& content) {
    Person ada(url, content, "Ada"), grace(url, content, "Grace"), kit(url, content, "Kit"), june(url, content, "June");
    ada.ask(What::kHostMatch);
    CHECK(ada.menu().opening && ada.menu().online, "nothing says that the lobby is being opened");
    ada.ask(What::kInvite);  // Pressing again must not open a second one.
    CHECK(wait(30, {&ada}, [&] { return ada.menu().in_lobby || !ada.menu().problem.empty(); }) && ada.menu().problem.empty(), "no lobby: %s", ada.menu().problem.c_str());
    const std::string code = ada.menu().invite_code;
    CHECK(code.size() == 6 && ada.menu().invite_link == url + "/j/" + code, "the code is '%s' and the link '%s'", code.c_str(), ada.menu().invite_link.c_str());
    if (code.size() != 6) return;

    // However they type it.
    std::string typed = code.substr(0, 3) + "-" + code.substr(3) + " ";
    for (char& c : typed) c = char(std::tolower(c));
    grace.ask(What::kJoinMatch, 0, typed), kit.ask(What::kJoinMatch, 0, code), june.ask(What::kJoinMatch, 0, code);
    const Group all = {&ada, &grace, &kit, &june};
    CHECK(wait(10, all, [&] {
              for (const Person* p : all)
                  if (!p->menu().in_lobby || p->people() != 4) return false;
              return true;
          }), "they do not all see each other: %d, %d, %d, %d", ada.people(), grace.people(), kit.people(), june.people());
    CHECK(june.menu().invite_code == code && !june.menu().invite_link.empty(), "a guest cannot invite others");

    Person stranger(url, content, "Stranger");
    stranger.ask(What::kJoinMatch, 0, code == "000000" ? "111111" : "000000");
    CHECK(wait(5, {&ada, &stranger}, [&] { return !stranger.menu().problem.empty(); }) && stranger.menu().problem.find("no lobby") != std::string::npos, "a wrong code: '%s'", stranger.menu().problem.c_str());

    for (Person* p : all) p->ask(What::kReady, 1);
    CHECK(wait(15, all, [&] { return playing(ada) && playing(grace) && playing(kit) && playing(june); }), "the match did not start");

    // Whoever opened the lobby goes, and the others play on.
    ada.ask(What::kLeaveMatch);
    const Group rest = {&grace, &kit, &june};
    CHECK(!wait(3, rest, [&] { return !playing(grace) || !playing(kit) || !playing(june); }), "the match ended when its opener left");
    if (!playing(kit)) return;

    // Kit's connection is gone for so long that both ends give up on it. Then Kit comes back to the same place.
    const int place = kit.flow.session()->my_number();
    CHECK(!wait(9.5, {&grace, &june}, [&] { return !playing(grace) || !playing(june); }), "the others were thrown out as well");
    CHECK(wait(3, rest, [&] { return kit.flow.hud().reconnecting; }), "Kit did not notice");
    CHECK(wait(15, rest, [&] { return playing(kit) && !kit.flow.hud().reconnecting; }), "Kit did not come back: %s", kit.menu().problem.c_str());
    if (playing(kit)) CHECK(kit.flow.session()->my_number() == place, "Kit came back as somebody else");
    for (Person* p : rest) p->ask(What::kLeaveMatch);
}

// Somewhere without the internet, friends still meet on their own network.
void without_servers(const std::string& content) {
    Person ada("http://127.0.0.1:9", content, "Ada"), grace("http://127.0.0.1:9", content, "Grace");
    ada.ask(What::kHostMatch);
    CHECK(wait(20, {&ada}, [&] { return ada.menu().in_lobby; }), "no lobby at home: %s", ada.menu().problem.c_str());
    CHECK(ada.menu().invite_code.size() == 29 && ada.menu().invite_link.empty() && !ada.flow.take_note().empty(), "the code is '%s'", ada.menu().invite_code.c_str());
    grace.ask(What::kJoinMatch, 0, ada.menu().invite_code);
    CHECK(wait(10, {&ada, &grace}, [&] { return grace.menu().in_lobby; }), "nobody can join at home: %s", grace.menu().problem.c_str());
    grace.ask(What::kJoinMatch, 0, "K7QF2M");
    CHECK(wait(5, {&grace}, [&] { return !grace.menu().problem.empty(); }) && grace.menu().problem.find("do not answer") != std::string::npos, "it says '%s'", grace.menu().problem.c_str());
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 3) return std::fprintf(stderr, "Usage: lobby_players URL CONTENT\n"), 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    without_servers(argv[2]);
    friends(argv[1], argv[2]);
    return report();
}
