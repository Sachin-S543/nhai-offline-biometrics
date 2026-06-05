import face_recognition
import numpy as np
import database
import json

class FaceRecognizer:
    def __init__(self):
        """
        Initializes the face recognizer by loading and caching known user profiles.
        """
        self.known_face_encodings = []
        self.known_face_names = []
        self.known_face_ids = []
        self.load_known_faces()
        
    def load_known_faces(self):
        """
        Loads all enrolled users from the SQLite database.
        """
        self.known_face_encodings = []
        self.known_face_names = []
        self.known_face_ids = []
        
        users = database.get_all_users()
        for user_id, user_name, encoding_json in users:
            try:
                encoding = np.array(json.loads(encoding_json))
                self.known_face_encodings.append(encoding)
                self.known_face_names.append(user_name)
                self.known_face_ids.append(user_id)
            except Exception as e:
                print(f"Error parsing encoding for user '{user_id}': {e}")

    def recognize_face(self, rgb_frame, face_location):
        """
        Performs facial recognition matching for a single detected face.
        Args:
            rgb_frame: Face recognition RGB frame (expected size: original or downscaled).
            face_location: Tuple of (top, right, bottom, left) coordinate indices.
        Returns:
            (user_id, user_name, confidence, is_match)
        """
        if not self.known_face_encodings:
            return "UNKNOWN", "Unknown", 0.0, False
            
        # Extract face encoding for the detected boundary box
        encodings = face_recognition.face_encodings(rgb_frame, [face_location])
        if not encodings:
            return "UNKNOWN", "Unknown", 0.0, False
            
        face_encoding = encodings[0]
        
        # Calculate Euclidean distances to all known profiles
        face_distances = face_recognition.face_distance(self.known_face_encodings, face_encoding)
        if len(face_distances) == 0:
            return "UNKNOWN", "Unknown", 0.0, False
            
        # Identify the closest match
        best_match_idx = np.argmin(face_distances)
        min_distance = face_distances[best_match_idx]
        
        # Determine match criteria using standard tolerance threshold
        tolerance = 0.6
        is_match = bool(min_distance <= tolerance)
        
        # Convert distance score to percentage confidence
        confidence = self.distance_to_confidence(min_distance, tolerance)
        
        if is_match:
            user_id = self.known_face_ids[best_match_idx]
            user_name = self.known_face_names[best_match_idx]
            return user_id, user_name, confidence, True
        else:
            return "UNKNOWN", "Unknown", confidence, False
            
    def distance_to_confidence(self, distance, tolerance=0.6):
        """
        Maps Euclidean face distance to a user-friendly confidence percentage:
        - 0.0 distance -> 100% confidence.
        - 0.6 distance (tolerance) -> 50% confidence.
        - >=1.0 distance -> 0% confidence.
        """
        if distance > tolerance:
            if distance >= 1.0:
                return 0.0
            # Maps [tolerance, 1.0] to [50%, 0%]
            return (1.0 - distance) / (1.0 - tolerance) * 50.0
        else:
            # Maps [0.0, tolerance] to [100%, 50%]
            return (1.0 - (distance / tolerance) * 0.5) * 100.0
