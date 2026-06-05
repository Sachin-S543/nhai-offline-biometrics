import React, { useState, useEffect } from 'react';
import { StyleSheet, Text, View, FlatList, TouchableOpacity, ActivityIndicator } from 'react-native';
import DatabaseService, { VerificationLog } from '../services/DatabaseService';

interface LogsScreenProps {
  navigation: any;
}

export default function LogsScreen({ navigation }: LogsScreenProps) {
  const [logs, setLogs] = useState<VerificationLog[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const data = await DatabaseService.getVerificationLogs();
      setLogs(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
    
    const unsubscribe = navigation.addListener('focus', () => {
      fetchLogs();
    });

    return unsubscribe;
  }, [navigation]);

  const getVerdictStyle = (verdict: string) => {
    switch (verdict) {
      case 'VERIFIED':
        return styles.verdictVerified;
      case 'UNKNOWN USER':
        return styles.verdictUnknown;
      default:
        return styles.verdictRejected;
    }
  };

  const formatTimestamp = (isoString: string) => {
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch {
      return isoString;
    }
  };

  const renderLogItem = ({ item, index }: { item: VerificationLog; index: number }) => (
    <View style={[styles.logRow, index % 2 === 0 ? styles.rowEven : styles.rowOdd]}>
      <View style={styles.logHeader}>
        <Text style={styles.logUser}>{item.user_name} ({item.user_id})</Text>
        <Text style={[styles.logVerdict, getVerdictStyle(item.verdict)]}>{item.verdict}</Text>
      </View>
      <View style={styles.logDetails}>
        <Text style={styles.logMeta}>Conf: {item.confidence_score.toFixed(1)}% | Liveness: {item.liveness_passed === 1 ? 'Passed' : 'Failed'}</Text>
        <Text style={[styles.syncStatus, item.sync_status === 'SYNCED' ? styles.syncSynced : styles.syncPending]}>
          {item.sync_status}
        </Text>
      </View>
      <Text style={styles.logTime}>{formatTimestamp(item.timestamp)}</Text>
    </View>
  );

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Audit Logs</Text>
        <TouchableOpacity style={styles.refreshBtn} onPress={fetchLogs} disabled={loading}>
          {loading ? (
            <ActivityIndicator size="small" color="#f8f9fa" />
          ) : (
            <Text style={styles.refreshBtnText}>Refresh</Text>
          )}
        </TouchableOpacity>
      </View>

      <FlatList
        data={logs}
        keyExtractor={(item: VerificationLog) => (item.id !== undefined ? item.id.toString() : Math.random().toString())}
        renderItem={renderLogItem}
        contentContainerStyle={styles.listContainer}
        ListEmptyComponent={
          <View style={styles.emptyContainer}>
            <Text style={styles.emptyText}>No local verification logs available.</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0d1b2a',
    padding: 20,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 20,
  },
  title: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#e0a96d',
  },
  refreshBtn: {
    backgroundColor: '#415a77',
    paddingHorizontal: 15,
    paddingVertical: 8,
    borderRadius: 6,
    justifyContent: 'center',
    alignItems: 'center',
  },
  refreshBtnText: {
    color: '#f8f9fa',
    fontWeight: 'bold',
    fontSize: 12,
  },
  listContainer: {
    paddingBottom: 20,
  },
  logRow: {
    padding: 15,
    borderRadius: 8,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#415a77',
  },
  rowEven: {
    backgroundColor: '#1b263b',
  },
  rowOdd: {
    backgroundColor: '#14213d',
  },
  logHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 6,
  },
  logUser: {
    color: '#f8f9fa',
    fontWeight: 'bold',
    fontSize: 14,
  },
  logVerdict: {
    fontSize: 10,
    fontWeight: 'bold',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  verdictVerified: {
    backgroundColor: 'rgba(46, 196, 182, 0.2)',
    color: '#2ec4b6',
  },
  verdictUnknown: {
    backgroundColor: 'rgba(245, 166, 35, 0.2)',
    color: '#f5a623',
  },
  verdictRejected: {
    backgroundColor: 'rgba(230, 57, 70, 0.2)',
    color: '#e63946',
  },
  logDetails: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 6,
  },
  logMeta: {
    color: '#8d99ae',
    fontSize: 12,
  },
  syncStatus: {
    fontSize: 9,
    fontWeight: 'bold',
    paddingHorizontal: 5,
    paddingVertical: 2,
    borderRadius: 3,
  },
  syncSynced: {
    backgroundColor: '#2ec4b6',
    color: '#1b263b',
  },
  syncPending: {
    backgroundColor: '#e63946',
    color: '#f8f9fa',
  },
  logTime: {
    color: '#5c677d',
    fontSize: 10,
    textAlign: 'right',
  },
  emptyContainer: {
    padding: 40,
    alignItems: 'center',
  },
  emptyText: {
    color: '#5c677d',
    fontSize: 14,
  },
});
