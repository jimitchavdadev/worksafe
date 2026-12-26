from contextlib import asynccontextmanager
import os
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from .db import PpeInspection, SafetyIncident, SessionLocal, get_db, init_db
from .vision import generate_synthetic_ppe_sample, inspect_ppe_image

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGIN", "http://localhost:13307,http://127.0.0.1:13307").split(",")
    if o.strip()
]


def _seed_if_empty(db: Session) -> None:
    if db.query(SafetyIncident).count() > 0:
        return
    db.add_all([
        SafetyIncident(zone="Stamping Bay 2", incident_type="PPE_VIOLATION", severity="HIGH", description="Operator entered press perimeter without high-vis vest", corrective_action="Issued vest & re-briefed lockout checklist", status="VERIFIED"),
        SafetyIncident(zone="Robotic Weld Cell 4", incident_type="RESTRICTED_ZONE", severity="CRITICAL", description="Light curtain breach detected during active cycle", corrective_action="Pending safety interlock inspection", status="OPEN"),
        SafetyIncident(zone="Chemical Storage A", incident_type="NEAR_MISS", severity="MEDIUM", description="Minor solvent drum spill contained inside bund", corrective_action="Absorbent kit deployed and floor cleaned", status="VERIFIED"),
    ])
    db.add_all([
        PpeInspection(camera_zone="Gate-North", helmet_detected=True, vest_detected=True, confidence=0.94, compliant=True),
        PpeInspection(camera_zone="Weld-Cell-4", helmet_detected=True, vest_detected=False, confidence=0.81, compliant=False),
    ])
    db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        _seed_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(title="WorkSafe API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class IncidentCreate(BaseModel):
    zone: str = Field(..., min_length=2, max_length=80)
    incident_type: Literal["RESTRICTED_ZONE", "PPE_VIOLATION", "NEAR_MISS"] = "RESTRICTED_ZONE"
    severity: Literal["CRITICAL", "HIGH", "MEDIUM"] = "HIGH"
    description: str = Field(..., min_length=4, max_length=280)


class VerifyAction(BaseModel):
    corrective_action: str = Field(..., min_length=3, max_length=280)


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "service": "worksafe-api",
        "incidents": db.query(SafetyIncident).count(),
    }


@app.get("/api/safety/overview")
def overview(db: Session = Depends(get_db)):
    total_inc = db.query(func.count(SafetyIncident.id)).scalar() or 0
    open_count = db.query(func.count(SafetyIncident.id)).filter(SafetyIncident.status == "OPEN").scalar() or 0
    total_ppe = db.query(func.count(PpeInspection.id)).scalar() or 0
    compliant_count = db.query(func.count(PpeInspection.id)).filter(PpeInspection.compliant.is_(True)).scalar() or 0
    incidents = db.query(SafetyIncident).order_by(desc(SafetyIncident.reported_at)).limit(40).all()
    inspections = db.query(PpeInspection).order_by(desc(PpeInspection.inspected_at)).limit(20).all()

    return {
        "metrics": {
            "total_incidents": total_inc,
            "open_hazards": open_count,
            "ppe_checks": total_ppe,
            "ppe_compliance_pct": round((compliant_count / max(1, total_ppe)) * 100, 1),
        },
        "incidents": [
            {
                "id": i.id,
                "zone": i.zone,
                "incident_type": i.incident_type,
                "severity": i.severity,
                "description": i.description,
                "corrective_action": i.corrective_action,
                "status": i.status,
                "reported_at": i.reported_at.isoformat() if i.reported_at else None,
            }
            for i in incidents
        ],
        "inspections": [
            {
                "id": p.id,
                "camera_zone": p.camera_zone,
                "helmet_detected": p.helmet_detected,
                "vest_detected": p.vest_detected,
                "confidence": p.confidence,
                "compliant": p.compliant,
                "inspected_at": p.inspected_at.isoformat() if p.inspected_at else None,
            }
            for p in inspections
        ],
    }


@app.post("/api/safety/incidents")
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    inc = SafetyIncident(
        zone=payload.zone.strip(),
        incident_type=payload.incident_type,
        severity=payload.severity,
        description=payload.description.strip(),
        status="OPEN",
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)
    return {"id": inc.id, "status": inc.status}


@app.post("/api/safety/incidents/{incident_id}/verify")
def verify_incident(incident_id: int, payload: VerifyAction, db: Session = Depends(get_db)):
    inc = db.query(SafetyIncident).filter(SafetyIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    if inc.status == "VERIFIED":
        raise HTTPException(status_code=409, detail="Incident already verified")
    inc.corrective_action = payload.corrective_action.strip()
    inc.status = "VERIFIED"
    db.commit()
    return {"updated": True, "id": inc.id, "status": inc.status}


@app.post("/api/safety/ppe-check")
async def run_ppe_check(
    camera_zone: str = Form(default="Gate-North", min_length=2, max_length=80),
    compliant_sample: bool = Form(default=True),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    if image is not None:
        raw = await image.read(MAX_UPLOAD_BYTES + 1)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds 10 MB limit")
    else:
        raw = generate_synthetic_ppe_sample(compliant_sample)

    result = inspect_ppe_image(raw)
    if "error" in result:
        raise HTTPException(status_code=422, detail=result["error"])

    rec = PpeInspection(
        camera_zone=camera_zone.strip(),
        helmet_detected=result["helmet_detected"],
        vest_detected=result["vest_detected"],
        confidence=result["confidence"],
        compliant=result["compliant"],
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, **result}
