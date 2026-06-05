#import <React/RCTBridgeModule.h>

RCT_EXTERN_MODULE(TFLiteBridge, NSObject)

RCT_EXTERN_METHOD(detectFaces:(NSString *)imagePath
                  resolver:(RCTPromiseResolveBlock)resolve
                  rejecter:(RCTPromiseRejectBlock)reject)

RCT_EXTERN_METHOD(getFaceEmbedding:(NSString *)imagePath
                  boundingBox:(NSDictionary *)boundingBox
                  resolver:(RCTPromiseResolveBlock)resolve
                  rejecter:(RCTPromiseRejectBlock)reject)

RCT_EXTERN_METHOD(performLivenessDetection:(NSArray *)frames
                  resolver:(RCTPromiseResolveBlock)resolve
                  rejecter:(RCTPromiseRejectBlock)reject)

@end
