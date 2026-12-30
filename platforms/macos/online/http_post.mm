#import "online/http_post.h"

#import <Foundation/Foundation.h>

namespace ph {

HttpPost system_http() {
    NSURLSessionConfiguration* const how = NSURLSessionConfiguration.ephemeralSessionConfiguration;  // Keeps nothing on the disk.
    how.timeoutIntervalForRequest = how.timeoutIntervalForResource = 45;
    NSURLSession* const session = [NSURLSession sessionWithConfiguration:how];
    return [session](const std::string& url, const std::string& json, std::function<void(HttpAnswer)> done) {
        NSURL* const to = [NSURL URLWithString:@(url.c_str())];
        if (!to) return done({});
        NSMutableURLRequest* const ask = [NSMutableURLRequest requestWithURL:to];
        ask.HTTPMethod = @"POST";
        ask.HTTPBody = [NSData dataWithBytes:json.data() length:json.size()];
        [ask setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
        [[session dataTaskWithRequest:ask completionHandler:^(NSData* data, NSURLResponse* response, NSError* error) {
            HttpAnswer answer;
            if (!error && [response isKindOfClass:NSHTTPURLResponse.class]) {
                answer.status = int(((NSHTTPURLResponse*)response).statusCode);
                answer.body.assign(static_cast<const char*>(data.bytes), data.length);
            }
            done(std::move(answer));
        }] resume];
    };
}

}  // namespace ph
