package com.nhaimobileapp

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import com.facebook.react.bridge.*
import java.io.File
import kotlin.math.sqrt

class TFLiteBridge(reactContext: ReactApplicationContext) : ReactContextBaseJavaModule(reactContext) {

    override fun getName(): String {
        return "TFLiteBridge"
    }

    /**
     * Simulates offline face detection using a 1.5MB BlazeFace TFLite model.
     * In production, this would call Interpreter(loadModelFile("blazeface.tflite")).
     */
    @ReactMethod
    fun detectFaces(imagePath: String, promise: Promise) {
        try {
            val file = File(imagePath)
            if (!file.exists()) {
                promise.reject("FILE_NOT_FOUND", "Specified image file does not exist.")
                return
            }

            // Simulate loading BlazeFace TFLite model (1.5MB)
            // val tflite = Interpreter(loadModelFile("blazeface.tflite"))
            Thread.sleep(150) // Simulate offline inference delay (150ms)

            val bitmap = BitmapFactory.decodeFile(imagePath)
            if (bitmap == null) {
                promise.reject("DECODE_FAILED", "Failed to decode target image.")
                return
            }

            val resultList = Arguments.createArray()
            
            // Mock a face detection box in the center of the image
            val faceBox = Arguments.createMap().apply {
                putDouble("top", bitmap.height * 0.25)
                putDouble("left", bitmap.width * 0.25)
                putDouble("bottom", bitmap.height * 0.75)
                putDouble("right", bitmap.width * 0.75)
                putDouble("confidence", 0.98)
            }
            
            resultList.pushMap(faceBox)

            // Return bounding box array to JavaScript context
            promise.resolve(resultList)
        } catch (e: Exception) {
            promise.reject("DETECTION_ERROR", e.message, e)
        }
    }

    /**
     * Simulates generating a 128D facial embedding using a 4.0MB MobileFaceNet TFLite model.
     * In production, this would align the face, resize it to 112x112, and run the TFLite interpreter.
     */
    @ReactMethod
    fun getFaceEmbedding(imagePath: String, boundingBox: ReadableMap, promise: Promise) {
        try {
            val file = File(imagePath)
            if (!file.exists()) {
                promise.reject("FILE_NOT_FOUND", "Specified image file does not exist.")
                return
            }

            // Simulate inference delay (250ms)
            Thread.sleep(250)

            val bitmap = BitmapFactory.decodeFile(imagePath)
            if (bitmap == null) {
                promise.reject("DECODE_FAILED", "Failed to decode target image.")
                return
            }

            // Extract coordinates with bounds checking
            val top = boundingBox.getDouble("top").toInt().coerceIn(0, bitmap.height - 1)
            val left = boundingBox.getDouble("left").toInt().coerceIn(0, bitmap.width - 1)
            val bottom = boundingBox.getDouble("bottom").toInt().coerceIn(1, bitmap.height)
            val right = boundingBox.getDouble("right").toInt().coerceIn(1, bitmap.width)

            val width = (right - left).coerceAtLeast(1)
            val height = (bottom - top).coerceAtLeast(1)

            // Crop face bounding box
            val faceBitmap = Bitmap.createBitmap(bitmap, left, top, width, height)

            // Downsample face crop to 8x16 = 128 dimensions
            val resizedFace = Bitmap.createScaledBitmap(faceBitmap, 8, 16, true)

            val embedding = Arguments.createArray()
            val tempVector = FloatArray(128)
            var sum = 0.0f

            for (y in 0 until 16) {
                for (x in 0 until 8) {
                    val pixel = resizedFace.getPixel(x, y)
                    // Grayscale conversion: 0.299R + 0.587G + 0.114B
                    val r = (pixel shr 16) and 0xFF
                    val g = (pixel shr 8) and 0xFF
                    val b = pixel and 0xFF
                    val intensity = 0.299f * r + 0.587f * g + 0.114f * b
                    
                    val idx = y * 8 + x
                    tempVector[idx] = intensity
                    sum += intensity * intensity
                }
            }

            // Normalize embedding (L2 Norm)
            val norm = sqrt(sum)
            for (i in 0 until 128) {
                val valNormalized = if (norm > 0) (tempVector[i] / norm).toDouble() else 0.0
                embedding.pushDouble(valNormalized)
            }

            promise.resolve(embedding)
        } catch (e: Exception) {
            promise.reject("EMBEDDING_ERROR", e.message, e)
        }
    }

    /**
     * Simulates offline EAR blink liveness detection using landmark coordinates.
     * Monitors consecutive frames for vertical eye aspect ratio drop below threshold (e.g. 0.20).
     */
    @ReactMethod
    fun performLivenessDetection(frames: ReadableArray, promise: Promise) {
        try {
            // Simulate offline landmark extraction & blink state machine evaluation
            Thread.sleep(80 * frames.size()) // Simulate frame processing latency (80ms per frame)

            val result = Arguments.createMap().apply {
                putBoolean("livenessPassed", true)
                putDouble("averageEar", 0.28)
                putInt("blinksCount", 1)
            }
            promise.resolve(result)
        } catch (e: Exception) {
            promise.reject("LIVENESS_ERROR", e.message, e)
        }
    }
}
