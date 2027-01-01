#include "network/lobby_service.h"

#include <mutex>
#include <optional>

#include "core/json.h"
#include "net/protocol.h"
#include "network/invite.h"
#include "network/socket_link.h"
#include "sim/map_file.h"

namespace ph {
namespace {

constexpr size_t kLetters = 6;

const char* words_for(int status) {
    switch (status) {
        case 0: return "Our servers do not answer. Check your internet connection.";
        case 404: return "There is no lobby with this code. Ask your friend for a new one.";
        case 409: return "Your game and our servers have different versions. Update the game to play online.";
        case 429: return "That were too many tries. Wait a minute, then try again.";
        case 503: return "All our servers are full. Try again in a few minutes.";
        default: return "Our servers have a problem. Try again in a few minutes.";
    }
}

// False unless the text holds exactly as many bytes as a pass has.
bool read_base64(std::string_view text, Pass& out) {
    while (text.ends_with('=')) text.remove_suffix(1);
    if (text.size() != (out.size() * 8 + 5) / 6) return false;
    uint32_t bits = 0;
    int held = 0;
    size_t n = 0;
    for (const char c : text) {
        const int v = c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52 : c == '+' ? 62 : c == '/' ? 63 : -1;
        if (v < 0) return false;
        bits = bits << 6 | uint32_t(v);
        held += 6;
        if (held >= 8) held -= 8, out[n++] = uint8_t(bits >> held);
    }
    return true;
}

// Waits for the pass, and is a connection to the match server from then on.
class LinkWithPass : public ClientLink {
public:
    LinkWithPass(const LobbyService& service, const std::string& path, const std::string& ask, std::shared_ptr<OnlineLobby> lobby) : lobby_(std::move(lobby)) {
        service.post(service.url + path, ask, [mail = mail_, url = service.url](HttpAnswer answer) {
            // Asking the network for an address may take a moment, so it happens here, where nobody waits.
            const auto address = answer.status == 201 ? address_of(url) : std::nullopt;
            const std::lock_guard lock(mail->mutex);
            mail->answer = std::move(answer), mail->service_at = address;
        });
    }

    State state() const override { return link_ ? link_->state() : why_.empty() ? State::kConnecting : State::kClosed; }
    std::string why_closed() const override { return link_ ? link_->why_closed() : why_; }
    bool gone() const override { return gone_; }
    void receive(std::vector<Bytes>& out) override {
        if (!link_ && why_.empty()) look();
        if (link_) link_->receive(out);
    }
    void send(const Bytes& bytes, Delivery delivery) override {
        if (link_) link_->send(bytes, delivery);
    }
    void flush() override {
        if (link_) link_->flush();
    }
    int ping_ms() const override { return link_ ? link_->ping_ms() : 0; }

private:
    void look() {
        std::optional<HttpAnswer> answer;
        std::optional<std::array<uint8_t, 4>> service_at;
        {
            const std::lock_guard lock(mail_->mutex);
            answer.swap(mail_->answer);
            service_at = mail_->service_at;
        }
        if (!answer) return;
        lobby_->unreachable = answer->status == 0;
        if (answer->status != 201) {
            why_ = words_for(answer->status);
            gone_ = answer->status == 404 || answer->status == 409;
            return;
        }
        Json way;
        std::string error;
        Pass pass;
        const bool whole = Json::parse(answer->body, way, error) && read_base64(way["pass"].text, pass);
        const std::string code = short_code(way["code"].text);
        // While the match runs beside the service, it is where the service was found. The address in the pass can be wrong for
        // this machine: in a private network such as Tailscale, a friend may know the same server by another one.
        if (way["beside"].as_bool(false) && service_at) pass = SocketClient::redirected(pass, *service_at);
        if (whole && !code.empty()) link_ = SocketClient::open(pass);
        if (!link_) {
            why_ = words_for(500);
            return;
        }
        lobby_->code = code;
        lobby_->link = way["link"].text;
    }

    struct Mail {
        std::mutex mutex;
        std::optional<HttpAnswer> answer;
        std::optional<std::array<uint8_t, 4>> service_at;
    };
    std::shared_ptr<Mail> mail_ = std::make_shared<Mail>();  // Outlives this if the answer comes late.
    std::shared_ptr<OnlineLobby> lobby_;
    std::unique_ptr<SocketClient> link_;
    std::string why_;
    bool gone_ = false;
};

std::string join_path(const std::string& code) { return "/v1/lobbies/" + code + "/passes"; }
std::string version_only() { return "{\"version\":" + std::to_string(kProtocol) + "}"; }

}  // namespace

std::string short_code(const std::string& typed) {
    std::string code;
    for (char c : typed) {
        if (c == ' ' || c == '-' || c == '\n' || c == '\t' || c == '\r') continue;
        if (c >= 'a' && c <= 'z') c = char(c - 'a' + 'A');
        if (c == 'O') c = '0';
        if (c == 'I' || c == 'L') c = '1';
        if (c == 'U' || !((c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z')) || code.size() == kLetters) return {};
        code += c;
    }
    return code.size() == kLetters ? code : std::string();
}

WayOnline open_lobby(const LobbyService& service, MapId map, int team_size) {
    const auto lobby = std::make_shared<OnlineLobby>();
    const std::string ask = "{\"version\":" + std::to_string(kProtocol) + ",\"map\":\"" + map_folder(map) + "\",\"team_size\":" + std::to_string(team_size) + "}";
    // The first connection opens the lobby. After a dropped one there is a lobby to come back to.
    return {[service, ask, lobby]() -> std::unique_ptr<ClientLink> {
                if (lobby->code.empty()) return std::make_unique<LinkWithPass>(service, "/v1/lobbies", ask, lobby);
                return std::make_unique<LinkWithPass>(service, join_path(lobby->code), version_only(), lobby);
            },
            lobby};
}

WayOnline join_lobby(const LobbyService& service, const std::string& typed) {
    const std::string code = short_code(typed);
    if (code.empty()) return {};
    const auto lobby = std::make_shared<OnlineLobby>();
    return {[service, code, lobby] { return std::make_unique<LinkWithPass>(service, join_path(code), version_only(), lobby); }, lobby};
}

}  // namespace ph
