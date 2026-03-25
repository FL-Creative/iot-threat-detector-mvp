# IoT Threat Detector (ML) - MVP Demo

A small end-to-end demo:
1. Device simulator generates "normal" then "attack-like" telemetry.
2. Backend ingests telemetry and asks the ML service for anomaly/threat scores.
3. Frontend streams threats via WebSocket.

## What to run

## Prerequisites
- Node.js (for the backend)
- Python 3.10+ (for the ML service and simulator)

### 1) Install backend dependencies (Node)
```powershell
cd .\backend
npm install
```

### 2) Install ML service dependencies (Python)
```powershell
cd ..\ml_service
pip install -r .\requirements.txt
```

### 3) Start the ML service
```powershell
uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

### 4) Start the backend
In another terminal:
```powershell
cd ..\backend
node server.js
```

### 5) Start the device simulator
In another terminal:
```powershell
cd ..\device_simulator
pip install -r .\requirements.txt
python .\simulate.py
```

### 6) Open the web UI
Go to: `http://127.0.0.1:3000`

## Notes / Limits
- This uses an unsupervised baseline model (`IsolationForest`) per device.
- It is a demo for architecture and end-to-end plumbing, not a production IDS/IPS.

