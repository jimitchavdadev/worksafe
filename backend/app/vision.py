import cv2
import numpy as np


def inspect_ppe_image(image_bytes: bytes) -> dict:
    """Inspect image buffer using OpenCV HSV masks for high-visibility safety gear."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return {
            "helmet_detected": False,
            "vest_detected": False,
            "confidence": 0.0,
            "compliant": False,
            "error": "Invalid image payload",
        }

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    total_pixels = float(img.shape[0] * img.shape[1]) or 1.0

    # Yellow/Orange high-vis helmet & vest HSV ranges
    yellow_mask = cv2.inRange(hsv, np.array([18, 90, 90]), np.array([38, 255, 255]))
    orange_mask = cv2.inRange(hsv, np.array([5, 110, 110]), np.array([17, 255, 255]))

    yellow_ratio = float(np.count_nonzero(yellow_mask)) / total_pixels
    orange_ratio = float(np.count_nonzero(orange_mask)) / total_pixels

    helmet_detected = yellow_ratio > 0.015
    vest_detected = orange_ratio > 0.015 or yellow_ratio > 0.04
    confidence = round(min(0.99, 0.55 + (yellow_ratio + orange_ratio) * 2.5), 2)
    compliant = bool(helmet_detected and vest_detected)

    return {
        "helmet_detected": helmet_detected,
        "vest_detected": vest_detected,
        "confidence": confidence,
        "compliant": compliant,
    }


def generate_synthetic_ppe_sample(compliant: bool = True) -> bytes:
    img = np.zeros((240, 240, 3), dtype=np.uint8)
    img[:] = (50, 55, 65)
    if compliant:
        # BGR yellow helmet + orange high-vis vest
        cv2.circle(img, (120, 60), 32, (0, 220, 245), -1)
        cv2.rectangle(img, (80, 105), (160, 210), (0, 125, 255), -1)
    _, buf = cv2.imencode(".png", img)
    return buf.tobytes()
