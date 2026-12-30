// Just enough HTTP to reach a lobby service on this machine. The game itself uses what its platform has, over HTTPS.
#pragma once
#include <arpa/inet.h>
#include <netdb.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <string>
#include <thread>

#include "network/lobby_service.h"

inline ph::HttpAnswer plain_post(const std::string& url, const std::string& json) {
    const size_t host = url.find("://") + 3, slash = url.find('/', host), colon = url.find(':', host);
    sockaddr_in to = {};
    to.sin_family = AF_INET;
    to.sin_port = htons(uint16_t(std::atoi(url.c_str() + colon + 1)));
    inet_pton(AF_INET, url.substr(host, colon - host).c_str(), &to.sin_addr);
    const int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) return {};
    ph::HttpAnswer answer;
    if (connect(s, reinterpret_cast<sockaddr*>(&to), sizeof to) == 0) {
        const std::string ask = "POST " + url.substr(slash) + " HTTP/1.0\r\nHost: test\r\nContent-Type: application/json\r\nContent-Length: " + std::to_string(json.size()) + "\r\n\r\n" + json;
        if (send(s, ask.data(), ask.size(), 0) == ssize_t(ask.size())) {
            std::string all;
            char part[4096];
            for (ssize_t n; (n = recv(s, part, sizeof part, 0)) > 0;) all.append(part, size_t(n));
            const size_t body = all.find("\r\n\r\n");
            if (all.starts_with("HTTP/1.") && body != std::string::npos) answer = {std::atoi(all.c_str() + 9), all.substr(body + 4)};
        }
    }
    close(s);
    return answer;
}

inline ph::HttpPost plain_http() {
    return [](const std::string& url, const std::string& json, std::function<void(ph::HttpAnswer)> done) {
        std::thread([url, json, done = std::move(done)] { done(plain_post(url, json)); }).detach();
    };
}
