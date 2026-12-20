from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .db import PpeInspection, SafetyIncident, SessionLocal, get_db, init_db
from .vision import generate_synthetic_ppe_sample, inspect_ppe_image


def _seed_if_empty(db: Session) -> None:
    if db.query(SafetyIncident).count() > 0:
        return
    db.add_all(
        [
            SafetyIncident(
                zone="Stamping Bay 2",
                incident_type="PPE_VIOLATION",
                severity="HIGH",
                description="Operator entered press perimeter without high-vis vest",
                corrective_action="Issued vest & re-briefed lockout checklist",
                status="VERIFIED",
            ),
            SafetyIncident(
                zone="Robotic Weld Cell 4",
                incident_type="RESTRICTED_ZONE",
                severity="CRITICAL",
                description="Light curtain breach detected during active cycle",
                corrective_action="Pending safety interlock inspection",
                status="OPEN",
            ),
            SafetyIncident(
                zone="Chemical Storage A",
                incident_type="NEAR_MISS",
                severity="MEDIUM",
                description="Minor solvent drum spill contained inside bund",
                corrective_action="Absorbent kit deployed and floor cleaned",
                status="VERIFIED",
            ),
        ]
    )
    db.add_all(
        [
            PpeInspection(camera_zone="Gate-North", helmet_detected=True, vest_detected=True, confidence=0.94, compliant=True),
            PpeInspection(camera_zone="Weld-Cell-4", helmet_detected=True, vest_detected=False, confidence=0.81, compliant=False),
        ]
    )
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
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class IncidentCreate(BaseModel):
    zone: str = Field(..., min_length=2)
    incident_type: str = Field(default="RESTRICTED_ZONE")
    severity: str = Field(default="HIGH")
    description: str = Field(..., min_length=4)


class VerifyAction(BaseModel):
    corrective_action: str = Field(..., min_length=3)


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "service": "worksafe-api",
        "incidents": db.query(SafetyIncident).count(),
    }


@app.get("/api/safety/overview")
def overview(db: Session = Depends(get_db)):
    incidents = db.query(SafetyIncident).order_by(desc(SafetyIncident.reported_at)).limit(40).all()
    inspections = db.query(PpeInspection).order_by(desc(PpeInspection.inspected_at)).limit(20).all()
    open_count = sum(1 for i in incidents if i.status == "OPEN")
    compliant_count = sum(1 for p in inspections if p.compliant)

    return {
        "metrics": {
            "total_incidents": len(incidents),
            "open_hazards": open_count,
            "ppe_checks": len(inspections),
            "ppe_compliance_pct": round((compliant_count / max(1, len(inspections))) * 100, 1),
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
            }
            for p in inspections
        ],
    }


@app.post("/api/safety/incidents")
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    inc = SafetyIncident(
        zone=payload.zone,
        incident_type=payload.incident_type,
        severity=payload.severity,
        description=payload.description,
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
        return {"updated": False}
    inc.corrective_action = payload.corrective_action
    inc.status = "VERIFIED"
    db.commit()
    return {"updated": True, "id": inc.id, "status": inc.status}


@app.post("/api/safety/ppe-check")
async def run_ppe_check(
    camera_zone: str = Form(default="Gate-North"),
    compliant_sample: bool = Form(default=True),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    raw = await image.read() if image is not None else generate_synthetic_ppe_sample(compliant_sample)
    result = inspect_ppe_image(raw)
    rec = PpeInspection(
        camera_zone=camera_zone,
        helmet_detected=result["helmet_detected"],
        vest_detected=result["vest_detected"],
        confidence=result["confidence"],
        compliant=result["compliant"],
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, **result}
