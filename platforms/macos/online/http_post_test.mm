// Sends requests to a small server in this program, and to one that is not there.
#import <Foundation/Foundation.h>

#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

#include <memory>
#include <thread>

#import "online/http_post.h"
#include "tests/check.h"

using namespace ph;

namespace {

HttpAnswer ask(const HttpPost& post, const std::string& url, const std::string& json) {
    dispatch_semaphore_t arrived = dispatch_semaphore_create(0);
    auto got = std::make_shared<HttpAnswer>();
    post(url, json, [arrived, got](HttpAnswer answer) {
        *got = std::move(answer);
        dispatch_semaphore_signal(arrived);
    });
    CHECK(dispatch_semaphore_wait(arrived, dispatch_time(DISPATCH_TIME_NOW, 60 * NSEC_PER_SEC)) == 0, "no answer at all");
    return *got;
}

}  // namespace

int main() {
    const int listening = socket(AF_INET, SOCK_STREAM, 0);
    sockaddr_in at = {};
    at.sin_family = AF_INET;
    at.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    socklen_t size = sizeof at;
    if (bind(listening, reinterpret_cast<sockaddr*>(&at), sizeof at) || listen(listening, 1) || getsockname(listening, reinterpret_cast<sockaddr*>(&at), &size)) return perror("socket"), 1;
    const std::string url = "http://127.0.0.1:" + std::to_string(ntohs(at.sin_port)) + "/v1/lobbies", json = "{\"version\":15}";

    std::string asked;
    std::thread server([&] {
        const int s = accept(listening, nullptr, nullptr);
        char part[2048];
        while (!asked.ends_with(json)) {
            const ssize_t n = recv(s, part, sizeof part, 0);
            if (n <= 0) break;
            asked.append(part, size_t(n));
        }
        const std::string answer = "HTTP/1.1 409 Conflict\r\nContent-Length: 25\r\nConnection: close\r\n\r\n{\"error\":\"other_version\"}";
        send(s, answer.data(), answer.size(), 0);
        close(s);
    });
    const HttpPost post = system_http();
    const HttpAnswer answer = ask(post, url, json);
    server.join();
    close(listening);
    CHECK(answer.status == 409 && answer.body == "{\"error\":\"other_version\"}", "%d %s", answer.status, answer.body.c_str());
    CHECK(asked.starts_with("POST /v1/lobbies HTTP/1.1\r\n") && asked.find("Content-Type: application/json\r\n") != std::string::npos, "it asked: %s", asked.c_str());

    CHECK(ask(post, url, json).status == 0, "somebody answered who is not there");
    CHECK(ask(post, "", json).status == 0, "no address at all");
    return report();
}
