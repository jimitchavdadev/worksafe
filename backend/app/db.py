import os
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://worksafe:worksafe_dev_password@127.0.0.1:15707/worksafe",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class SafetyIncident(Base):
    __tablename__ = "safety_incidents"

    id = Column(Integer, primary_key=True, index=True)
    reported_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    zone = Column(String(80), nullable=False)
    incident_type = Column(String(80), nullable=False)  # PPE_VIOLATION, RESTRICTED_ZONE, NEAR_MISS
    severity = Column(String(24), nullable=False, default="MEDIUM")
    description = Column(String(280), nullable=False)
    corrective_action = Column(String(280), nullable=True)
    status = Column(String(24), nullable=False, default="OPEN")  # OPEN, VERIFIED


class PpeInspection(Base):
    __tablename__ = "ppe_inspections"

    id = Column(Integer, primary_key=True, index=True)
    inspected_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    camera_zone = Column(String(80), nullable=False)
    helmet_detected = Column(Boolean, nullable=False, default=True)
    vest_detected = Column(Boolean, nullable=False, default=True)
    confidence = Column(Float, nullable=False, default=0.92)
    compliant = Column(Boolean, nullable=False, default=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
