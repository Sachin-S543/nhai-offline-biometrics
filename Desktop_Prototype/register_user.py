import cv2
import face_recognition
import numpy as np
import json
import database
from utils import is_image_blurry

class UserRegistrar:
    def __init__(self, required_frames=5):
        """
        Coordinates user enrollment logic.
        Args:
            required_frames: Number of distinct high-quality frames needed to create face template.
        """
        self.required_frames = required_frames
        self.captured_encodings = []
        self.user_id = ""
        self.user_name = ""
        
    def start_registration(self, user_id, user_name):
        """
        Initializes enrollment for a new user credentials.
        """
        self.user_id = user_id.strip()
        self.user_name = user_name.strip()
        self.captured_encodings = []
        
        if not self.user_id or not self.user_name:
            raise ValueError("User ID and User Name cannot be empty.")

    def register_face_frame(self, frame):
        """
        Processes a single captured frame for enrollment.
        Args:
            frame: OpenCV BGR frame.
        Returns:
            (success_status, status_message)
            - success_status: True if registration was successful.
            - status_message: Feedback string detailing success or validation failures.
        """
        if not self.user_id or not self.user_name:
            return False, "User details are not initialized."

        # Convert BGR/BGRA/GRAY to RGB safely
        if len(frame.shape) == 2:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame = np.ascontiguousarray(rgb_frame.astype(np.uint8))
        
        # 1. Blur Check
        is_blurry, variance = is_image_blurry(frame)
        if is_blurry:
            return False, f"Capture failed: Image too blurry (Var: {variance:.1f}). Hold steady!"
            
        # 2. Face Detection
        # Downscale for faster detection checks
        small_frame = cv2.resize(rgb_frame, (0, 0), fx=0.5, fy=0.5)
        small_frame = np.ascontiguousarray(small_frame.astype(np.uint8))
        
        try:
            face_locations = face_recognition.face_locations(small_frame)
        except Exception as e:
            return False, f"Detection error: {str(e)}"
        
        if len(face_locations) == 0:
            return False, "Capture failed: No face detected. Look directly at the camera."
        elif len(face_locations) > 1:
            return False, "Capture failed: Multiple faces detected. Ensure only one person is in view."
            
        # Scale back face location
        top, right, bottom, left = face_locations[0]
        face_loc_original = (top * 2, right * 2, bottom * 2, left * 2)
        
        # 3. Generate Encoding from Original Frame (High Resolution)
        encodings = face_recognition.face_encodings(rgb_frame, [face_loc_original])
        if not encodings:
            return False, "Capture failed: Failed to extract facial signature. Please realign."
            
        # Save encoding to SQLite database
        encoding_json = json.dumps(encodings[0].tolist())
        
        try:
            database.register_user(self.user_id, self.user_name, encoding_json)
            return True, f"Registration successful: Enrolled '{self.user_name}'!"
        except ValueError as ve:
            return False, f"Registration failed: {str(ve)}"
        except Exception as e:
            return False, f"Database saving error: {str(e)}"
