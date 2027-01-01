#import "online/kept_account.h"

#import <Foundation/Foundation.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace ph {
namespace {

NSString* file_for(const std::string& service, bool make) {
    NSFileManager* files = NSFileManager.defaultManager;
    NSURL* folder = [[files URLForDirectory:NSApplicationSupportDirectory inDomain:NSUserDomainMask appropriateForURL:nil create:make error:nil] URLByAppendingPathComponent:@"A Fistful of Props"];
    if (make) [files createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:@{NSFilePosixPermissions : @0700} error:nil];
    std::string name = "account-";
    for (const char c : service) name += isalnum(static_cast<unsigned char>(c)) || c == '.' ? c : '-';
    return [folder URLByAppendingPathComponent:@(name.c_str())].path;
}

}  // namespace

std::string read_account(const std::string& service) {
    NSString* kept = service.empty() ? nil : [NSString stringWithContentsOfFile:file_for(service, false) encoding:NSUTF8StringEncoding error:nil];
    return kept.UTF8String ?: "";
}

void keep_account(const std::string& service, const std::string& kept) {
    if (service.empty()) return;
    NSString* const file = file_for(service, true);
    if (kept.empty()) return void(unlink(file.fileSystemRepresentation));
    // The new file is complete before it takes the place of the old one. Losing the key would lose the account.
    NSString* const fresh = [file stringByAppendingString:@".new"];
    const int out = open(fresh.fileSystemRepresentation, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (out < 0) return NSLog(@"The account could not be kept: %s", strerror(errno));
    fchmod(out, 0600);
    bool good = write(out, kept.data(), kept.size()) == ssize_t(kept.size()) && fsync(out) == 0;
    good = close(out) == 0 && good;
    if (!good || rename(fresh.fileSystemRepresentation, file.fileSystemRepresentation) != 0) NSLog(@"The account could not be kept: %s", strerror(errno));
}

}  // namespace ph
