from __future__ import annotations

import random
import time
from typing import Dict, List

import requests

BACKEND_URL = "http://127.0.0.1:3000"
DEVICE_ID = "device-1"

# Must match backend FEATURE_ORDER.
FEATURES = ["cpu", "mem", "connCount", "portScanCount", "dnsEntropy"]


def jitter(x: float, pct: float = 0.15) -> float:
    return float(x * (1.0 + random.uniform(-pct, pct)))


def normal_features() -> Dict[str, float]:
    return {
        "cpu": jitter(random.uniform(8, 28)),
        "mem": jitter(random.uniform(18, 40)),
        "connCount": jitter(random.uniform(0, 5)),
        "portScanCount": jitter(random.uniform(0, 1)),
        "dnsEntropy": jitter(random.uniform(2.0, 3.5), pct=0.08),
    }


def attack_features() -> Dict[str, float]:
    return {
        "cpu": jitter(random.uniform(60, 92), pct=0.18),
        "mem": jitter(random.uniform(45, 88), pct=0.12),
        "connCount": jitter(random.uniform(50, 150), pct=0.22),
        "portScanCount": jitter(random.uniform(20, 60), pct=0.25),
        "dnsEntropy": jitter(random.uniform(4.5, 7.5), pct=0.18),
    }


def features_to_vector(f: Dict[str, float]) -> List[float]:
    return [float(f[k]) for k in FEATURES]


def main():
    # 1) Fit baseline model using "normal" telemetry.
    baseline_samples = 300
    samples = [features_to_vector(normal_features()) for _ in range(baseline_samples)]

    print(f"[sim] Fitting baseline for {DEVICE_ID} with {baseline_samples} normal samples...")
    r = requests.post(f"{BACKEND_URL}/api/baseline", json={"deviceId": DEVICE_ID, "samples": samples}, timeout=30)
    r.raise_for_status()
    print(f"[sim] Baseline fit response: {r.json()}")

    # 2) Stream telemetry; switch to attack after a while.
    total_steps = 420
    attack_start = 230
    attack_steps = 70
    interval_s = 1.0

    for step in range(total_steps):
        if attack_start <= step < attack_start + attack_steps:
            f = attack_features()
            phase = "ATTACK"
        else:
            f = normal_features()
            phase = "normal"

        payload = {"deviceId": DEVICE_ID, "features": f, "timestamp": None}
        resp = requests.post(f"{BACKEND_URL}/api/telemetry", json=payload, timeout=30)
        data = resp.json()

        # Backend returns {ok, threat, score, threshold, ...}
        if data.get("type") == "threat":
            print(f"[sim] THREAT at step={step} phase={phase} score={data['score']:.4f} threshold={data['threshold']:.4f}")
        else:
            if step % 20 == 0:
                print(f"[sim] step={step} phase={phase} score={data.get('score', 0):.4f}")

        time.sleep(interval_s)


if __name__ == "__main__":
    main()

