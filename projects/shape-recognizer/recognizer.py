"""几何图形与颜色识别程序。

支持识别：圆/椭圆、三角形、四边形（正方形/矩形）、五边形、六边形、七边形、
多边不规则形状，以及黑、白、灰、红、橙、黄、绿、青、蓝、紫、粉等颜色。

命令行示例：
    python recognizer.py --demo
    python recognizer.py -i 图片路径.jpg
    python recognizer.py -i 图片.png -o 结果.jpg --json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np


SHAPE_ZH = {
    "circle": "圆形",
    "ellipse": "椭圆",
    "triangle": "三角形",
    "square": "正方形",
    "rectangle": "矩形",
    "quadrilateral": "四边形",
    "pentagon": "五边形",
    "hexagon": "六边形",
    "heptagon": "七边形",
    "polygon": "多边形",
    "unknown": "无法识别",
}

COLOR_ZH = {
    "black": "黑色",
    "white": "白色",
    "gray": "灰色",
    "red": "红色",
    "orange": "橙色",
    "yellow": "黄色",
    "green": "绿色",
    "cyan": "青色",
    "blue": "蓝色",
    "purple": "紫色",
    "pink": "粉色",
}


def imread_unicode(path: str | Path) -> np.ndarray:
    """读取中文/空格等任意路径的图片。"""
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        raise ValueError(f"文件为空或不存在: {path}")
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"无法解码图片: {path}")
    return image


def imwrite_unicode(path: str | Path, image: np.ndarray) -> None:
    """把图片写入任意路径。"""
    ext = Path(path).suffix or ".jpg"
    ok, buf = cv2.imencode(ext, image)
    if not ok:
        raise ValueError(f"无法编码图片: {path}")
    buf.tofile(str(path))


def preprocess(image: np.ndarray) -> np.ndarray:
    """把彩色图转成前景为白色的二值图。"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    # 亮度掩码：区分深色/浅色前景。
    border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
    background_is_light = float(np.median(border)) > 127
    flags = cv2.THRESH_BINARY_INV if background_is_light else cv2.THRESH_BINARY
    _, brightness_mask = cv2.threshold(gray, 0, 255, flags + cv2.THRESH_OTSU)

    # 饱和度掩码：保证黄色等浅色但高饱和度的图形不被漏掉。
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    _, saturation_mask = cv2.threshold(hsv[:, :, 1], 40, 255, cv2.THRESH_BINARY)

    binary = cv2.bitwise_or(brightness_mask, saturation_mask)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)
    return binary


def classify_shape(contour: np.ndarray) -> tuple[str, float]:
    """根据轮廓判断形状，返回 (英文标签, 置信度百分比)。"""
    area = cv2.contourArea(contour)
    perimeter = cv2.arcLength(contour, True)
    if area <= 0 or perimeter <= 0:
        return "unknown", 0.0

    circularity = 4 * math.pi * area / (perimeter * perimeter)
    approx = cv2.approxPolyDP(contour, 0.03 * perimeter, True)
    vertices = len(approx)
    x, y, w, h = cv2.boundingRect(contour)
    aspect = w / float(h) if h else 0.0

    if circularity >= 0.82:
        label = "circle"
        confidence = min(100.0, 50.0 + (circularity - 0.82) * 250.0)
    elif circularity >= 0.68 and vertices >= 7:
        label = "ellipse"
        confidence = min(100.0, 45.0 + (circularity - 0.68) * 120.0)
    elif vertices == 3:
        label = "triangle"
        confidence = 90.0
    elif vertices == 4:
        pts = approx.reshape(-1, 2)
        sides = [float(np.linalg.norm(pts[i] - pts[(i + 1) % 4])) for i in range(4)]
        side_spread = float(np.std(sides)) / (float(np.mean(sides)) + 1e-6)
        if 0.85 <= aspect <= 1.15 and side_spread < 0.15:
            label = "square"
            confidence = 94.0
        elif 0.55 <= aspect <= 1.8 and side_spread < 0.25:
            label = "rectangle"
            confidence = 90.0
        else:
            label = "quadrilateral"
            confidence = 75.0
    elif vertices == 5:
        label = "pentagon"
        confidence = 88.0
    elif vertices == 6:
        label = "hexagon"
        confidence = 88.0
    elif vertices == 7:
        label = "heptagon"
        confidence = 85.0
    elif vertices >= 8:
        label = "ellipse" if circularity >= 0.6 else "polygon"
        confidence = min(100.0, 45.0 + circularity * 60.0)
    else:
        label = "ellipse" if circularity >= 0.6 else "unknown"
        confidence = min(95.0, 40.0 + circularity * 60.0)

    return label, round(float(confidence), 1)


def classify_color(bgr: tuple[float, float, float]) -> tuple[str, float]:
    """根据 BGR 均值判断颜色，返回 (英文标签, 饱和度)。"""
    b, g, r = (float(v) for v in bgr)
    pixel = np.uint8([[[int(b), int(g), int(r)]]])
    h, s, v = cv2.cvtColor(pixel, cv2.COLOR_BGR2HSV)[0][0]
    h, s, v = float(h), float(s), float(v)

    if v < 70:
        return "black", s
    if s < 45:
        return "white" if v > 190 else "gray", s
    if h < 8 or h >= 172:
        return "red", s
    if h < 25:
        return "orange", s
    if h < 35:
        return "yellow", s
    if h < 86:
        return "green", s
    if h < 100:
        return "cyan", s
    if h < 130:
        return "blue", s
    if h < 160:
        return "purple", s
    return "pink", s


def detect_contour_color(image: np.ndarray, contour: np.ndarray) -> tuple[str, str]:
    mask = np.zeros(image.shape[:2], dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, 255, thickness=cv2.FILLED)
    mean = cv2.mean(image, mask=mask)
    color_en, _ = classify_color((mean[0], mean[1], mean[2]))
    return color_en, COLOR_ZH[color_en]


def analyze_contour(image: np.ndarray, contour: np.ndarray) -> dict[str, Any]:
    area = cv2.contourArea(contour)
    x, y, w, h = cv2.boundingRect(contour)
    shape_en, confidence = classify_shape(contour)
    color_en, color_zh = detect_contour_color(image, contour)
    cx = x + w / 2.0
    cy = y + h / 2.0
    return {
        "label_en": shape_en,
        "label_zh": SHAPE_ZH[shape_en],
        "confidence": confidence,
        "color_en": color_en,
        "color_zh": color_zh,
        "bbox": [int(x), int(y), int(w), int(h)],
        "center": [round(cx, 1), round(cy, 1)],
        "area_px": round(area, 1),
    }


def detect_shapes(image: np.ndarray, min_area: int = 200) -> list[dict[str, Any]]:
    binary = preprocess(image)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    results: list[dict[str, Any]] = []
    for contour in contours:
        if cv2.contourArea(contour) < min_area:
            continue
        results.append(analyze_contour(image, contour))
    results.sort(key=lambda item: item["area_px"], reverse=True)
    return results


def annotate(image: np.ndarray, results: list[dict[str, Any]]) -> np.ndarray:
    canvas = image.copy()
    for item in results:
        x, y, w, h = item["bbox"]
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 255, 0), 2)
        text = f"{item['label_en']} {item['color_en']} {item['confidence']:.0f}%"
        cv2.putText(canvas, text, (x, max(20, y - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, (0, 0, 255), 2, cv2.LINE_AA)
    return canvas


def make_demo_image() -> np.ndarray:
    """生成一张用于测试的示例图。"""
    canvas = np.full((720, 1080, 3), 255, dtype=np.uint8)
    cv2.circle(canvas, (150, 150), 100, (0, 0, 255), cv2.FILLED)          # 红圆
    pts = np.array([[440, 80], [540, 230], [340, 230]], np.int32)          # 绿三角
    cv2.fillPoly(canvas, [pts], (0, 255, 0))
    cv2.rectangle(canvas, (620, 60), (830, 220), (255, 0, 0), cv2.FILLED)  # 蓝矩形
    cv2.rectangle(canvas, (860, 70), (1010, 220), (0, 255, 255), cv2.FILLED)  # 黄正方形
    pts = np.array([[150, 440], [250, 360], [350, 440], [315, 580], [185, 580]], np.int32)
    cv2.fillPoly(canvas, [pts], (0, 165, 255))                              # 橙五边形
    pts = np.array([[470, 360], [570, 360], [620, 470], [570, 580], [470, 580], [420, 470]], np.int32)
    cv2.fillPoly(canvas, [pts], (255, 0, 255))                              # 紫六边形
    return canvas


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="几何图形与颜色识别程序")
    parser.add_argument("-i", "--image", help="输入图片路径")
    parser.add_argument("-o", "--output", help="标注结果图片的输出路径")
    parser.add_argument("--json", action="store_true", help="以 JSON 形式输出识别结果")
    parser.add_argument("--min-area", type=int, default=200, help="忽略面积小于该值的区域")
    parser.add_argument("--demo", action="store_true", help="生成示例图并识别")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)

    if args.demo:
        image = make_demo_image()
        source = "demo.png"
    elif args.image:
        source = args.image
        image = imread_unicode(args.image)
    else:
        build_parser().print_help()
        return 1

    results = detect_shapes(image, min_area=args.min_area)
    if args.json:
        print(json.dumps({"image": source, "count": len(results), "shapes": results},
                         ensure_ascii=False, indent=2))
    else:
        print(f"图片: {source}")
        print(f"识别到 {len(results)} 个图形")
        for item in results:
            x, y, w, h = item["bbox"]
            print(f"  {item['label_zh']:<5} 颜色: {item['color_zh']:<4} "
                  f"置信度: {item['confidence']:>5}%  位置: ({x},{y}) 尺寸: {w}x{h}")

    output = args.output
    if args.demo:
        imwrite_unicode("demo.png", image)
        if not output:
            output = "demo_annotated.png"
    if output:
        annotated = annotate(image, results)
        imwrite_unicode(output, annotated)
        print(f"标注结果已保存: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
