import SQLite from 'react-native-sqlite-storage';

SQLite.enablePromise(true);

export interface UserProfile {
  user_id: string;
  user_name: string;
  face_encoding: string; // JSON array of 128 float values
  registration_timestamp: string;
  sync_status: 'PENDING' | 'SYNCED';
}

export interface VerificationLog {
  id?: number;
  user_id: string;
  user_name: string;
  confidence_score: number;
  liveness_passed: number; // 1 for True, 0 for False
  verdict: string;
  timestamp: string;
  sync_status: 'PENDING' | 'SYNCED';
}

class DatabaseService {
  private db: SQLite.SQLiteDatabase | null = null;

  async initDatabase(): Promise<void> {
    try {
      this.db = await SQLite.openDatabase({
        name: 'NHAI_Offline_Verification.db',
        location: 'default',
      });

      // Create Users table
      await this.db.executeSql(`
        CREATE TABLE IF NOT EXISTS Users (
          user_id TEXT PRIMARY KEY,
          user_name TEXT NOT NULL,
          face_encoding TEXT NOT NULL,
          registration_timestamp TEXT NOT NULL,
          sync_status TEXT DEFAULT 'PENDING'
        );
      `);

      // Create VerificationLogs table
      await this.db.executeSql(`
        CREATE TABLE IF NOT EXISTS VerificationLogs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id TEXT,
          user_name TEXT,
          confidence_score REAL,
          liveness_passed INTEGER,
          verdict TEXT,
          timestamp TEXT,
          sync_status TEXT DEFAULT 'PENDING'
        );
      `);

      console.log('Database initialized successfully.');
    } catch (error) {
      console.error('Failed to initialize database:', error);
      throw error;
    }
  }

  private getDB(): SQLite.SQLiteDatabase {
    if (!this.db) {
      throw new Error('Database is not initialized. Call initDatabase() first.');
    }
    return this.db;
  }

  // --- Registration Operations ---
  async registerUser(userId: string, userName: string, faceEncoding: number[]): Promise<void> {
    const db = this.getDB();
    const encodingStr = JSON.stringify(faceEncoding);
    const timestamp = new Date().toISOString();

    try {
      await db.executeSql(
        `INSERT OR REPLACE INTO Users (user_id, user_name, face_encoding, registration_timestamp, sync_status) 
         VALUES (?, ?, ?, ?, 'PENDING');`,
        [userId, userName, encodingStr, timestamp]
      );
    } catch (error) {
      console.error('Error saving user profile:', error);
      throw error;
    }
  }

  async getAllUsers(): Promise<UserProfile[]> {
    const db = this.getDB();
    try {
      const [results] = await db.executeSql('SELECT * FROM Users;');
      const users: UserProfile[] = [];
      for (let i = 0; i < results.rows.length; i++) {
        users.push(results.rows.item(i));
      }
      return users;
    } catch (error) {
      console.error('Error fetching users:', error);
      return [];
    }
  }

  // --- Logging Operations ---
  async logVerification(
    userId: string,
    userName: string,
    confidenceScore: number,
    livenessPassed: boolean,
    verdict: string
  ): Promise<void> {
    const db = this.getDB();
    const timestamp = new Date().toISOString();
    const livenessInt = livenessPassed ? 1 : 0;

    try {
      await db.executeSql(
        `INSERT INTO VerificationLogs (user_id, user_name, confidence_score, liveness_passed, verdict, timestamp, sync_status)
         VALUES (?, ?, ?, ?, ?, ?, 'PENDING');`,
        [userId, userName, confidenceScore, livenessInt, verdict, timestamp]
      );
    } catch (error) {
      console.error('Error saving verification log:', error);
      throw error;
    }
  }

  async getVerificationLogs(): Promise<VerificationLog[]> {
    const db = this.getDB();
    try {
      const [results] = await db.executeSql('SELECT * FROM VerificationLogs ORDER BY timestamp DESC;');
      const logs: VerificationLog[] = [];
      for (let i = 0; i < results.rows.length; i++) {
        logs.push(results.rows.item(i));
      }
      return logs;
    } catch (error) {
      console.error('Error fetching verification logs:', error);
      return [];
    }
  }

  // --- Synchronization & Purge Operations ---
  async getPendingUsers(): Promise<UserProfile[]> {
    const db = this.getDB();
    try {
      const [results] = await db.executeSql("SELECT * FROM Users WHERE sync_status = 'PENDING';");
      const users: UserProfile[] = [];
      for (let i = 0; i < results.rows.length; i++) {
        users.push(results.rows.item(i));
      }
      return users;
    } catch (error) {
      console.error('Error fetching pending users:', error);
      return [];
    }
  }

  async getPendingLogs(): Promise<VerificationLog[]> {
    const db = this.getDB();
    try {
      const [results] = await db.executeSql("SELECT * FROM VerificationLogs WHERE sync_status = 'PENDING';");
      const logs: VerificationLog[] = [];
      for (let i = 0; i < results.rows.length; i++) {
        logs.push(results.rows.item(i));
      }
      return logs;
    } catch (error) {
      console.error('Error fetching pending logs:', error);
      return [];
    }
  }

  async markUsersSynced(userIds: string[]): Promise<void> {
    if (userIds.length === 0) return;
    const db = this.getDB();
    const placeholders = userIds.map(() => '?').join(',');
    try {
      await db.executeSql(
        `UPDATE Users SET sync_status = 'SYNCED' WHERE user_id IN (${placeholders});`,
        userIds
      );
    } catch (error) {
      console.error('Error updating users sync status:', error);
      throw error;
    }
  }

  async markLogsSynced(logIds: number[]): Promise<void> {
    if (logIds.length === 0) return;
    const db = this.getDB();
    const placeholders = logIds.map(() => '?').join(',');
    try {
      await db.executeSql(
        `UPDATE VerificationLogs SET sync_status = 'SYNCED' WHERE id IN (${placeholders});`,
        logIds
      );
    } catch (error) {
      console.error('Error updating logs sync status:', error);
      throw error;
    }
  }

  /**
   * Purges synced users and logs that are older than 24 hours to keep the local mobile database lightweight.
   */
  async purgeSyncedRecords(): Promise<{ usersPurged: number; logsPurged: number }> {
    const db = this.getDB();
    try {
      // Calculate timestamp for 24 hours ago
      const limitDate = new Date();
      limitDate.setHours(limitDate.getHours() - 24);
      const limitStr = limitDate.toISOString();

      // Purge synced logs older than 24 hours
      const [logResult] = await db.executeSql(
        "DELETE FROM VerificationLogs WHERE sync_status = 'SYNCED' AND timestamp < ?;",
        [limitStr]
      );
      
      // Purge synced users older than 24 hours
      const [userResult] = await db.executeSql(
        "DELETE FROM Users WHERE sync_status = 'SYNCED' AND registration_timestamp < ?;",
        [limitStr]
      );

      console.log(`Purged ${logResult.rowsAffected} synced logs and ${userResult.rowsAffected} synced users.`);
      return {
        usersPurged: userResult.rowsAffected,
        logsPurged: logResult.rowsAffected,
      };
    } catch (error) {
      console.error('Error purging synced records:', error);
      throw error;
    }
  }
}

export default new DatabaseService();
