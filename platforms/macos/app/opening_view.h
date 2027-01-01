// The studio's film, on top of everything else in the window while the game loads behind it. It draws on a thread of its own and
// has its own sound, so nothing that keeps the game busy makes it stumble.
#pragma once
#import <AppKit/AppKit.h>

#include <string>

#include "ui/settings.h"

@interface OpeningView : NSView
// Begins as soon as its few files are read. `whole` shows all of it, or else only the end. `content` is the content folder.
- (instancetype)initWithFrame:(NSRect)frame whole:(BOOL)whole settings:(const ph::Settings&)settings content:(const std::string&)content;

- (void)gameIsReady;  // What is behind it can be seen. Until then it waits.
- (void)skip;         // The player pressed something.
- (void)stop;         // At once, and without telling anyone.

// All of these come on the main thread.
@property(nonatomic, copy) void (^always)(void);  // Many times a second.
@property(nonatomic, copy) void (^nearly)(void);  // Half a second before the game can be seen, or less.
@property(nonatomic, copy) void (^opens)(void);   // Now it can.
@property(nonatomic, copy) void (^over)(void);    // Nothing of the film is left. It has taken itself off the window.
@property(nonatomic, readonly) BOOL opened;
@end
