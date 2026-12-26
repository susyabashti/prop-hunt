#import "app/chip_watch.h"

#import <Foundation/Foundation.h>
#import <IOKit/IOKitLib.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <chrono>
#include <unistd.h>

namespace ph {

ChipWatch::ChipWatch() {
    look();
    // Programs come and go, and take their count with them. So look often.
    thread_ = std::thread([this] {
        while (!stop_) {
            std::this_thread::sleep_for(std::chrono::milliseconds(250));
            look();
        }
    });
}

ChipWatch::~ChipWatch() {
    stop_ = true;
    thread_.join();
}

void ChipWatch::look() {
    @autoreleasepool {
        std::lock_guard<std::mutex> hold(lock_);
        io_iterator_t chips = 0;
        if (IOServiceGetMatchingServices(kIOMainPortDefault, IOServiceMatching("IOAccelerator"), &chips) != KERN_SUCCESS) return;
        while (const io_object_t chip = IOIteratorNext(chips)) {
            io_iterator_t children = 0;
            if (IORegistryEntryGetChildIterator(chip, kIOServicePlane, &children) == KERN_SUCCESS) {
                while (const io_object_t child = IOIteratorNext(children)) {
                    NSString* who = CFBridgingRelease(IORegistryEntryCreateCFProperty(child, CFSTR("IOUserClientCreator"), kCFAllocatorDefault, 0));
                    NSArray* usage = CFBridgingRelease(IORegistryEntryCreateCFProperty(child, CFSTR("AppUsage"), kCFAllocatorDefault, 0));
                    uint64_t number = 0;
                    IORegistryEntryGetRegistryEntryID(child, &number);
                    IOObjectRelease(child);
                    if (![who isKindOfClass:NSString.class] || ![usage isKindOfClass:NSArray.class] || who.length == 0) continue;
                    int pid = 0;
                    sscanf(who.UTF8String, "pid %d", &pid);  // It reads "pid 426, WindowServer".
                    if (pid == getpid()) continue;
                    double used = 0;
                    for (NSDictionary* u in usage) used += [u[@"accumulatedGPUTime"] doubleValue] / 1e9;
                    const auto [known, is_new] = clients_.try_emplace(number);
                    Client& c = known->second;
                    if (is_new) {
                        const NSRange comma = [who rangeOfString:@", "];
                        c.program = (comma.location == NSNotFound ? who : [who substringFromIndex:NSMaxRange(comma)]).UTF8String;
                        if (first_) c.used = used;
                    }
                    used_[c.program] += std::max(used - c.used, 0.0);
                    c.used = used;
                }
                IOObjectRelease(children);
            }
            IOObjectRelease(chip);
        }
        IOObjectRelease(chips);
        first_ = false;
    }
}

std::vector<std::pair<std::string, double>> ChipWatch::others() {
    look();
    std::lock_guard<std::mutex> hold(lock_);
    std::vector<std::pair<std::string, double>> out;
    for (const auto& u : used_)
        if (u.second > 0.1) out.push_back(u);
    std::sort(out.begin(), out.end(), [](const auto& a, const auto& b) { return a.second > b.second; });
    return out;
}

std::string clock_at(double gpu_seconds) {
    NSDateFormatter* f = [[NSDateFormatter alloc] init];
    f.dateFormat = @"HH:mm:ss.S";
    return [f stringFromDate:[NSDate dateWithTimeIntervalSinceNow:gpu_seconds - CACurrentMediaTime()]].UTF8String;
}

}  // namespace ph
