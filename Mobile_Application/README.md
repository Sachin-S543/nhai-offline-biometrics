# NHAI Mobile-Based Offline Facial Recognition & Liveness System

This subdirectory contains the complete React Native mobile application source code designed for remote field operations in zero-network zones. The system uses edge-computed artificial intelligence models to authenticate users offline, logging events to a local SQLite database and automatically uploading records to the NHAI Datalake 3.0 API gateway once internet connectivity becomes available.

---

## Technical Architecture

The mobile app employs a 3-layer decoupled offline-first architecture:

1.  **UI & Screen Layer (React Native / TypeScript)**: Highly responsive screens designed using a curated NHAI-themed dark palette (gold, dark navy, teal status indicators).
2.  **Edge Compute Service Layer (Native TFLite Bridge)**: Bridges native Kotlin/Swift implementations for offline facial recognition and liveness detection.
3.  **Data & Synchronization Layer (SQLite & NetInfo)**: Stores records locally with synchronization statuses (`PENDING`/`SYNCED`) and monitors network state transitions to trigger automatic syncs and local disk purges.

```mermaid
graph TD
    A[Camera View / Vision Camera] -->|Frames| B(TFLiteBridge Native Module)
    B -->|Offline BlazeFace 1.5MB| C{Face Detected?}
    C -->|No / Multiple| A
    C -->|Yes: Single Face| D[Offline MobileFaceNet 4.0MB]
    D -->|Extract 128D Embedding| E[TFLiteBridgeService]
    E -->|Offline Euclidean Match| F[Local SQLite DB]
    E -->|Offline Eye Aspect Ratio Liveness| F
    F -->|Log Event PENDING_SYNC| G(NetInfo Monitor)
    G -->|Transition to Online| H[POST to AWS API Gateway]
    H -->|Status 200 OK| I[Mark SQLite records SYNCED]
    I -->|24h Cleanup Routine| J[Purge Synced Records from Mobile]
```

---

## Offline AI Models Sizing

To comply with strict package size constraints (<20MB), we leverage ultra-lightweight, quantized TensorFlow Lite models:

*   **BlazeFace (Face Detection)**: **~1.5 MB**
    *   Locates bounding boxes in real-time.
    *   Quantized to INT8/FP16 for mobile hardware acceleration.
*   **MobileFaceNet (Facial Embedding Generation)**: **~4.0 MB**
    *   Generates a highly discriminative 128D float embedding vector.
    *   Trained on large-scale face recognition datasets.
*   **Total Model Assets Sizing**: **~5.5 MB** (well under the 20MB constraint).

---

## Local Database Schemas (SQLite)

### Table: `Users`
Stores enrolled employee templates offline.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `user_id` | TEXT | PRIMARY KEY | Unique employee registration code |
| `user_name` | TEXT | NOT NULL | Employee full name |
| `face_encoding` | TEXT | NOT NULL | Serialized JSON array of 128 float values |
| `registration_timestamp`| TEXT | NOT NULL | ISO 8601 creation time |
| `sync_status` | TEXT | DEFAULT 'PENDING' | Sync state: `'PENDING'` or `'SYNCED'` |

### Table: `VerificationLogs`
Stores history of validation events offline.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique log transaction identifier |
| `user_id` | TEXT | - | Matched employee ID (or `'UNKNOWN'`) |
| `user_name` | TEXT | - | Matched employee name (or `'Unknown'`) |
| `confidence_score` | REAL | - | Match confidence level (`0.0%` - `100.0%`) |
| `liveness_passed` | INTEGER | - | Blink test indicator (`1` = Pass, `0` = Fail) |
| `verdict` | TEXT | - | Final decision: `'VERIFIED'`, `'UNKNOWN USER'`, `'REJECTED'` |
| `timestamp` | TEXT | - | ISO 8601 transaction log time |
| `sync_status` | TEXT | DEFAULT 'PENDING' | Sync state: `'PENDING'` or `'SYNCED'` |

---

## AWS Sync & Purge Mechanism

*   **Connectivity Monitoring**: A `NetInfo` subscription monitors network availability. Upon detecting an offline-to-online state transition, it fires a sync task.
*   **REST API Gateway Sync**:
    *   Pending profile enrollments are POSTed to `${AWS_API_GATEWAY_URL}/register`.
    *   Pending verification logs are POSTed to `${AWS_API_GATEWAY_URL}/verify-log`.
*   **Update Verification & Purge**:
    *   SQLite records are marked `'SYNCED'` only on HTTP `200 OK` status response codes.
    *   To keep the mobile database footprint minimal, a cleanup task deletes synced logs and users older than **24 hours**.

---

## Installation & Running

1.  Navigate to mobile folder:
    ```bash
    cd NHAI_Mobile_App
    ```
2.  Install dependencies:
    ```bash
    npm install
    ```
3.  Launch Android app:
    ```bash
    npm run android
    ```
4.  Launch iOS app:
    ```bash
    npm run ios
    ```
