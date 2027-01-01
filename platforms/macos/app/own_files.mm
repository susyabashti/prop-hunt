#import "app/own_files.h"

#import <Foundation/Foundation.h>
#import <Security/Security.h>

#include <cstdio>

namespace ph {
namespace {

// What is on the disk, and not what is running from it.
SecStaticCodeRef own_code() {
    SecStaticCodeRef code = nullptr;
    SecStaticCodeCreateWithPath((__bridge CFURLRef)NSBundle.mainBundle.bundleURL, kSecCSDefaultFlags, &code);
    return code;
}

}  // namespace

bool is_players_copy() {
    NSString* const content = [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"content"];
    return [[NSFileManager.defaultManager attributesOfItemAtPath:content error:nil].fileType isEqualToString:NSFileTypeDirectory];
}

std::string copy_id() {
    SecStaticCodeRef code = own_code();
    CFDictionaryRef about = nullptr;
    std::string id;
    if (code && SecCodeCopySigningInformation(code, kSecCSDefaultFlags, &about) == errSecSuccess) {
        NSData* const unique = ((__bridge NSDictionary*)about)[(__bridge NSString*)kSecCodeInfoUnique];
        const auto* bytes = static_cast<const unsigned char*>(unique.bytes);
        char two[3];
        for (NSUInteger i = 0; i < unique.length; ++i) std::snprintf(two, sizeof two, "%02x", bytes[i]), id += two;
    }
    if (about) CFRelease(about);
    if (code) CFRelease(code);
    return id;
}

bool own_files_are_whole(std::string& what) {
    SecStaticCodeRef code = own_code();
    if (!code) return what = "it has no signature", false;
    CFErrorRef error = nullptr;
    const bool whole = SecStaticCodeCheckValidityWithErrors(code, kSecCSCheckAllArchitectures, nullptr, &error) == errSecSuccess;
    if (error) what = ((__bridge NSError*)error).description.UTF8String, CFRelease(error);
    CFRelease(code);
    return whole;
}

int check_own_files() {
    std::string what;
    const NSTimeInterval began = NSProcessInfo.processInfo.systemUptime;
    const bool whole = own_files_are_whole(what);
    std::printf("%s %s, in %.1f s%s%s\n", copy_id().c_str(), whole ? "is whole" : "was changed", NSProcessInfo.processInfo.systemUptime - began, what.empty() ? "" : ": ", what.c_str());
    return whole ? 0 : 1;
}

}  // namespace ph
