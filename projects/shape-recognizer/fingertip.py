"""基于指尖的手势图形识别。

使用 MediaPipe HandLandmarker 获取双手的五个指尖位置，
再把所有指尖构成的凸包识别成几何图形，例如三角形、四边形、五边形等。
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision


FINGERTIP_IDS = (4, 8, 12, 16, 20)  # 拇指、食指、中指、无名指、小指

FINGER_SHAPE_ZH = {
    "point": "指尖合拢",
    "line": "直线",
    "triangle": "三角形",
    "quadrilateral": "四边形",
    "pentagon": "五边形",
    "hexagon": "六边形",
    "polygon": "多边形",
    "circle": "圆形",
    "ellipse": "椭圆",
    "unknown": "未识别",
}


class FingertipShapeDetector:
    """加载手部关键点模型并检测每帧的指尖位置。"""

    def __init__(self, model_path: str | Path | None = None,
                 num_hands: int = 2) -> None:
        if model_path is None:
            model_path = Path(__file__).resolve().with_name("models") / "hand_landmarker.task"
        model_path = Path(model_path)
        if not model_path.exists():
            raise FileNotFoundError(
                f"缺少手部模型文件: {model_path}。请先运行 download_model.py 下载。"
            )

        base_options = mp_python.BaseOptions(model_asset_path=str(model_path))
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._timestamp_ms = 0

    def detect(self, image_bgr: np.ndarray) -> dict[str, Any]:
        height, width = image_bgr.shape[:2]
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        rgb = np.ascontiguousarray(rgb)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(mp_image, self._timestamp_ms)
        self._timestamp_ms = (self._timestamp_ms + 33) % (2**31)

        hands: list[dict[str, Any]] = []
        if result.hand_landmarks:
            handedness_list = result.handedness or []
            for index, landmarks in enumerate(result.hand_landmarks):
                points = []
                for tip_id in FINGERTIP_IDS:
                    landmark = landmarks[tip_id]
                    points.append([int(landmark.x * width), int(landmark.y * height)])
                handedness = (
                    handedness_list[index][0].category_name
                    if index < len(handedness_list) and handedness_list[index]
                    else "Unknown"
                )
                hands.append({"handedness": handedness, "points": points})

        all_points = [point for hand in hands for point in hand["points"]]
        shape = classify_fingertips(all_points) if len(all_points) >= 2 else None
        return {
            "hands": hands,
            "all_points": all_points,
            "shape": shape,
            "hand_count": len(hands),
            "fingertip_count": len(all_points),
        }

    def close(self) -> None:
        self._landmarker.close()


def classify_fingertips(points: list[list[int]]) -> dict[str, Any] | None:
    """把所有指尖当作顶点，识别它们构成的凸多边形。"""
    if not points:
        return None
    pts = np.array(points, dtype=np.float32).reshape(-1, 1, 2)
    hull = cv2.convexHull(pts.astype(np.int32))
    perimeter = cv2.arcLength(hull, True)
    area = cv2.contourArea(hull)
    if perimeter <= 0:
        return None

    # 指尖都靠得很近时视为“合拢点”。
    spread = float(np.ptp(pts.reshape(-1, 2), axis=0).max())
    if spread < 25:
        return _shape_result("point", 92.0)

    # 判断是否近似共线。
    line = cv2.fitLine(pts.reshape(-1, 2), cv2.DIST_L2, 0, 0.01, 0.01).flatten()[:2]
    line = line / (np.linalg.norm(line) + 1e-6)
    origin = pts.reshape(-1, 2).mean(axis=0)
    offsets = pts.reshape(-1, 2) - origin
    distances = np.abs(line[0] * offsets[:, 1] - line[1] * offsets[:, 0])
    if float(distances.max()) < 18:
        return _shape_result("line", 90.0)

    approx = cv2.approxPolyDP(hull, 0.06 * perimeter, True)
    vertices = len(approx)
    circularity = 4 * math.pi * area / (perimeter * perimeter) if area > 0 else 0.0

    if circularity >= 0.85:
        shape_en = "circle"
        confidence = min(95.0, 55.0 + (circularity - 0.85) * 300.0)
    elif vertices == 3:
        shape_en, confidence = "triangle", 86.0
    elif vertices == 4:
        shape_en, confidence = "quadrilateral", 84.0
    elif vertices == 5:
        shape_en, confidence = "pentagon", 82.0
    elif vertices == 6:
        shape_en, confidence = "hexagon", 80.0
    elif vertices >= 7:
        shape_en, confidence = "polygon", 76.0
    else:
        shape_en, confidence = "ellipse", 74.0

    return _shape_result(shape_en, confidence)


def _shape_result(shape_en: str, confidence: float) -> dict[str, Any]:
    return {
        "shape_en": shape_en,
        "shape_zh": FINGER_SHAPE_ZH.get(shape_en, shape_en),
        "confidence": round(float(confidence), 1),
    }


def draw_fingertip_annotation(image: np.ndarray,
                              result: dict[str, Any]) -> np.ndarray:
    """在画面上画出指尖、连线以及识别到的图形。"""
    canvas = image.copy()
    points = result.get("all_points", [])
    for index, (x, y) in enumerate(points):
        cv2.circle(canvas, (int(x), int(y)), 8, (0, 255, 255), cv2.FILLED)
        cv2.circle(canvas, (int(x), int(y)), 8, (0, 0, 0), 1)
        cv2.putText(canvas, str(index + 1), (int(x) - 5, int(y) - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 255), 2, cv2.LINE_AA)

    if len(points) >= 3:
        hull = cv2.convexHull(np.array(points, dtype=np.int32).reshape(-1, 1, 2))
        cv2.polylines(canvas, [hull], True, (255, 0, 0), 2, cv2.LINE_AA)
    elif len(points) == 2:
        cv2.line(canvas, tuple(points[0]), tuple(points[1]), (255, 0, 0), 2)

    shape = result.get("shape")
    if shape:
        text = f"{shape['shape_en']} {shape['confidence']:.0f}%"
        cv2.putText(canvas, text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
                    0.9, (0, 255, 0), 2, cv2.LINE_AA)
    return canvas
