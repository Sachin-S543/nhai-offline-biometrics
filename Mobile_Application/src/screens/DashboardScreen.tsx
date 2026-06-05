import React, { useState, useEffect } from 'react';
import { StyleSheet, Text, View, TouchableOpacity, ScrollView, ActivityIndicator, Alert } from 'react-native';
import DatabaseService from '../services/DatabaseService';
import SyncService from '../services/SyncService';

interface DashboardScreenProps {
  navigation: any;
}

export default function DashboardScreen({ navigation }: DashboardScreenProps) {
  const [profileCount, setProfileCount] = useState(0);
  const [pendingSyncUsers, setPendingSyncUsers] = useState(0);
  const [pendingSyncLogs, setPendingSyncLogs] = useState(0);
  const [isOnline, setIsOnline] = useState(false);
  const [syncing, setSyncing] = useState(false);

  const loadStats = async () => {
    try {
      const users = await DatabaseService.getAllUsers();
      setProfileCount(users.length);

      const pendingUsers = await DatabaseService.getPendingUsers();
      setPendingSyncUsers(pendingUsers.length);

      const pendingLogs = await DatabaseService.getPendingLogs();
      setPendingSyncLogs(pendingLogs.length);

      setIsOnline(SyncService.getOnlineStatus());
    } catch (e) {
      console.error('Failed to load dashboard metrics:', e);
    }
  };

  useEffect(() => {
    loadStats();
    
    // Subscribe to updates when screen focuses
    const unsubscribe = navigation.addListener('focus', () => {
      loadStats();
    });

    return unsubscribe;
  }, [navigation]);

  const handleManualSync = async () => {
    if (!isOnline) {
      Alert.alert('Offline Mode', 'Unable to sync. Please ensure the device is connected to the internet.');
      return;
    }

    setSyncing(true);
    try {
      const result = await SyncService.syncPendingData();
      if (result.success) {
        Alert.alert(
          'Synchronization Success',
          `Successfully uploaded:\n• ${result.usersSynced} registrations\n• ${result.logsSynced} verification logs\nPurged ${result.purged.logsPurged + result.purged.usersPurged} legacy records.`
        );
        loadStats();
      } else {
        Alert.alert('Sync Incomplete', 'No data was uploaded or the server returned an error.');
      }
    } catch (error) {
      Alert.alert('Sync Error', 'An unexpected error occurred during AWS gateway upload.');
    } finally {
      setSyncing(false);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.contentContainer}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>NHAI BIOMETRICS</Text>
        <Text style={styles.subtitle}>Datalake 3.0 Verification Hub</Text>
      </View>

      {/* Online/Offline Status Indicator */}
      <View style={[styles.statusBanner, isOnline ? styles.onlineBanner : styles.offlineBanner]}>
        <View style={[styles.statusDot, isOnline ? styles.onlineDot : styles.offlineDot]} />
        <Text style={styles.statusText}>
          {isOnline ? 'SYSTEM ONLINE — AWS AUTOSYNC ACTIVE' : 'SYSTEM OFFLINE — EDGE SECURITY ACTIVE'}
        </Text>
      </View>

      {/* Metrics Row */}
      <View style={styles.metricsRow}>
        <View style={styles.metricCard}>
          <Text style={styles.metricLabel}>ENROLLED PROFILES</Text>
          <Text style={styles.metricValue}>{profileCount}</Text>
        </View>

        <View style={styles.metricCard}>
          <Text style={styles.metricLabel}>PENDING GATEWAY</Text>
          <Text style={[styles.metricValue, pendingSyncLogs + pendingSyncUsers > 0 ? styles.accentAlert : null]}>
            {pendingSyncUsers + pendingSyncLogs}
          </Text>
        </View>
      </View>

      {/* Control Panel Card */}
      <View style={styles.panelCard}>
        <Text style={styles.panelTitle}>AWS Sync & Purge Center</Text>
        <Text style={styles.panelDesc}>
          Pending sync queues automatically clear when cellular or Wi-Fi connectivity recovers. Press below to initiate manual sync.
        </Text>

        <View style={styles.syncProgressContainer}>
          <View style={styles.progressBarItem}>
            <Text style={styles.progressLabel}>Pending Profiles:</Text>
            <Text style={styles.progressValue}>{pendingSyncUsers}</Text>
          </View>
          <View style={styles.progressBarItem}>
            <Text style={styles.progressLabel}>Pending Logs:</Text>
            <Text style={styles.progressValue}>{pendingSyncLogs}</Text>
          </View>
        </View>

        <TouchableOpacity
          style={[styles.syncButton, syncing ? styles.buttonDisabled : null]}
          onPress={handleManualSync}
          disabled={syncing}
        >
          {syncing ? (
            <ActivityIndicator color="#1b263b" />
          ) : (
            <Text style={styles.syncButtonText}>Sync with AWS Datalake</Text>
          )}
        </TouchableOpacity>
      </View>

      {/* Navigation Shortcuts */}
      <View style={styles.shortcutContainer}>
        <TouchableOpacity
          style={styles.shortcutBtn}
          onPress={() => navigation.navigate('Verification')}
        >
          <Text style={styles.shortcutBtnText}>Verify Employee</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.shortcutBtn, styles.shortcutSecondary]}
          onPress={() => navigation.navigate('Enrollment')}
        >
          <Text style={styles.shortcutBtnSecondaryText}>Register Profile</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0d1b2a',
  },
  contentContainer: {
    padding: 20,
    paddingBottom: 40,
  },
  header: {
    marginTop: 20,
    marginBottom: 20,
  },
  title: {
    fontFamily: 'System',
    fontSize: 28,
    fontWeight: 'bold',
    color: '#e0a96d',
    letterSpacing: 1.5,
  },
  subtitle: {
    fontSize: 14,
    color: '#8d99ae',
    marginTop: 4,
  },
  statusBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 10,
    paddingHorizontal: 15,
    borderRadius: 8,
    marginBottom: 20,
  },
  onlineBanner: {
    backgroundColor: 'rgba(46, 196, 182, 0.15)',
    borderColor: '#2ec4b6',
    borderWidth: 1,
  },
  offlineBanner: {
    backgroundColor: 'rgba(230, 57, 70, 0.15)',
    borderColor: '#e63946',
    borderWidth: 1,
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 10,
  },
  onlineDot: {
    backgroundColor: '#2ec4b6',
  },
  offlineDot: {
    backgroundColor: '#e63946',
  },
  statusText: {
    fontSize: 11,
    fontWeight: 'bold',
    color: '#f8f9fa',
    letterSpacing: 0.5,
  },
  metricsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 20,
  },
  metricCard: {
    flex: 1,
    backgroundColor: '#1b263b',
    padding: 20,
    borderRadius: 12,
    marginHorizontal: 5,
    borderWidth: 1,
    borderColor: '#415a77',
  },
  metricLabel: {
    fontSize: 10,
    fontWeight: 'bold',
    color: '#e0a96d',
    marginBottom: 10,
  },
  metricValue: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#f8f9fa',
  },
  accentAlert: {
    color: '#f5a623',
  },
  panelCard: {
    backgroundColor: '#1b263b',
    padding: 20,
    borderRadius: 12,
    marginBottom: 25,
    borderWidth: 1,
    borderColor: '#415a77',
  },
  panelTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#f8f9fa',
    marginBottom: 8,
  },
  panelDesc: {
    fontSize: 12,
    color: '#8d99ae',
    lineHeight: 18,
    marginBottom: 15,
  },
  syncProgressContainer: {
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: '#415a77',
    paddingVertical: 12,
    marginBottom: 15,
  },
  progressBarItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  progressLabel: {
    color: '#e0e1dd',
    fontSize: 13,
  },
  progressValue: {
    color: '#e0a96d',
    fontWeight: 'bold',
    fontSize: 13,
  },
  syncButton: {
    backgroundColor: '#e0a96d',
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  syncButtonText: {
    color: '#1b263b',
    fontWeight: 'bold',
    fontSize: 15,
  },
  shortcutContainer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  shortcutBtn: {
    flex: 1,
    backgroundColor: '#415a77',
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
    marginHorizontal: 5,
  },
  shortcutSecondary: {
    backgroundColor: 'transparent',
    borderWidth: 1,
    borderColor: '#e0a96d',
  },
  shortcutBtnText: {
    color: '#f8f9fa',
    fontWeight: 'bold',
    fontSize: 14,
  },
  shortcutBtnSecondaryText: {
    color: '#e0a96d',
    fontWeight: 'bold',
    fontSize: 14,
  },
});
