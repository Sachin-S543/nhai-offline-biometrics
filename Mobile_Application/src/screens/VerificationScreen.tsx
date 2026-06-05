import React, { useState, useEffect, useRef } from 'react';
import { StyleSheet, Text, View, TouchableOpacity, Alert, ActivityIndicator } from 'react-native';
import { Camera, useCameraDevices } from 'react-native-vision-camera';
import DatabaseService, { UserProfile } from '../services/DatabaseService';
import TFLiteBridgeService from '../services/TFLiteBridgeService';

interface VerificationScreenProps {
  navigation: any;
}

export default function VerificationScreen({ navigation }: VerificationScreenProps) {
  const [cameraActive, setCameraActive] = useState(false);
  const [enrolledUsers, setEnrolledUsers] = useState<UserProfile[]>([]);
  const [timeLeft, setTimeLeft] = useState(12.0);
  const [verdictText, setVerdictText] = useState('STANDBY');
  const [verdictColor, setVerdictColor] = useState('#9fb3c8');
  const [cardBg, setCardBg] = useState('#1b263b');

  // Match details state
  const [matchName, setMatchName] = useState('--');
  const [matchConf, setMatchConf] = useState('--');
  const [matchLiveness, setMatchLiveness] = useState('--');
  const [livenessColor, setLivenessColor] = useState('#e0e1dd');

  const cameraRef = useRef<Camera>(null);
  const timerRef = useRef<any>(null);
  const sessionActiveRef = useRef(false);
  const frameBufferRef = useRef<string[]>([]);
  const frameCounterRef = useRef(0);

  const devices = useCameraDevices();
  const device = devices.find((d: any) => d.position === 'front') || devices.find((d: any) => d.position === 'back');

  const loadEnrolledUsers = async () => {
    try {
      const users = await DatabaseService.getAllUsers();
      setEnrolledUsers(users);
    } catch (e) {
      console.error('Failed to load enrolled users:', e);
    }
  };

  useEffect(() => {
    loadEnrolledUsers();
  }, []);

  const toggleVerification = () => {
    if (cameraActive) {
      stopVerificationSession(false, 'Verification cancelled by user.');
    } else {
      startVerificationSession();
    }
  };

  const startVerificationSession = async () => {
    if (enrolledUsers.length === 0) {
      Alert.alert('No Profiles Found', 'Please enroll at least one profile before running verification.');
      return;
    }

    // Check camera permission
    const cameraPermission = await Camera.getCameraPermissionStatus();
    if (cameraPermission !== 'granted') {
      const newPermission = await Camera.requestCameraPermission();
      if (newPermission !== 'granted') {
        Alert.alert('Permission Denied', 'Camera access is required for verification.');
        return;
      }
    }

    setCameraActive(true);
    setTimeLeft(12.0);
    setVerdictText('ANALYZING...');
    setVerdictColor('#f5a623');
    setCardBg('#102a43');
    
    setMatchName('Searching...');
    setMatchConf('--');
    setMatchLiveness('Detecting Blink...');
    setLivenessColor('#f5a623');

    sessionActiveRef.current = true;
    frameBufferRef.current = [];
    frameCounterRef.current = 0;

    // Start countdown timer
    const startTime = Date.now();
    timerRef.current = setInterval(() => {
      const elapsed = (Date.now() - startTime) / 1000;
      const remaining = Math.max(0, 12.0 - elapsed);
      setTimeLeft(parseFloat(remaining.toFixed(1)));

      if (remaining <= 0) {
        // Session timeout - Reject verification
        handleTimeout();
      }
    }, 100);

    // Start frame processing loop
    runProcessingLoop();
  };

  const stopVerificationSession = (success: boolean, message?: string) => {
    sessionActiveRef.current = false;
    setCameraActive(false);

    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    if (!success) {
      setVerdictText('REJECTED');
      setVerdictColor('#e63946');
      setCardBg('#1b263b');
      if (message) {
        Alert.alert('Verification Failed', message);
      }
    } else {
      setVerdictText('VERIFIED');
      setVerdictColor('#2ec4b6');
      setCardBg('rgba(46, 196, 182, 0.1)');
    }
  };

  const handleTimeout = async () => {
    stopVerificationSession(false, 'Liveness timeout or unrecognized facial signature.');
    
    // Log failure event to database
    await DatabaseService.logVerification(
      'UNKNOWN',
      'Unknown',
      0.0,
      false,
      'REJECTED'
    );
  };

  const runProcessingLoop = async () => {
    if (!sessionActiveRef.current) return;

    try {
      if (cameraRef.current) {
        // Take a photo to simulate reading a frame from a stream
        const photo = await cameraRef.current.takePhoto({
          flash: 'off',
          qualityPrioritization: 'speed',
        });

        frameBufferRef.current.push(photo.path);
        
        // Keep frame buffer at 5 elements for rolling average EAR checks
        if (frameBufferRef.current.length > 5) {
          frameBufferRef.current.shift();
        }

        // Throttle face matching to every 3 frames to avoid processing lag
        if (frameCounterRef.current % 3 === 0) {
          // Detect face box offline
          const faces = await TFLiteBridgeService.detectFaces(photo.path);
          
          if (faces.length > 0) {
            // Generate face encoding embedding
            const embedding = await TFLiteBridgeService.getFaceEmbedding(photo.path, faces[0]);
            
            // Match against offline templates
            const matchResult = TFLiteBridgeService.matchFaceOffline(embedding, enrolledUsers);
            
            if (matchResult.matched) {
              setMatchName(matchResult.userName);
              setMatchConf(`${matchResult.confidence}%`);

              // Perform Liveness check
              if (frameBufferRef.current.length >= 2) {
                const liveness = await TFLiteBridgeService.performLivenessDetection(frameBufferRef.current);
                
                if (liveness.livenessPassed) {
                  setMatchLiveness('Passed');
                  setLivenessColor('#2ec4b6');

                  // Successful Match & Liveness check -> Approve access!
                  stopVerificationSession(true);
                  
                  // Log verification success
                  await DatabaseService.logVerification(
                    matchResult.userId,
                    matchResult.userName,
                    matchResult.confidence,
                    true,
                    'VERIFIED'
                  );

                  Alert.alert('Access Granted', `Identity successfully verified for '${matchResult.userName}'!`);
                  return;
                }
              }
            } else {
              setMatchName('Unknown');
              setMatchConf(`${matchResult.confidence}%`);
              setMatchLiveness('Detecting Blink...');
              setLivenessColor('#f5a623');
            }
          } else {
            setMatchName('No Face Detected');
            setMatchConf('--');
            setMatchLiveness('Detecting Blink...');
            setLivenessColor('#f5a623');
            frameBufferRef.current = [];
          }
        }

        frameCounterRef.current += 1;
      }
    } catch (error) {
      console.error('Frame processing loop failed:', error);
    }

    // Schedule next frame check in 250ms
    setTimeout(runProcessingLoop, 250);
  };

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
      sessionActiveRef.current = false;
    };
  }, []);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Identity Verification</Text>

      {/* Camera Preview Area */}
      <View style={styles.viewportContainer}>
        {cameraActive && device ? (
          <Camera
            ref={cameraRef}
            style={StyleSheet.absoluteFill}
            device={device}
            isActive={cameraActive}
            photo={true}
          />
        ) : (
          <View style={styles.placeholderCamera}>
            <Text style={styles.placeholderText}>Camera Feed Offline</Text>
          </View>
        )}
      </View>

      {/* Layout Details */}
      <View style={styles.detailsContainer}>
        {/* Left Column Controls */}
        <View style={styles.leftPane}>
          <TouchableOpacity 
            style={[styles.actionBtn, cameraActive ? styles.activeActionBtn : null]}
            onPress={toggleVerification}
          >
            <Text style={styles.actionBtnText}>
              {cameraActive ? 'Cancel Process' : 'Start Verification'}
            </Text>
          </TouchableOpacity>

          <View style={[styles.cardDetails, { backgroundColor: cardBg }]}>
            <Text style={styles.timerText}>Time Remaining: {timeLeft}s</Text>
            
            <View style={styles.rowItem}>
              <Text style={styles.detailLabel}>Name:</Text>
              <Text style={styles.detailVal}>{matchName}</Text>
            </View>

            <View style={styles.rowItem}>
              <Text style={styles.detailLabel}>Confidence:</Text>
              <Text style={styles.detailVal}>{matchConf}</Text>
            </View>

            <View style={styles.rowItem}>
              <Text style={styles.detailLabel}>Liveness:</Text>
              <Text style={[styles.detailVal, { color: livenessColor }]}>{matchLiveness}</Text>
            </View>
          </View>

          {/* Decision Panel */}
          <View style={styles.decisionPanel}>
            <Text style={styles.decisionTitle}>VERIFICATION DECISION</Text>
            <Text style={[styles.decisionText, { color: verdictColor }]}>{verdictText}</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0d1b2a',
    padding: 20,
  },
  title: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#e0a96d',
    marginBottom: 15,
  },
  viewportContainer: {
    height: 250,
    backgroundColor: '#0b132b',
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#415a77',
    marginBottom: 15,
  },
  placeholderCamera: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  placeholderText: {
    color: '#5c677d',
    fontSize: 14,
  },
  detailsContainer: {
    flex: 1,
  },
  leftPane: {
    flex: 1,
  },
  actionBtn: {
    backgroundColor: '#e0a96d',
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
    marginBottom: 15,
  },
  activeActionBtn: {
    backgroundColor: '#e63946',
  },
  actionBtnText: {
    color: '#1b263b',
    fontWeight: 'bold',
    fontSize: 15,
  },
  cardDetails: {
    padding: 15,
    borderRadius: 10,
    marginBottom: 15,
    borderWidth: 1,
    borderColor: '#415a77',
  },
  timerText: {
    color: '#f8f9fa',
    fontWeight: 'bold',
    fontSize: 14,
    marginBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#415a77',
    paddingBottom: 6,
  },
  rowItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  detailLabel: {
    color: '#8d99ae',
    fontSize: 13,
  },
  detailVal: {
    color: '#f8f9fa',
    fontWeight: 'bold',
    fontSize: 13,
  },
  decisionPanel: {
    backgroundColor: '#1b263b',
    borderRadius: 10,
    padding: 15,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: '#415a77',
  },
  decisionTitle: {
    fontSize: 10,
    fontWeight: 'bold',
    color: '#8d99ae',
    letterSpacing: 0.5,
    marginBottom: 4,
  },
  decisionText: {
    fontSize: 20,
    fontWeight: 'bold',
    letterSpacing: 1.0,
  },
});
