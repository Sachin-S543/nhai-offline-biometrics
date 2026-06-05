import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'database')
DB_PATH = os.path.join(DB_DIR, 'faces.db')

def initialize_database():
    """
    Initializes the database directory and tables if they do not exist.
    """
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Users (
            user_id TEXT PRIMARY KEY,
            user_name TEXT NOT NULL,
            face_encoding TEXT NOT NULL,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create VerificationLogs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS VerificationLogs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT NOT NULL,
            confidence_score REAL NOT NULL,
            liveness_result TEXT NOT NULL,
            verification_result TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def register_user(user_id, user_name, face_encoding_json):
    """
    Registers a new user inside the SQLite database.
    Raises ValueError if the User ID is already registered.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check duplicate User ID
    cursor.execute("SELECT user_id FROM Users WHERE user_id = ?", (user_id,))
    if cursor.fetchone():
        conn.close()
        raise ValueError(f"User ID '{user_id}' is already registered.")
        
    cursor.execute(
        "INSERT INTO Users (user_id, user_name, face_encoding) VALUES (?, ?, ?)",
        (user_id, user_name, face_encoding_json)
    )
    conn.commit()
    conn.close()

def get_all_users():
    """
    Retrieves all users from the database.
    Returns: List of tuples (user_id, user_name, face_encoding_json)
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, user_name, face_encoding FROM Users")
    users = cursor.fetchall()
    conn.close()
    return users

def get_user_count():
    """
    Returns the total number of registered users in the system.
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM Users")
        count = cursor.fetchone()[0]
        conn.close()
        return count
    except Exception:
        return 0

def get_verification_logs():
    """
    Retrieves verification attempt logs sorted by timestamp descending.
    Returns: List of tuples (log_id, user_name, confidence_score, liveness_result, verification_result, timestamp)
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT log_id, user_name, confidence_score, liveness_result, verification_result, timestamp 
        FROM VerificationLogs 
        ORDER BY timestamp DESC
    ''')
    logs = cursor.fetchall()
    conn.close()
    return logs
