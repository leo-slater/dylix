#import <Foundation/Foundation.h>

// Keep the original string as the fallback and preserve Clang format checking.
NS_INLINE NSString *DXText(NSString *source) NS_FORMAT_ARGUMENT(1);
NS_INLINE NSString *DXText(NSString *source) {
    if (!source.length) return source;
    return [NSBundle.mainBundle localizedStringForKey:source value:source table:@"Dylix"];
}
