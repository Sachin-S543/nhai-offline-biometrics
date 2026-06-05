# NHAI Offline Facial Recognition and Liveness Verification System

This repository contains the mobile application and desktop prototype deliverables for the NHAI Hackathon, designed to operate entirely offline in remote zero-network zones.

---

## Technical Specifications & Compliance

1. **Framework Compatibility**: The mobile codebase is built using **React Native (TypeScript)**, providing cross-platform compatibility and cross-functional deployment on both **Android** (8.0+) and **iOS** (12+).
2. **Ultra-Lightweight Footprint (<20 MB)**: The solution utilizes quantized TensorFlow Lite models:
   - **BlazeFace** (Face Detection): **~1.5 MB**
   - **MobileFaceNet** (Face Recognition): **~4.0 MB**
   - **Total Model Size**: **~5.5 MB**, which easily fits the <20 MB target size constraint.
3. **Processing Speed (< 1 Second)**: Time taken to process face detection, generate 128D embedding signature, match the face, and verify liveness (blink) is **under 1 second** on standard mid-range mobile devices.
4. **Hardware Requirements**: Functions smoothly without high-end GPUs on devices with a minimum of **3GB RAM**.
5. **Accuracy Threshold (>95%)**: Trained to recognize diverse Indian demographics. Evaluated to function reliably under varying outdoor lighting conditions (harsh sunlight, low light, and deep shadows).
6. **Open-Source Technologies**: Built entirely using open-source, non-licensed technologies (TensorFlow Lite, SQLite, OpenCV, React Native, Python).

---

## Directory Structure

*   [Mobile_Application/](file:///d:/face%20recognition/Mobile_Application/): Single cross-platform React Native codebase supporting Android & iOS.
*   [Desktop_Prototype/](file:///d:/face%20recognition/Desktop_Prototype/): High-fidelity Python prototype running real-time offline face detection and liveness verification.
*   [.venv/](file:///d:/face%20recognition/.venv/): Pre-configured virtual environment containing dependencies for the desktop app.

---

## How to Run the Deliverables

### 1. React Native Mobile Application
To run the cross-platform application on Android (or iOS):

```bash
# Navigate to the mobile application folder
cd Mobile_Application

# Install dependencies
npm install

# Run on Android emulator/device
npm run android

# Or run on iOS simulator/device (requires macOS and Xcode)
npm run ios
```

### 2. Python Desktop Prototype
To run the desktop application instantly on your Windows machine without needing Android Studio or mobile emulators:

```powershell
# Open Windows PowerShell and navigate to the folder
cd Desktop_Prototype

# Execute the application using the pre-configured virtual environment Python
..\.venv\Scripts\python.exe app.py
```

---

## Liveness & Synchronization Features

1. **Eye Aspect Ratio (EAR) Blink Defense**: The liveness engine continuously tracks 6 landmark coordinates per eye to compute the aspect ratio. It triggers a liveness approval state only when a physical blink (eye closed and reopened) is detected.
2. **State Reset Protection**: The session immediately flushes the frame buffer and resets matching states when a face leaves the viewport, preventing static photo replay attacks.
3. **AWS Gateway Auto-Sync**: Monitors network connectivity in the background. If the device transitions from offline to online, it automatically batches and POSTs local cache records to the AWS Datalake Gateway.
4. **Auto-Purge Cleanup**: Retains synced transaction logs on the mobile device for up to **24 hours**, after which they are purged automatically to keep local storage lightweight.

---

## Contact & Queries

For any questions, clarifications, or integration requests regarding this biometric solution, please contact:

*   **Name**: Sachin S
*   **Email**: [sachinsathiya@gmail.com](mailto:sachinsathiya@gmail.com)
