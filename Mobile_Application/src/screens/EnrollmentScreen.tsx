import React, { useState, useRef } from 'react';
import { StyleSheet, Text, View, TextInput, TouchableOpacity, Alert, ActivityIndicator } from 'react-native';
import { Camera, useCameraDevices } from 'react-native-vision-camera';
import DatabaseService from '../services/DatabaseService';
import TFLiteBridgeService from '../services/TFLiteBridgeService';

interface EnrollmentScreenProps {
  navigation: any;
}

export default function EnrollmentScreen({ navigation }: EnrollmentScreenProps) {
  const [userId, setUserId] = useState('');
  const [userName, setUserName] = useState('');
  const [cameraActive, setCameraActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusText, setStatusText] = useState('Enter details and start camera');
  const [statusColor, setStatusColor] = useState('#8d99ae');

  const cameraRef = useRef<Camera>(null);
  const devices = useCameraDevices();
  const device = devices.find((d: any) => d.position === 'front') || devices.find((d: any) => d.position === 'back');

  const startCamera = async () => {
    if (!userId.trim() || !userName.trim()) {
      Alert.alert('Details Missing', 'Please enter both User ID and User Name before starting enrollment.');
      return;
    }

    // Check camera permission
    const cameraPermission = await Camera.getCameraPermissionStatus();
    if (cameraPermission !== 'granted') {
      const newPermission = await Camera.requestCameraPermission();
      if (newPermission !== 'granted') {
        Alert.alert('Permission Denied', 'Camera access is required for facial enrollment.');
        return;
      }
    }

    setCameraActive(true);
    setStatusText('Align face inside the frame');
    setStatusColor('#e0a96d');
  };

  const stopCamera = () => {
    setCameraActive(false);
    setStatusText('Enter details and start camera');
    setStatusColor('#8d99ae');
  };

  const handleCapture = async () => {
    if (!cameraRef.current) {
      Alert.alert('Camera Error', 'Camera interface is not ready.');
      return;
    }

    setLoading(true);
    setStatusText('Processing snapshot...');
    setStatusColor('#f5a623');

    try {
      // Capture a single frame
      const photo = await cameraRef.current.takePhoto({
        flash: 'off',
        qualityPrioritization: 'quality',
      });

      console.log('Frame captured:', photo.path);

      // 1. Blurriness Check (Simulated locally or via native code)
      // In production, we pass the local image path to TFLiteBridge
      const faces = await TFLiteBridgeService.detectFaces(photo.path);
      
      if (faces.length === 0) {
        setStatusText('Status: No face detected. Realignment needed.');
        setStatusColor('#e63946');
        Alert.alert('Enrollment Failed', 'No face detected in the photo. Please look directly at the camera.');
        setLoading(false);
        return;
      }

      if (faces.length > 1) {
        setStatusText('Status: Multiple faces. Only one person allowed.');
        setStatusColor('#e63946');
        Alert.alert('Enrollment Failed', 'Multiple faces detected. Ensure only one person is in view.');
        setLoading(false);
        return;
      }

      // 2. Offline 128D Embedding Generation using MobileFaceNet
      const embedding = await TFLiteBridgeService.getFaceEmbedding(photo.path, faces[0]);

      // 3. Save to local SQLite
      await DatabaseService.registerUser(userId.trim(), userName.trim(), embedding);

      setStatusText('Status: Registration completed successfully!');
      setStatusColor('#2ec4b6');
      
      Alert.alert(
        'Success', 
        `Profile for '${userName}' registered successfully offline!`,
        [
          {
            text: 'OK',
            onPress: () => {
              stopCamera();
              setUserId('');
              setUserName('');
              navigation.navigate('Dashboard');
            }
          }
        ]
      );
    } catch (error: any) {
      console.error(error);
      setStatusText('Status: Capture execution error');
      setStatusColor('#e63946');
      Alert.alert('Error', error.message || 'An error occurred during facial enrollment.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Face Registration</Text>

      {/* Camera Viewport Area */}
      <View style={styles.viewportContainer}>
        {cameraActive && device ? (
          <View style={styles.cameraWrapper}>
            <Camera
              ref={cameraRef}
              style={StyleSheet.absoluteFill}
              device={device}
              isActive={cameraActive}
              photo={true}
            />
            {/* Visual alignment box overlay */}
            <View style={styles.overlayFrame}>
              <View style={styles.alignmentBox} />
            </View>
          </View>
        ) : (
          <View style={styles.placeholderCamera}>
            <Text style={styles.placeholderText}>Camera Feed Offline</Text>
            {loading && <ActivityIndicator size="large" color="#e0a96d" style={styles.loader} />}
          </View>
        )}
      </View>

      {/* Status Bar */}
      <View style={styles.statusBar}>
        <Text style={[styles.statusLabel, { color: statusColor }]}>{statusText}</Text>
      </View>

      {/* Configuration Fields Panel */}
      <View style={styles.formContainer}>
        <View style={styles.inputGroup}>
          <Text style={styles.inputLabel}>Employee ID (Unique)</Text>
          <TextInput
            style={[styles.textInput, cameraActive ? styles.inputDisabled : null]}
            placeholder="e.g. EMP4092"
            placeholderTextColor="#5c677d"
            value={userId}
            onChangeText={setUserId}
            editable={!cameraActive}
            autoCapitalize="characters"
          />
        </View>

        <View style={styles.inputGroup}>
          <Text style={styles.inputLabel}>Full Name</Text>
          <TextInput
            style={[styles.textInput, cameraActive ? styles.inputDisabled : null]}
            placeholder="e.g. Rajesh Kumar"
            placeholderTextColor="#5c677d"
            value={userName}
            onChangeText={setUserName}
            editable={!cameraActive}
          />
        </View>

        {/* Action Controls */}
        <View style={styles.actionButtons}>
          {!cameraActive ? (
            <TouchableOpacity style={styles.primaryBtn} onPress={startCamera}>
              <Text style={styles.primaryBtnText}>Start Camera</Text>
            </TouchableOpacity>
          ) : (
            <>
              <TouchableOpacity 
                style={[styles.captureBtn, loading ? styles.buttonDisabled : null]} 
                onPress={handleCapture}
                disabled={loading}
              >
                {loading ? (
                  <ActivityIndicator color="#1b263b" />
                ) : (
                  <Text style={styles.captureBtnText}>Capture & Register</Text>
                )}
              </TouchableOpacity>

              <TouchableOpacity style={styles.cancelBtn} onPress={stopCamera} disabled={loading}>
                <Text style={styles.cancelBtnText}>Cancel</Text>
              </TouchableOpacity>
            </>
          )}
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
    textAlign: 'left',
  },
  viewportContainer: {
    height: 280,
    backgroundColor: '#0b132b',
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#415a77',
    position: 'relative',
    marginBottom: 15,
  },
  cameraWrapper: {
    flex: 1,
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
  loader: {
    marginTop: 20,
  },
  overlayFrame: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  alignmentBox: {
    width: 180,
    height: 220,
    borderWidth: 2,
    borderColor: '#2ec4b6',
    borderStyle: 'dashed',
    borderRadius: 120,
  },
  statusBar: {
    alignItems: 'center',
    marginBottom: 15,
  },
  statusLabel: {
    fontSize: 14,
    fontWeight: 'bold',
    textAlign: 'center',
  },
  formContainer: {
    backgroundColor: '#1b263b',
    padding: 20,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#415a77',
  },
  inputGroup: {
    marginBottom: 15,
  },
  inputLabel: {
    fontSize: 12,
    fontWeight: 'bold',
    color: '#e0a96d',
    marginBottom: 6,
  },
  textInput: {
    backgroundColor: '#0d1b2a',
    borderColor: '#415a77',
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    color: '#f8f9fa',
    fontSize: 14,
  },
  inputDisabled: {
    opacity: 0.6,
    backgroundColor: '#14213d',
  },
  actionButtons: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 10,
  },
  primaryBtn: {
    flex: 1,
    backgroundColor: '#e0a96d',
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
  },
  primaryBtnText: {
    color: '#1b263b',
    fontWeight: 'bold',
    fontSize: 15,
  },
  captureBtn: {
    flex: 2,
    backgroundColor: '#2ec4b6',
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
    marginRight: 10,
  },
  captureBtnText: {
    color: '#1b263b',
    fontWeight: 'bold',
    fontSize: 15,
  },
  cancelBtn: {
    flex: 1,
    borderColor: '#e63946',
    borderWidth: 1,
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: 'center',
  },
  cancelBtnText: {
    color: '#e63946',
    fontWeight: 'bold',
    fontSize: 15,
  },
  buttonDisabled: {
    opacity: 0.6,
  },
});
