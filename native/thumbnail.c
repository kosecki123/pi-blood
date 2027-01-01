// Decode into a fixed-size memory buffer. No temporary files, window or
// pasteboard access. The Blood renderer decides which terminal cells to draw.
#include <stdint.h>
#include <stddef.h>
#ifdef __APPLE__
#include <CoreFoundation/CoreFoundation.h>
#include <CoreGraphics/CoreGraphics.h>
#include <ImageIO/ImageIO.h>
#endif
int pb_thumbnail(const unsigned char *image, size_t n, unsigned char *out, size_t cap) {
#ifdef __APPLE__
    if (!n || n>8388608 || cap<40*40*4) return 0;
    CFDataRef data=CFDataCreate(kCFAllocatorDefault,image,n);
    if(!data)return 0;
    CGImageSourceRef src=CGImageSourceCreateWithData(data,NULL);
    CFRelease(data);
    if(!src)return 0;
    int max=40;
    CFNumberRef size=CFNumberCreate(NULL,kCFNumberIntType,&max);
    const void *keys[]={kCGImageSourceCreateThumbnailFromImageAlways,
                        kCGImageSourceCreateThumbnailWithTransform,kCGImageSourceThumbnailMaxPixelSize};
    const void *values[]={kCFBooleanTrue,kCFBooleanTrue,size};
    CFDictionaryRef opts=CFDictionaryCreate(NULL,keys,values,3,
                                          &kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
    CGImageRef thumb=CGImageSourceCreateThumbnailAtIndex(src,0,opts);
    CFRelease(size); CFRelease(opts); CFRelease(src);
    if(!thumb)return 0;
    size_t w=CGImageGetWidth(thumb),h=CGImageGetHeight(thumb);
    if (!w||!h||w>40||h>40){ CGImageRelease(thumb);return 0; }
    CGColorSpaceRef color=CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx=CGBitmapContextCreate(out,w,h,8,4*w,color,
                                          kCGImageAlphaPremultipliedLast|kCGBitmapByteOrder32Big);
    CGColorSpaceRelease(color);
    if(!ctx){ CGImageRelease(thumb);return 0; }
    CGContextDrawImage(ctx,CGRectMake(0,0,w,h),thumb);
    CGContextRelease(ctx);
    CGImageRelease(thumb);
    return (int)(w*100+h);
#else
    (void)image; (void)n; (void)out; (void)cap;
    return 0;
#endif
}
