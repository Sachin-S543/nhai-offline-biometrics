import NetInfo, { NetInfoState } from '@react-native-community/netinfo';
import DatabaseService, { UserProfile, VerificationLog } from './DatabaseService';

const AWS_API_GATEWAY_URL = 'https://api.nhai.gov.in/datalake3/sync';

class SyncService {
  private isSyncing = false;
  private isConnected = false;

  initSyncListener(): void {
    // Listen to network status changes
    NetInfo.addEventListener((state: NetInfoState) => {
      const prevConnected = this.isConnected;
      this.isConnected = !!state.isConnected && !!state.isInternetReachable;

      console.log(`Network status changed: Connected = ${this.isConnected}`);

      // If transition from offline to online occurred, trigger sync immediately
      if (this.isConnected && !prevConnected) {
        console.log('Internet connection restored. Triggering auto-synchronization...');
        this.syncPendingData();
      }
    });
  }

  async syncPendingData(): Promise<{ success: boolean; usersSynced: number; logsSynced: number; purged: { usersPurged: number; logsPurged: number } }> {
    if (this.isSyncing) {
      console.log('Synchronization already in progress. Skipping...');
      return { success: false, usersSynced: 0, logsSynced: 0, purged: { usersPurged: 0, logsPurged: 0 } };
    }

    if (!this.isConnected) {
      console.log('Device is offline. Synchronization postponed.');
      return { success: false, usersSynced: 0, logsSynced: 0, purged: { usersPurged: 0, logsPurged: 0 } };
    }

    this.isSyncing = true;
    let usersSyncedCount = 0;
    let logsSyncedCount = 0;
    let purgedResult = { usersPurged: 0, logsPurged: 0 };

    try {
      console.log('Fetching pending records from SQLite...');
      const pendingUsers = await DatabaseService.getPendingUsers();
      const pendingLogs = await DatabaseService.getPendingLogs();

      if (pendingUsers.length === 0 && pendingLogs.length === 0) {
        console.log('No pending registrations or logs to sync.');
        this.isSyncing = false;
        return { success: true, usersSynced: 0, logsSynced: 0, purged: purgedResult };
      }

      console.log(`Syncing ${pendingUsers.length} users and ${pendingLogs.length} logs to AWS Gateway...`);

      // 1. Sync User Registrations
      if (pendingUsers.length > 0) {
        const successUserIds = await this.uploadUsersToAWS(pendingUsers);
        if (successUserIds.length > 0) {
          await DatabaseService.markUsersSynced(successUserIds);
          usersSyncedCount = successUserIds.length;
        }
      }

      // 2. Sync Verification Logs
      if (pendingLogs.length > 0) {
        const successLogIds = await this.uploadLogsToAWS(pendingLogs);
        if (successLogIds.length > 0) {
          await DatabaseService.markLogsSynced(successLogIds);
          logsSyncedCount = successLogIds.length;
        }
      }

      // 3. Trigger Purge Mechanism for records older than 24 hours to keep local SQLite size minimal
      purgedResult = await DatabaseService.purgeSyncedRecords();

      console.log('Sync process completed successfully.');
      this.isSyncing = false;
      return {
        success: true,
        usersSynced: usersSyncedCount,
        logsSynced: logsSyncedCount,
        purged: purgedResult
      };
    } catch (error) {
      console.error('Error during data sync:', error);
      this.isSyncing = false;
      return { success: false, usersSynced: usersSyncedCount, logsSynced: logsSyncedCount, purged: purgedResult };
    }
  }

  private async uploadUsersToAWS(users: UserProfile[]): Promise<string[]> {
    const successIds: string[] = [];

    // Process batch sync / individual sync
    for (const user of users) {
      try {
        const response = await fetch(`${AWS_API_GATEWAY_URL}/register`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            userId: user.user_id,
            userName: user.user_name,
            faceEncoding: JSON.parse(user.face_encoding),
            timestamp: user.registration_timestamp,
          }),
        });

        if (response.ok) {
          successIds.push(user.user_id);
          console.log(`Synced user profile successfully: ${user.user_id}`);
        } else {
          console.warn(`Failed to sync user ${user.user_id}. Status: ${response.status}`);
        }
      } catch (error) {
        console.error(`Network error syncing user ${user.user_id}:`, error);
        // Break early if it looks like we lost connection again during sync
        break;
      }
    }

    return successIds;
  }

  private async uploadLogsToAWS(logs: VerificationLog[]): Promise<number[]> {
    const successIds: number[] = [];

    for (const log of logs) {
      if (log.id === undefined) continue;
      try {
        const response = await fetch(`${AWS_API_GATEWAY_URL}/verify-log`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            logId: log.id,
            userId: log.user_id,
            userName: log.user_name,
            confidenceScore: log.confidence_score,
            livenessPassed: log.liveness_passed === 1,
            verdict: log.verdict,
            timestamp: log.timestamp,
          }),
        });

        if (response.ok) {
          successIds.push(log.id);
          console.log(`Synced verification log successfully: ${log.id}`);
        } else {
          console.warn(`Failed to sync log ${log.id}. Status: ${response.status}`);
        }
      } catch (error) {
        console.error(`Network error syncing log ${log.id}:`, error);
        // Break early if we lost network connection
        break;
      }
    }

    return successIds;
  }

  getOnlineStatus(): boolean {
    return this.isConnected;
  }
}

export default new SyncService();
