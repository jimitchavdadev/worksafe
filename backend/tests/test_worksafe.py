from fastapi.testclient import TestClient

from app.main import app
from app.vision import generate_synthetic_ppe_sample, inspect_ppe_image


def test_opencv_ppe_detector_distinguishes_compliant_and_noncompliant():
    compliant_bytes = generate_synthetic_ppe_sample(compliant=True)
    res_ok = inspect_ppe_image(compliant_bytes)
    assert res_ok["helmet_detected"] is True
    assert res_ok["vest_detected"] is True
    assert res_ok["compliant"] is True

    noncompliant_bytes = generate_synthetic_ppe_sample(compliant=False)
    res_bad = inspect_ppe_image(noncompliant_bytes)
    assert res_bad["compliant"] is False


def test_safety_api_incident_and_ppe_workflow():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.post(
            "/api/safety/incidents/999999/verify",
            json={"corrective_action": "Nonexistent"},
        ).status_code == 404

        assert client.post(
            "/api/safety/ppe-check",
            data={"camera_zone": "Gate-1"},
            files={"image": ("bad.png", b"not-an-image", "image/png")},
        ).status_code == 422

        created = client.post(
            "/api/safety/incidents",
            json={
                "zone": "Assembly Line 3",
                "incident_type": "RESTRICTED_ZONE",
                "severity": "HIGH",
                "description": "Unauthorized entry during robot calibration",
            },
        )
        assert created.status_code == 200
        inc_id = created.json()["id"]

        verified = client.post(
            f"/api/safety/incidents/{inc_id}/verify",
            json={"corrective_action": "Barrier locked and badge access updated"},
        )
        assert verified.status_code == 200
        assert verified.json()["status"] == "VERIFIED"

        ppe = client.post("/api/safety/ppe-check", data={"camera_zone": "Bay-1", "compliant_sample": "true"})
        assert ppe.status_code == 200
        assert ppe.json()["compliant"] is True
