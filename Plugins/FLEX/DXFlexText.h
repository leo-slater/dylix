#import <Foundation/Foundation.h>

// A FLEX dylib runs in a host bundle. It cannot rely on Dylix's .lproj files.
NS_INLINE NSString *DXFlexText(NSString *source, NSString *english) NS_FORMAT_ARGUMENT(1);
NS_INLINE NSString *DXFlexText(NSString *source, NSString *english) {
    static BOOL useChinese;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        NSArray *supported = @[@"en", @"zh-Hans"];
        NSString *language = [NSBundle preferredLocalizationsFromArray:supported
            forPreferences:NSLocale.preferredLanguages].firstObject;
        useChinese = [language hasPrefix:@"zh"];
    });
    return useChinese ? source : english;
}
