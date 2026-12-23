"""SQLAlchemy SQLite models for Smart Metro PWA (Lost & Found, Travel Expenses, Feedback)."""
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = ARTIFACTS_DIR / "smart_metro.db"
engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class LostFoundItem(Base):
    __tablename__ = "lost_found_items"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String(16), nullable=False)
    item_name = Column(String(120), nullable=False)
    station_name = Column(String(80), nullable=False)
    description = Column(String(255), nullable=False, default="")
    contact_info = Column(String(80), nullable=False)
    resolved = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "report_type": self.report_type,
            "item_name": self.item_name,
            "station_name": self.station_name,
            "description": self.description,
            "contact_info": self.contact_info,
            "resolved": self.resolved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TravelExpense(Base):
    __tablename__ = "travel_expenses"

    id = Column(Integer, primary_key=True, index=True)
    origin = Column(String(80), nullable=False)
    destination = Column(String(80), nullable=False)
    fare_inr = Column(Float, nullable=False)
    payment_mode = Column(String(32), nullable=False, default="Smart Card")
    trip_date = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "origin": self.origin,
            "destination": self.destination,
            "fare_inr": self.fare_inr,
            "payment_mode": self.payment_mode,
            "trip_date": self.trip_date,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class FeedbackTicket(Base):
    __tablename__ = "feedback_tickets"

    id = Column(Integer, primary_key=True, index=True)
    station_name = Column(String(80), nullable=False)
    category = Column(String(48), nullable=False)
    rating = Column(Integer, nullable=False, default=4)
    message = Column(String(300), nullable=False)
    status = Column(String(24), nullable=False, default="Open")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "station_name": self.station_name,
            "category": self.category,
            "rating": self.rating,
            "message": self.message,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
