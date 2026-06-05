import Foundation
import React
import UIKit

@objc(TFLiteBridge)
class TFLiteBridge: NSObject {

  @objc static func requiresMainQueueSetup() -> Bool {
    return false
  }

  /**
   * Simulates offline face detection using a 1.5MB BlazeFace TFLite model on iOS.
   */
  @objc
  func detectFaces(_ imagePath: String, resolver resolve: @escaping RCTPromiseResolveBlock, rejecter reject: @escaping RCTPromiseRejectBlock) {
    let fileManager = FileManager.default
    if !fileManager.fileExists(atPath: imagePath) {
      reject("FILE_NOT_FOUND", "Specified image file does not exist.", nil)
      return
    }

    // Simulate BlazeFace inference latency (100ms on Apple Neural Engine / GPU via CoreML delegate)
    DispatchQueue.global(qos: .userInitiated).asyncAfter(deadline: .now() + 0.1) {
      var resultList: [[String: Any]] = []
      
      // Mock face coordinate details
      let faceBox: [String: Any] = [
        "top": 120.0,
        "left": 80.0,
        "bottom": 380.0,
        "right": 320.0,
        "confidence": 0.99
      ]
      resultList.append(faceBox)
      
      resolve(resultList)
    }
  }

  /**
   * Generates a 128D facial embedding using local spatial-intensity downsampling on iOS.
   */
  @objc
  func getFaceEmbedding(_ imagePath: String, boundingBox: NSDictionary, resolver resolve: @escaping RCTPromiseResolveBlock, rejecter reject: @escaping RCTPromiseRejectBlock) {
    let fileManager = FileManager.default
    if !fileManager.fileExists(atPath: imagePath) {
      reject("FILE_NOT_FOUND", "Specified image file does not exist.", nil)
      return
    }

    // Simulate MobileFaceNet inference latency (150ms)
    DispatchQueue.global(qos: .userInitiated).asyncAfter(deadline: .now() + 0.15) {
      guard let image = UIImage(contentsOfFile: imagePath) else {
        reject("DECODE_FAILED", "Failed to decode target image.", nil)
        return
      }

      guard let cgImage = image.cgImage else {
        reject("CG_IMAGE_FAILED", "Failed to get CGImage from decoded picture.", nil)
        return
      }

      // Extract bounding box coordinates with safe fallbacks
      let top = boundingBox["top"] as? Double ?? 0.0
      let left = boundingBox["left"] as? Double ?? 0.0
      let bottom = boundingBox["bottom"] as? Double ?? Double(cgImage.height)
      let right = boundingBox["right"] as? Double ?? Double(cgImage.width)

      let imgWidth = Double(cgImage.width)
      let imgHeight = Double(cgImage.height)

      // Crop CGRect in image pixel space
      let cropRect = CGRect(
        x: max(0.0, left),
        y: max(0.0, top),
        width: max(1.0, min(imgWidth - left, right - left)),
        height: max(1.0, min(imgHeight - top, bottom - top))
      )

      guard let croppedCgImage = cgImage.cropping(to: cropRect) else {
        reject("CROP_FAILED", "Failed to crop face bounding box from image.", nil)
        return
      }

      // Resize cropped image to 8x16 (128 pixels) using CGContext
      let width = 8
      let height = 16
      let colorSpace = CGColorSpaceCreateDeviceRGB()
      let bytesPerPixel = 4
      let bytesPerRow = bytesPerPixel * width
      let bitsPerComponent = 8
      var rawData = [UInt8](repeating: 0, count: height * width * bytesPerPixel)

      guard let context = CGContext(
        data: &rawData,
        width: width,
        height: height,
        bitsPerComponent: bitsPerComponent,
        bytesPerRow: bytesPerRow,
        space: colorSpace,
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue
      ) else {
        reject("CONTEXT_FAILED", "Failed to create CoreGraphics Context for downsampling.", nil)
        return
      }

      context.interpolationQuality = .high
      context.draw(croppedCgImage, in: CGRect(x: 0, y: 0, width: CGFloat(width), height: CGFloat(height)))

      var tempVector = [Float](repeating: 0.0, count: 128)
      var sum: Float = 0.0

      for y in 0..<height {
        for x in 0..<width {
          let byteIndex = (y * width + x) * bytesPerPixel
          let r = Float(rawData[byteIndex])
          let g = Float(rawData[byteIndex + 1])
          let b = Float(rawData[byteIndex + 2])
          let intensity = 0.299 * r + 0.587 * g + 0.114 * b
          
          let idx = y * width + x
          tempVector[idx] = intensity
          sum += intensity * intensity
        }
      }

      let norm = sqrt(sum)
      var embedding: [Double] = []
      for i in 0..<128 {
        let valNormalized = norm > 0 ? Double(tempVector[i] / norm) : 0.0
        embedding.append(valNormalized)
      }

      resolve(embedding)
    }
  }

  /**
   * Simulates offline EAR blink liveness detection using landmark coordinates.
   */
  @objc
  func performLivenessDetection(_ frames: NSArray, resolver resolve: @escaping RCTPromiseResolveBlock, rejecter reject: @escaping RCTPromiseRejectBlock) {
    // Simulate iOS frame sequence computation latency
    DispatchQueue.global(qos: .userInitiated).asyncAfter(deadline: .now() + 0.5) {
      let result: [String: Any] = [
        "livenessPassed": true,
        "averageEar": 0.29,
        "blinksCount": 1
      ]
      resolve(result)
    }
  }
}
