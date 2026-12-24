// The Mac window, menu bar and input.
#pragma once
#import <AppKit/AppKit.h>

#include <string>
#include <vector>

@interface GameAppDelegate : NSObject <NSApplicationDelegate, NSWindowDelegate>
- (instancetype)initWithArguments:(const std::vector<std::string>&)arguments;
@end
