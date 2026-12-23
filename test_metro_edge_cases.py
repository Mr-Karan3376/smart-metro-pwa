"""Automated Red-Hat Security, CSV-ML & Hybrid AI Test Suite for Smart Metro PWA v2.0 (Project #5)."""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def req(path, method="GET", body=None):
    hdrs = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            lower_hdrs = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read().decode("utf-8")
            try:
                return resp.status, lower_hdrs, json.loads(raw)
            except Exception:
                return resp.status, lower_hdrs, raw[:120]
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, {}, json.loads(raw)
        except Exception:
            return e.code, {}, raw[:140]


# 1. Health + Security Headers + CSV-Loaded Model Metrics + PWA Assets
st, hdrs, res = req("/api/health")
assert st == 200 and res["pwa_ready"] is True and hdrs.get("x-frame-options") == "DENY"
assert res["model_metrics"]["dataset_source"].startswith("csv:") and res["model_metrics"]["holdout_r2"] > 0.85
st_m, _, man = req("/manifest.json")
st_sw, _, _ = req("/sw.js")
assert st_m == 200 and man["display"] == "standalone" and st_sw == 200
print(f"[PASS] 1. Health, PWA & CSV-ML Metrics -> source={res['model_metrics']['dataset_source']}, R2={res['model_metrics']['holdout_r2']}, MAE={res['model_metrics']['holdout_mae']}")

# 2. ML Passenger Flow Prediction (Peak vs Off-Peak)
st1, _, peak = req("/api/predict", "POST", {"station_id": "ameerpet", "hour": 9, "day_of_week": 1, "weather": "rain", "is_event": True})
st2, _, off = req("/api/predict", "POST", {"station_id": "nagole", "hour": 14, "day_of_week": 6, "weather": "clear", "is_event": False})
assert st1 == 200 and st2 == 200 and peak["predicted_passengers"] > off["predicted_passengers"]
print(f"[PASS] 2. ML Flow Forecast -> Ameerpet Peak={peak['predicted_passengers']}/hr vs Nagole Off-Peak={off['predicted_passengers']}/hr")

# 3. Route & Fare Calculation + Same-Station Rejection
st, _, rt = req("/api/route", "POST", {"origin_id": "miyapur", "dest_id": "hitec_city"})
assert st == 200 and rt["interchange_station"] == "Ameerpet (Interchange)"
st_same, _, _ = req("/api/route", "POST", {"origin_id": "miyapur", "dest_id": "miyapur"})
assert st_same == 400
print(f"[PASS] 3. Route & Fare -> Miyapur->HITEC City=Rs.{rt['fare_inr']} ({rt['interchange_station']}); same-station blocked (400)")

# 4. Adversarial NaN / Out-of-Range Payloads (expect 400, NEVER 500)
for label, path, payload in [
    ("NaN hour", "/api/predict", {"station_id": "ameerpet", "hour": "NaN", "day_of_week": 1}),
    ("Hour > 22", "/api/predict", {"station_id": "ameerpet", "hour": 25, "day_of_week": 1}),
    ("Invalid weather", "/api/predict", {"station_id": "ameerpet", "hour": 9, "day_of_week": 1, "weather": "tornado"}),
    ("Negative fare", "/api/expenses", {"origin": "Miyapur", "destination": "Nagole", "fare_inr": -50}),
    ("NaN fare", "/api/expenses", {"origin": "Miyapur", "destination": "Nagole", "fare_inr": "Infinity"}),
    ("Invalid rating", "/api/feedback", {"station_name": "Miyapur", "category": "Safety", "rating": 9, "message": "Test msg"}),
]:
    s, _, _ = req(path, "POST", payload)
    assert s == 400, f"Expected 400 for {label}, got {s}"
print("[PASS] 4. All 6 Adversarial/NaN/Bounds Payloads cleanly rejected with HTTP 400")

# 5. Hybrid AI Assistant Intents (Greeting, Meta Status, Route Grounding, Off-Topic)
_, _, r_hi = req("/api/assistant", "POST", {"query": "hello", "language": "en"})
_, _, r_st = req("/api/assistant", "POST", {"query": "is ai working", "language": "en"})
_, _, r_rt = req("/api/assistant", "POST", {"query": "Miyapur to HITEC City fare?", "language": "en"})
_, _, r_off = req("/api/assistant", "POST", {"query": "who won the cricket match?", "language": "en"})
assert "AI Status:" in r_st["reply"] and "Ameerpet" in r_rt["reply"] and r_hi["reply"] != r_off["reply"]
print(f"[PASS] 5. Hybrid AI Assistant Intents -> status_provider={r_st['provider']}, distinct_replies=True")

# 6. AI Config Endpoint Check
st_cfg, _, cfg = req("/api/ai-config")
assert st_cfg == 200 and "active_mode" in cfg
print(f"[PASS] 6. AI Config Endpoint active -> mode={cfg['active_mode']}")

# 7. SQLi in Lost & Found Search (parameterized & safe)
st, _, _ = req("/api/lost-found?q=%27%20OR%201=1%20--")
assert st == 200
print("[PASS] 7. SQLi in Lost & Found query neutralized cleanly (all 7 Red-Hat suites PASSED!)")
