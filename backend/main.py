"""Production-hardened FastAPI backend for Smart Metro Mobility & Passenger Flow PWA (v2.0)."""
import math
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from ai_engine.flow_predictor import PassengerFlowEngine, parse_finite_int
from ai_engine.metro_data import STATIONS, compute_route_and_fare
from ai_engine.travel_assistant import MetroTravelAssistant
from backend.database import FeedbackTicket, LostFoundItem, SessionLocal, TravelExpense, init_db

ROOT_DIR = Path(__file__).resolve().parent.parent
MAX_CSV_BYTES = 5 * 1024 * 1024
RATE_MAX = 30
RATE_WINDOW = 60
_rate_hits: dict[str, deque[float]] = defaultdict(deque)

init_db()
flow_engine = PassengerFlowEngine()
assistant = MetroTravelAssistant()

app = FastAPI(title="Smart Metro Mobility & Passenger Flow PWA (v2.0)")
app.mount("/static", StaticFiles(directory=str(ROOT_DIR / "frontend" / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT_DIR / "frontend" / "templates"))


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    bucket = _rate_hits[client_ip]
    while bucket and (now - bucket[0]) > RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_MAX:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a moment.")
    bucket.append(now)


def _bootstrap_seed_data() -> None:
    db = SessionLocal()
    try:
        if db.query(LostFoundItem).count() == 0:
            db.add_all([
                LostFoundItem(report_type="found", item_name="Blue Laptop Backpack", station_name="Ameerpet (Interchange)", description="Found near Blue Line Platform 2 escalator.", contact_info="Ameerpet Station Desk"),
                LostFoundItem(report_type="lost", item_name="Black Leather Wallet", station_name="HITEC City", description="Lost around 9:15 AM near Gate A exit.", contact_info="Commuter #402"),
            ])
        if db.query(TravelExpense).count() == 0:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            db.add_all([
                TravelExpense(origin="Miyapur", destination="HITEC City", fare_inr=45.0, payment_mode="Smart Card", trip_date=today),
                TravelExpense(origin="HITEC City", destination="Ameerpet (Interchange)", fare_inr=30.0, payment_mode="UPI QR", trip_date=today),
                TravelExpense(origin="Ameerpet (Interchange)", destination="LB Nagar", fare_inr=40.0, payment_mode="Smart Card", trip_date=today),
            ])
        if db.query(FeedbackTicket).count() == 0:
            db.add(
                FeedbackTicket(station_name="Ameerpet (Interchange)", category="Crowd Management", rating=4, message="Peak-hour directional floor stickers on Blue Line bridge are very helpful.", status="Reviewed")
            )
        db.commit()
    finally:
        db.close()


_bootstrap_seed_data()


class PredictRequest(BaseModel):
    station_id: str
    hour: Any = 9
    day_of_week: Any = 1
    weather: str = "clear"
    is_event: bool = False


class RouteRequest(BaseModel):
    origin_id: str
    dest_id: str


class AIConfigRequest(BaseModel):
    gemini_api_key: str | None = None
    gemini_model: str | None = None


class AssistantRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    language: str = "en"
    history: list[dict[str, str]] | None = None


class LostFoundCreate(BaseModel):
    report_type: str = "lost"
    item_name: str = Field(..., min_length=2, max_length=120)
    station_name: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=255)
    contact_info: str = Field(..., min_length=3, max_length=80)


class ExpenseCreate(BaseModel):
    origin: str = Field(..., min_length=2, max_length=80)
    destination: str = Field(..., min_length=2, max_length=80)
    fare_inr: Any
    payment_mode: str = "Smart Card"
    trip_date: str = ""


class FeedbackCreate(BaseModel):
    station_name: str = Field(..., min_length=2, max_length=80)
    category: str = Field(..., min_length=2, max_length=48)
    rating: Any = 4
    message: str = Field(..., min_length=4, max_length=300)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/manifest.json")
def pwa_manifest():
    return FileResponse(str(ROOT_DIR / "frontend" / "static" / "manifest.json"), media_type="application/manifest+json")


@app.get("/sw.js")
def pwa_service_worker():
    return FileResponse(str(ROOT_DIR / "frontend" / "static" / "sw.js"), media_type="application/javascript")


@app.get("/api/health")
def api_health():
    db = SessionLocal()
    try:
        return {
            "status": "ok",
            "pwa_ready": True,
            "stations_count": len(STATIONS),
            "model_metrics": flow_engine.metrics,
            "ai": assistant.get_status(),
            "lost_found_count": db.query(LostFoundItem).count(),
            "expenses_count": db.query(TravelExpense).count(),
        }
    finally:
        db.close()


@app.get("/api/ai-config")
def get_ai_config():
    return assistant.get_status()


@app.post("/api/ai-config")
def set_ai_config(body: AIConfigRequest):
    return assistant.configure(api_key=body.gemini_api_key, model_name=body.gemini_model)


@app.get("/api/model-metrics")
def get_model_metrics():
    return flow_engine.metrics


@app.post("/api/dataset/retrain")
async def retrain_from_csv(file: UploadFile = File(...)):
    filename = (file.filename or "ridership.csv").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv ridership files are supported.")
    raw = await file.read(MAX_CSV_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV exceeds 5 MB upload limit.")
    try:
        metrics = flow_engine.train_from_csv_text(raw.decode("utf-8", errors="replace"), source_label=f"uploaded:{filename}")
        return {"status": "retrained", "metrics": metrics}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/stations")
def get_stations():
    return {"count": len(STATIONS), "stations": STATIONS}


@app.post("/api/predict")
def predict_flow(body: PredictRequest):
    try:
        return flow_engine.predict(
            station_id=body.station_id,
            hour=body.hour,
            day_of_week=body.day_of_week,
            weather=body.weather,
            is_event=body.is_event,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/route")
def calculate_route(body: RouteRequest):
    try:
        return compute_route_and_fare(body.origin_id.strip().lower(), body.dest_id.strip().lower())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/assistant")
def metro_assistant(body: AssistantRequest, request: Request):
    _check_rate_limit(request.client.host if request.client else "local")
    safe_hist = [m for m in (body.history or []) if isinstance(m, dict)][:6]
    return assistant.reply(body.query, language=body.language, history=safe_hist)


@app.get("/api/lost-found")
def list_lost_found(q: str = ""):
    db = SessionLocal()
    try:
        rows = db.query(LostFoundItem).order_by(LostFoundItem.id.desc()).limit(50).all()
        items = [r.to_dict() for r in rows]
        if q.strip():
            ql = q.strip().lower()
            items = [i for i in items if ql in i["item_name"].lower() or ql in i["station_name"].lower() or ql in i["description"].lower()]
        return {"count": len(items), "items": items}
    finally:
        db.close()


@app.post("/api/lost-found")
def create_lost_found(body: LostFoundCreate):
    rtype = body.report_type.strip().lower()
    if rtype not in {"lost", "found"}:
        raise HTTPException(status_code=400, detail="report_type must be 'lost' or 'found'.")
    db = SessionLocal()
    try:
        row = LostFoundItem(
            report_type=rtype,
            item_name=body.item_name.strip(),
            station_name=body.station_name.strip(),
            description=body.description.strip(),
            contact_info=body.contact_info.strip(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"status": "reported", "item": row.to_dict()}
    finally:
        db.close()


@app.post("/api/lost-found/{item_id}/resolve")
def resolve_lost_found(item_id: int):
    db = SessionLocal()
    try:
        row = db.get(LostFoundItem, item_id)
        if not row:
            raise HTTPException(status_code=404, detail="Item not found.")
        row.resolved = True
        db.commit()
        return {"status": "resolved", "id": item_id}
    finally:
        db.close()


@app.get("/api/expenses")
def list_expenses():
    db = SessionLocal()
    try:
        rows = db.query(TravelExpense).order_by(TravelExpense.id.desc()).limit(50).all()
        items = [r.to_dict() for r in rows]
        total = round(sum(i["fare_inr"] for i in items), 2)
        by_mode: dict[str, float] = defaultdict(float)
        for i in items:
            by_mode[i["payment_mode"]] += i["fare_inr"]
        return {"count": len(items), "total_inr": total, "by_mode": dict(by_mode), "expenses": items}
    finally:
        db.close()


@app.post("/api/expenses")
def add_expense(body: ExpenseCreate):
    if isinstance(body.fare_inr, bool):
        raise HTTPException(status_code=400, detail="fare_inr must be a number.")
    try:
        fare = float(body.fare_inr)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="fare_inr must be a valid number.")
    if not math.isfinite(fare) or fare <= 0 or fare > 2000:
        raise HTTPException(status_code=400, detail="fare_inr must be a finite number between 1 and 2000.")

    mode = body.payment_mode.strip()[:32] or "Smart Card"
    tdate = body.trip_date.strip()[:20] or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    db = SessionLocal()
    try:
        row = TravelExpense(
            origin=body.origin.strip(),
            destination=body.destination.strip(),
            fare_inr=round(fare, 2),
            payment_mode=mode,
            trip_date=tdate,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"status": "logged", "expense": row.to_dict()}
    finally:
        db.close()


@app.get("/api/feedback")
def list_feedback():
    db = SessionLocal()
    try:
        rows = db.query(FeedbackTicket).order_by(FeedbackTicket.id.desc()).limit(30).all()
        return {"count": len(rows), "tickets": [r.to_dict() for r in rows]}
    finally:
        db.close()


@app.post("/api/feedback")
def create_feedback(body: FeedbackCreate, request: Request):
    _check_rate_limit(request.client.host if request.client else "local")
    try:
        rating = parse_finite_int(body.rating, "rating", 1, 5)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    db = SessionLocal()
    try:
        row = FeedbackTicket(
            station_name=body.station_name.strip(),
            category=body.category.strip(),
            rating=rating,
            message=body.message.strip(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"status": "submitted", "ticket": row.to_dict()}
    finally:
        db.close()
