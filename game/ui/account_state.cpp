#include "ui/account_state.h"

#include <algorithm>
#include <chrono>

namespace ph {

std::string AccountState::full_name() const {
    const std::string digits = std::to_string(number);
    return name + " #" + std::string(4 - std::min<size_t>(digits.size(), 4), '0') + digits;
}

std::string date_words(long long seconds) {
    static const char* const months[] = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};
    const std::chrono::year_month_day d{std::chrono::floor<std::chrono::days>(std::chrono::sys_seconds(std::chrono::seconds(seconds)))};
    return std::to_string(unsigned(d.day())) + " " + months[unsigned(d.month()) - 1] + " " + std::to_string(int(d.year()));
}

}  // namespace ph
