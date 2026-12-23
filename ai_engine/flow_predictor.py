"""CSV-Driven Adaptive Feature-Based Passenger Flow Predictor (Scikit-learn RandomForest + Hold-Out Metrics)."""
import csv
import io
import math
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split

from ai_engine.metro_data import STATION_MAP, STATIONS

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CSV_PATH = ROOT_DIR / "data" / "metro_ridership.csv"

WEATHER_MAP = {"clear": 0, "rain": 1, "heavy_rain": 2, "heatwave": 3}
WEATHER_MULT = {0: 1.0, 1: 1.22, 2: 1.35, 3: 0.92}


def parse_finite_int(val: Any, name: str, lo: int, hi: int) -> int:
    if isinstance(val, bool):
        raise ValueError(f"'{name}' must be an integer, not boolean.")
    try:
        f = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'{name}' must be a valid integer.") from exc
    if not math.isfinite(f):
        raise ValueError(f"'{name}' must be finite (NaN/Infinity rejected).")
    i = int(round(f))
    if i < lo or i > hi:
        raise ValueError(f"'{name}' must be between {lo} and {hi}.")
    return i


class PassengerFlowEngine:
    """
    Trains a RandomForestRegressor from `data/metro_ridership.csv` (or any uploaded AFC CSV)
    using adaptive cyclical temporal features (sin/cos hour), station demand, weekend flag,
    weather, and special-event flags, and reports real 80/20 hold-out MAE, RMSE, and R2.
    """

    def __init__(self, csv_path: Path | None = None) -> None:
        self.station_ids = [s["id"] for s in STATIONS]
        self.station_idx = {sid: idx for idx, sid in enumerate(self.station_ids)}
        self.csv_path = csv_path or DEFAULT_CSV_PATH
        self.dataset_source = "synthetic_fallback"
        self.rows_trained = 0
        self.metrics: dict[str, Any] = {}
        self.model: RandomForestRegressor | None = None

        if self.csv_path.exists():
            self.train_from_csv_text(self.csv_path.read_text(encoding="utf-8"), source_label=f"csv:{self.csv_path.name}")
        else:
            self._train_synthetic_fallback()

    def _featurize(self, s_idx: int, hour: int, dow: int, weather_code: int, is_event: int) -> list[float]:
        return [
            float(s_idx),
            float(hour),
            math.sin(2.0 * math.pi * hour / 24.0),
            math.cos(2.0 * math.pi * hour / 24.0),
            float(dow),
            1.0 if dow >= 5 else 0.0,
            float(weather_code),
            float(is_event),
        ]

    def _fit_and_score(self, X: np.ndarray, y: np.ndarray, source_label: str) -> dict[str, Any]:
        if len(X) < 30:
            raise ValueError("Dataset must contain at least 30 valid rows for reliable ML training.")

        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=2026)
        rf = RandomForestRegressor(n_estimators=100, max_depth=12, random_state=2026)
        rf.fit(X_tr, y_tr)

        preds = rf.predict(X_te)
        mae = round(float(mean_absolute_error(y_te, preds)), 1)
        rmse = round(float(root_mean_squared_error(y_te, preds)), 1)
        r2 = round(float(r2_score(y_te, preds)), 4)

        self.model = rf
        self.dataset_source = source_label
        self.rows_trained = int(len(X))
        self.metrics = {
            "dataset_source": source_label,
            "total_rows": int(len(X)),
            "train_rows": int(len(X_tr)),
            "test_rows": int(len(X_te)),
            "holdout_mae": mae,
            "holdout_rmse": rmse,
            "holdout_r2": r2,
            "algorithm": "RandomForestRegressor (100 trees, cyclical time + weather + event features)",
        }
        return self.metrics

    def train_from_csv_text(self, csv_text: str, source_label: str = "uploaded_csv") -> dict[str, Any]:
        reader = csv.DictReader(io.StringIO(csv_text))
        if not reader.fieldnames:
            raise ValueError("CSV is empty or missing header row.")

        X_rows, y_rows = [], []
        for row in reader:
            norm = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
            sid = norm.get("station_id", "").lower()
            if sid not in self.station_idx:
                continue
            try:
                hr = parse_finite_int(norm.get("hour"), "hour", 6, 22)
                dow = parse_finite_int(norm.get("day_of_week"), "day_of_week", 0, 6)
                w_key = norm.get("weather", "clear").lower()
                if w_key not in WEATHER_MAP:
                    w_key = "clear"
                ev = 1 if norm.get("is_event", "0").lower() in {"1", "true", "yes"} else 0
                pax = float(norm.get("passengers", ""))
                if not math.isfinite(pax) or pax < 0 or pax > 50000:
                    continue
            except (ValueError, TypeError):
                continue

            X_rows.append(self._featurize(self.station_idx[sid], hr, dow, WEATHER_MAP[w_key], ev))
            y_rows.append(pax)

        if len(X_rows) < 30:
            raise ValueError("Need at least 30 valid rows with columns: station_id, hour, day_of_week, weather, is_event, passengers.")
        return self._fit_and_score(np.array(X_rows, dtype=np.float32), np.array(y_rows, dtype=np.float32), source_label)

    def _train_synthetic_fallback(self) -> None:
        rng = np.random.default_rng(2026)
        X_rows, y_rows = [], []
        for _ in range(1400):
            s_i = int(rng.integers(0, len(STATIONS)))
            h = int(rng.integers(6, 23))
            dow = int(rng.integers(0, 7))
            w = int(rng.integers(0, 4))
            ev = int(rng.integers(0, 2))
            wknd = 1 if dow >= 5 else 0
            morning = math.exp(-0.5 * ((h - 9.2) / 1.4) ** 2)
            evening = math.exp(-0.5 * ((h - 18.2) / 1.6) ** 2)
            base = 520.0 + (1950.0 * morning + 2250.0 * evening) * (0.68 if wknd else 1.0)
            if wknd and 12 <= h <= 16:
                base += 420.0
            flow = base * STATIONS[s_i]["base_demand"] * WEATHER_MULT[w] * (1.32 if ev else 1.0)
            X_rows.append(self._featurize(s_i, h, dow, w, ev))
            y_rows.append(max(180.0, flow + float(rng.normal(0, 80.0))))
        self._fit_and_score(np.array(X_rows, dtype=np.float32), np.array(y_rows, dtype=np.float32), "synthetic_fallback")

    def predict(
        self,
        station_id: str,
        hour: Any,
        day_of_week: Any,
        weather: str = "clear",
        is_event: bool = False,
    ) -> dict[str, Any]:
        sid = str(station_id).strip().lower()
        if sid not in self.station_idx:
            raise ValueError(f"Unknown station_id '{sid}'.")

        hr = parse_finite_int(hour, "hour", 6, 22)
        dow = parse_finite_int(day_of_week, "day_of_week", 0, 6)
        w_key = str(weather).strip().lower()
        if w_key not in WEATHER_MAP:
            raise ValueError("Invalid weather. Choose from: clear, rain, heavy_rain, heatwave.")
        ev_flag = 1 if bool(is_event) else 0

        vec = np.array([self._featurize(self.station_idx[sid], hr, dow, WEATHER_MAP[w_key], ev_flag)], dtype=np.float32)
        pred_pax = int(round(float(self.model.predict(vec)[0])))

        if pred_pax >= 3100:
            level, badge, wait_min = "PEAK CROWD", "danger", 8
            advice = "Heavy peak rush expected. Use Smart Card / QR ticket to skip queues or travel 30-45 mins earlier."
        elif pred_pax >= 2100:
            level, badge, wait_min = "HIGH", "warn", 5
            advice = "Busy commuter window. Keep 5 extra minutes for security screening and platform boarding."
        elif pred_pax >= 1200:
            level, badge, wait_min = "MODERATE", "info", 3
            advice = "Comfortable commuter flow with normal 3-4 minute train frequency."
        else:
            level, badge, wait_min = "LOW (COMFORTABLE)", "ok", 2
            advice = "Light crowd — ideal window for relaxed travel and seating availability."

        curve = []
        for h_slot in range(6, 23):
            v_slot = np.array([self._featurize(self.station_idx[sid], h_slot, dow, WEATHER_MAP[w_key], ev_flag)], dtype=np.float32)
            curve.append({"hour": f"{h_slot:02d}:00", "passengers": int(round(float(self.model.predict(v_slot)[0])))})

        return {
            "station_id": sid,
            "station_name": STATION_MAP[sid]["name"],
            "line": STATION_MAP[sid]["line"],
            "hour": hr,
            "day_of_week": dow,
            "weather": w_key,
            "is_event": bool(ev_flag),
            "predicted_passengers": pred_pax,
            "crowd_level": level,
            "badge": badge,
            "est_queue_minutes": wait_min,
            "travel_advice": advice,
            "hourly_curve": curve,
            "model_metrics": self.metrics,
        }
