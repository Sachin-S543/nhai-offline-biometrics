import { NativeModules, Platform } from 'react-native';

const { TFLiteBridge } = NativeModules;

export interface FaceBoundingBox {
  top: number;
  left: number;
  bottom: number;
  right: number;
  confidence: number;
}

export interface LivenessResult {
  livenessPassed: boolean;
  averageEar: number;
  blinksCount: number;
}

class TFLiteBridgeService {
  /**
   * Performs offline face detection using BlazeFace (1.5MB).
   * @param imagePath Path to the captured image file
   */
  async detectFaces(imagePath: String): Promise<FaceBoundingBox[]> {
    if (!TFLiteBridge) {
      console.warn('TFLiteBridge Native Module is not available. Using mock fallback.');
      return [{ top: 100, left: 100, bottom: 400, right: 400, confidence: 0.99 }];
    }
    return await TFLiteBridge.detectFaces(imagePath);
  }

  /**
   * Generates a 128D face signature embedding using MobileFaceNet (4.0MB).
   * @param imagePath Path to the captured image file
   * @param boundingBox Bounding box coordinates returned by detectFaces
   */
  async getFaceEmbedding(imagePath: string, boundingBox: FaceBoundingBox): Promise<number[]> {
    if (!TFLiteBridge) {
      console.warn('TFLiteBridge Native Module is not available. Using mock fallback.');
      // Return a deterministic mock 128D embedding
      const dummyVector = Array.from({ length: 128 }, (_, i) => Math.sin(imagePath.length + i));
      const magnitude = Math.sqrt(dummyVector.reduce((sum, val) => sum + val * val, 0));
      return dummyVector.map(val => val / magnitude);
    }
    return await TFLiteBridge.getFaceEmbedding(imagePath, boundingBox);
  }

  /**
   * Evaluates eye aspect ratios across consecutive frames to confirm blink liveness.
   * @param frames Array of image paths or base64 frame data representing video sequence
   */
  async performLivenessDetection(frames: string[]): Promise<LivenessResult> {
    if (!TFLiteBridge) {
      console.warn('TFLiteBridge Native Module is not available. Using mock fallback.');
      return { livenessPassed: true, averageEar: 0.27, blinksCount: 1 };
    }
    return await TFLiteBridge.performLivenessDetection(frames);
  }

  /**
   * Performs face matching offline against enrolled profiles.
   * Compares the input embedding against all embeddings in local SQLite.
   * @param inputEmbedding The 128D embedding of the active face
   * @param enrolledUsers List of UserProfiles fetched from SQLite
   * @param threshold Cosine similarity or Euclidean distance cutoff (default Euclidean 0.6)
   */
  matchFaceOffline(
    inputEmbedding: number[],
    enrolledUsers: Array<{ user_id: string; user_name: string; face_encoding: string }>,
    threshold: number = 0.6
  ): { matched: boolean; userId: string; userName: string; confidence: number } {
    let bestDistance = 999.0;
    let matchedUser = { user_id: 'UNKNOWN', user_name: 'Unknown' };

    for (const user of enrolledUsers) {
      try {
        const encoding: number[] = JSON.parse(user.face_encoding);
        if (encoding.length !== 128) continue;

        // Euclidean Distance
        let sumSq = 0;
        for (let i = 0; i < 128; i++) {
          const diff = inputEmbedding[i] - encoding[i];
          sumSq += diff * diff;
        }
        const distance = Math.sqrt(sumSq);

        if (distance < bestDistance) {
          bestDistance = distance;
          matchedUser = user;
        }
      } catch (e) {
        console.error(`Error parsing face encoding for user ${user.user_id}:`, e);
      }
    }

    const matched = bestDistance <= threshold;
    const confidence = this.distanceToConfidence(bestDistance);

    return {
      matched,
      userId: matched ? matchedUser.user_id : 'UNKNOWN',
      userName: matched ? matchedUser.user_name : 'Unknown',
      confidence,
    };
  }

  /**
   * Matches the Python face match confidence scale.
   * Distance <= 0.6 maps linearly from 100% to 50%.
   * Distance > 0.6 maps linearly from 50% to 0% (at distance 1.0).
   */
  private distanceToConfidence(distance: number): number {
    if (distance <= 0.6) {
      // 100% at 0.0 distance, 50% at 0.6 distance
      const confidence = 100.0 - (distance / 0.6) * 50.0;
      return Math.round(confidence * 10) / 10;
    } else if (distance < 1.0) {
      // 50% at 0.6 distance, 0% at 1.0 distance
      const confidence = 50.0 - ((distance - 0.6) / 0.4) * 50.0;
      return Math.round(confidence * 10) / 10;
    }
    return 0.0;
  }
}

export default new TFLiteBridgeService();
