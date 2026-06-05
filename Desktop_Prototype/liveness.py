import cv2
import numpy as np

# Try importing MediaPipe for Face Mesh blink detection
try:
    import mediapipe as mp
    # Check if the legacy solutions API is available in this package version
    if hasattr(mp, 'solutions'):
        MEDIAPIPE_AVAILABLE = True
    else:
        MEDIAPIPE_AVAILABLE = False
        import face_recognition
except ImportError:
    MEDIAPIPE_AVAILABLE = False
    import face_recognition # Use face_recognition as a fallback for eye landmarks

class LivenessDetector:
    def __init__(self, ear_threshold=0.20, EAR_consec_frames=2):
        """
        Initializes the liveness state machine.
        If MediaPipe is available, it uses FaceMesh.
        Otherwise, it falls back to face_recognition/dlib landmarks.
        """
        self.ear_threshold = ear_threshold
        self.EAR_consec_frames = EAR_consec_frames
        
        # Blink state tracking variables
        self.blink_detected = False
        self.eye_closed = False
        self.consec_frames = 0
        
        if MEDIAPIPE_AVAILABLE:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            # Landmark indices for eyes in MediaPipe Face Mesh
            self.LEFT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144, 159, 145]
            self.RIGHT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380, 386, 374]
        else:
            print("LivenessDetector: MediaPipe not found. Using face_recognition dlib fallback.")

    def calculate_ear(self, landmarks, eye_indices, w, h):
        """
        Calculates Eye Aspect Ratio (EAR) for a single eye using MediaPipe.
        """
        coords = []
        for idx in eye_indices:
            landmark = landmarks[idx]
            x = int(landmark.x * w)
            y = int(landmark.y * h)
            coords.append(np.array([x, y]))
            
        p1, p2, p3, p4, p5, p6 = coords[0], coords[1], coords[2], coords[3], coords[4], coords[5]
        
        # Vertical distances
        d_v1 = np.linalg.norm(p2 - p6)
        d_v2 = np.linalg.norm(p3 - p5)
        
        # Horizontal distance
        d_h = np.linalg.norm(p1 - p4)
        
        if d_h == 0:
            return 0.0
            
        ear = (d_v1 + d_v2) / (2.0 * d_h)
        return ear

    def calculate_dlib_ear(self, eye_points):
        """
        Calculates Eye Aspect Ratio (EAR) for a single eye using 6 dlib coordinates:
        p0, p1, p2, p3, p4, p5.
        p0, p3 are horizontal corners. p1, p2, p4, p5 are vertical boundaries.
        """
        # Vertical distances
        d_v1 = np.linalg.norm(eye_points[1] - eye_points[5])
        d_v2 = np.linalg.norm(eye_points[2] - eye_points[4])
        # Horizontal distance
        d_h = np.linalg.norm(eye_points[0] - eye_points[3])
        
        if d_h == 0:
            return 0.0
            
        ear = (d_v1 + d_v2) / (2.0 * d_h)
        return ear

    def process_frame(self, frame, face_location=None):
        """
        Processes a single frame for liveness.
        Args:
            frame: OpenCV BGR frame.
            face_location: Optional tuple of (top, right, bottom, left) coordinate indices.
        Returns:
            (liveness_passed, ear_score, landmarks_to_draw)
        """
        h, w, _ = frame.shape
        if len(frame.shape) == 2:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame = np.ascontiguousarray(rgb_frame.astype(np.uint8))
        
        ear_avg = 0.0
        eye_points = []
        
        if MEDIAPIPE_AVAILABLE:
            results = self.face_mesh.process(rgb_frame)
            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
                
                # Extract left and right EAR
                left_ear = self.calculate_ear(landmarks, self.LEFT_EYE_LANDMARKS, w, h)
                right_ear = self.calculate_ear(landmarks, self.RIGHT_EYE_LANDMARKS, w, h)
                ear_avg = (left_ear + right_ear) / 2.0
                
                # Capture landmark locations to draw overlay on the GUI feed
                for idx in self.LEFT_EYE_LANDMARKS + self.RIGHT_EYE_LANDMARKS:
                    landmark = landmarks[idx]
                    x = int(landmark.x * w)
                    y = int(landmark.y * h)
                    eye_points.append((x, y))
        else:
            # Fallback to face_recognition/dlib landmarks
            # Run on original high-resolution frame for high-precision landmarks!
            if face_location is not None:
                landmarks_list = face_recognition.face_landmarks(rgb_frame, [face_location])
            else:
                landmarks_list = face_recognition.face_landmarks(rgb_frame)
            if landmarks_list:
                landmarks = landmarks_list[0]
                left_eye = np.array(landmarks['left_eye'])
                right_eye = np.array(landmarks['right_eye'])
                
                left_ear = self.calculate_dlib_ear(left_eye)
                right_ear = self.calculate_dlib_ear(right_eye)
                ear_avg = (left_ear + right_ear) / 2.0
                
                # Record eye points for rendering
                for pt in left_eye:
                    eye_points.append((int(pt[0]), int(pt[1])))
                for pt in right_eye:
                    eye_points.append((int(pt[0]), int(pt[1])))

        # State Machine: Eye Open -> Eye Closed -> Eye Open
        if ear_avg > 0.0:
            if ear_avg < self.ear_threshold:
                self.consec_frames += 1
                if self.consec_frames >= self.EAR_consec_frames:
                    self.eye_closed = True
            else:
                if self.eye_closed:
                    self.blink_detected = True
                    self.eye_closed = False
                self.consec_frames = 0
                
        return self.blink_detected, ear_avg, eye_points

    def reset(self):
        """
        Resets liveness detector states for a new verification session.
        """
        self.blink_detected = False
        self.eye_closed = False
        self.consec_frames = 0

