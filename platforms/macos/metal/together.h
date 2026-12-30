#pragma once
#import <Foundation/Foundation.h>

#include <functional>
#include <vector>

namespace ph {

// Work that needs no order, such as building shaders for the graphics chip. All cores share it, and `run` waits for the
// rest. Each job says whether it worked, and may say why not. No two of them may write to the same place.
class Together {
public:
    using Job = std::function<bool(NSError**)>;
    void add(Job job) { jobs_.push_back(std::move(job)); }
    // Whether all of them worked. If not, `e` is what the first one of those that did not says.
    bool run(NSError** e) {
        std::vector<NSError*> why(jobs_.size());
        std::vector<char> good(jobs_.size());
        const Job* const jobs = jobs_.data();
        NSError* __strong* const whys = why.data();
        char* const goods = good.data();
        dispatch_apply(jobs_.size(), DISPATCH_APPLY_AUTO, ^(size_t i) {
            @autoreleasepool {
                NSError* mine = nil;
                goods[i] = jobs[i](&mine);
                whys[i] = mine;
            }
        });
        jobs_.clear();
        for (size_t i = 0; i < good.size(); ++i) {
            if (good[i]) continue;
            if (e) *e = why[i];
            return false;
        }
        return true;
    }

private:
    std::vector<Job> jobs_;
};

}  // namespace ph
