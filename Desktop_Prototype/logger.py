import os
import json
import sqlite3
from datetime import datetime
from database import DB_PATH

EXPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exports')
EXPORT_PATH = os.path.join(EXPORT_DIR, 'verification_results.json')

def log_verification_event(user_id, user_name, confidence_score, liveness_passed, verification_result):
    """
    Logs verification attempt results to SQLite and dumps JSON data on SUCCESS.
    """
    os.makedirs(EXPORT_DIR, exist_ok=True)
    
    timestamp = datetime.now().isoformat()
    liveness_str = "Passed" if liveness_passed else "Failed"
    
    # 1. Save entry to SQLite
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO VerificationLogs (user_name, confidence_score, liveness_result, verification_result, timestamp)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_name, confidence_score, liveness_str, verification_result, timestamp))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Failed to log verification to database: {e}")
        
    # 2. Output Datalake 3.0 Structured JSON if verified successfully
    if verification_result == "VERIFIED":
        data = {
            "user_id": user_id,
            "user_name": user_name,
            "confidence_score": round(confidence_score, 1),
            "liveness": liveness_passed,
            "verification": verification_result,
            "timestamp": timestamp
        }
        
        try:
            with open(EXPORT_PATH, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Failed to export verification to JSON path {EXPORT_PATH}: {e}")
