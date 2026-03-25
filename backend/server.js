const path = require("path");
const express = require("express");
const fetch = require("node-fetch");
const WebSocket = require("ws");

const app = express();
app.use(express.json({ limit: "1mb" }));

const PORT = process.env.PORT ? Number(process.env.PORT) : 3000;
const ML_URL = process.env.ML_URL || "http://127.0.0.1:8001";

const FEATURE_ORDER = ["cpu", "mem", "connCount", "portScanCount", "dnsEntropy"];

function nowIso() {
  return new Date().toISOString();
}

function buildVector(featuresObj) {
  const v = FEATURE_ORDER.map((k) => {
    const val = featuresObj?.[k];
    const num = typeof val === "number" ? val : Number(val);
    if (!Number.isFinite(num)) throw new Error(`Invalid feature '${k}': ${val}`);
    return num;
  });
  return v;
}

const alerts = [];
const lastTelemetryByDevice = new Map();

const server = app.listen(PORT, () => {
  console.log(`[backend] listening on http://localhost:${PORT}`);
});

const wss = new WebSocket.Server({ server });
function broadcast(obj) {
  const msg = JSON.stringify(obj);
  for (const client of wss.clients) {
    if (client.readyState === WebSocket.OPEN) client.send(msg);
  }
}

wss.on("connection", (ws) => {
  ws.send(JSON.stringify({ type: "history", alerts: alerts.slice(-50) }));
});

app.get("/", (_req, res) => {
  res.sendFile(path.join(__dirname, "public", "index.html"));
});

app.get("/api/config", (_req, res) => {
  res.json({ featureOrder: FEATURE_ORDER, mlUrl: ML_URL });
});

app.post("/api/baseline", async (req, res) => {
  const { deviceId, samples } = req.body || {};
  if (!deviceId || !Array.isArray(samples) || samples.length < 10) {
    return res.status(400).json({ error: "deviceId and samples[] (min 10) are required" });
  }

  try {
    const resp = await fetch(`${ML_URL}/fit`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ deviceId, X: samples })
    });
    const data = await resp.json();
    if (!resp.ok) return res.status(resp.status).json(data);
    res.json(data);
  } catch (e) {
    res.status(500).json({ error: "ML service error", detail: String(e?.message || e) });
  }
});

app.post("/api/telemetry", async (req, res) => {
  const { deviceId, timestamp, features } = req.body || {};
  if (!deviceId || !features) {
    return res.status(400).json({ error: "deviceId and features are required" });
  }

  let X;
  try {
    X = buildVector(features);
  } catch (e) {
    return res.status(400).json({ error: "Bad features", detail: String(e?.message || e) });
  }

  const ts = timestamp ? new Date(timestamp).toISOString() : nowIso();
  lastTelemetryByDevice.set(deviceId, { timestamp: ts, features });

  try {
    const resp = await fetch(`${ML_URL}/predict`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ deviceId, X })
    });
    const data = await resp.json();
    if (!resp.ok) return res.status(resp.status).json(data);

    const alert =
      data?.threat === true
        ? {
            id: `${deviceId}-${Date.now()}`,
            type: "threat",
            deviceId,
            timestamp: ts,
            score: data.score,
            threshold: data.threshold,
            featureVector: X
          }
        : {
            type: "telemetry",
            deviceId,
            timestamp: ts,
            score: data.score,
            threshold: data.threshold
          };

    if (alert.type === "threat") {
      alerts.push(alert);
      broadcast({ type: "alert", alert });
    }

    res.json({ ok: true, ...alert });
  } catch (e) {
    res.status(500).json({ error: "ML service error", detail: String(e?.message || e) });
  }
});

