from __future__ import annotations

from typing import Dict, List

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sklearn.ensemble import IsolationForest

app = FastAPI(title="IoT Threat Detector ML Service")

FEATURE_DIM = 5


class FitRequest(BaseModel):
    deviceId: str = Field(min_length=1)
    X: List[List[float]]


class PredictRequest(BaseModel):
    deviceId: str = Field(min_length=1)
    X: List[float]


class DeviceModel:
    def __init__(self, model: IsolationForest, threshold: float):
        self.model = model
        self.threshold = float(threshold)


models: Dict[str, DeviceModel] = {}


def validate_matrix(X: List[List[float]]) -> np.ndarray:
    if not isinstance(X, list) or len(X) == 0:
        raise HTTPException(status_code=400, detail="X must be a non-empty list of vectors")
    arr = np.asarray(X, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != FEATURE_DIM:
        raise HTTPException(
            status_code=400,
            detail=f"X must have shape [n_samples, {FEATURE_DIM}] but got {arr.shape}",
        )
    if not np.all(np.isfinite(arr)):
        raise HTTPException(status_code=400, detail="X contains non-finite values")
    return arr


def validate_vector(x: List[float]) -> np.ndarray:
    arr = np.asarray(x, dtype=float)
    if arr.shape != (FEATURE_DIM,):
        raise HTTPException(
            status_code=400,
            detail=f"X must be a vector of length {FEATURE_DIM} but got shape {arr.shape}",
        )
    if not np.all(np.isfinite(arr)):
        raise HTTPException(status_code=400, detail="X contains non-finite values")
    return arr


@app.post("/fit")
def fit(req: FitRequest):
    X = validate_matrix(req.X)
    device_id = req.deviceId

    # IsolationForest learns a "normal" region from baseline telemetry.
    model = IsolationForest(
        n_estimators=250,
        contamination=0.01,
        random_state=42,
    )
    model.fit(X)

    # IsolationForest's decision_function: higher => more normal.
    scores = model.decision_function(X)
    # Threat threshold: mark points in the bottom 1% tail as threats.
    threshold = float(np.quantile(scores, 0.01))

    models[device_id] = DeviceModel(model=model, threshold=threshold)
    return {"ok": True, "deviceId": device_id, "threshold": threshold, "featureDim": FEATURE_DIM}


@app.post("/predict")
def predict(req: PredictRequest):
    if req.deviceId not in models:
        raise HTTPException(status_code=404, detail="No baseline model found. Call /fit first.")

    x = validate_vector(req.X)
    dm = models[req.deviceId]

    score = float(dm.model.decision_function([x])[0])
    threat = bool(score < dm.threshold)

    return {"ok": True, "deviceId": req.deviceId, "score": score, "threshold": dm.threshold, "threat": threat}

