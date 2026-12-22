"""摄像头实时识别程序。运行: python camera.py

打开摄像头后，画面会实时检测几何图形和颜色并标注在图像上。
按 Esc 或点击“关闭摄像头”退出。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

import cv2
from PIL import Image, ImageTk

from recognizer import annotate, detect_shapes
from fingertip import FingertipShapeDetector, draw_fingertip_annotation


def _open_capture(index: int) -> cv2.VideoCapture:
    """按不同后端尝试打开摄像头，Windows 下 DirectShow 通常更稳定。"""
    for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
        cap = cv2.VideoCapture(index, backend)
        if cap is not None and cap.isOpened():
            return cap
        if cap is not None:
            cap.release()
    raise RuntimeError(f"无法打开摄像头 {index}")


class CameraWindow:
    def __init__(self, parent: tk.Misc | None = None, camera_index: int = 0,
                 min_area: int = 200) -> None:
        self.root = tk.Toplevel(parent) if parent is not None else tk.Tk()
        self.root.title("摄像头实时识别")
        self.root.geometry("860x680")
        self._photo: ImageTk.PhotoImage | None = None
        self._frame_index = 0
        self.min_area = min_area
        self.mode = "shape"
        self.hand_detector: FingertipShapeDetector | None = None

        self.video = tk.Label(self.root, bg="black")
        self.video.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        controls = tk.Frame(self.root)
        controls.pack(fill=tk.X, padx=10, pady=(0, 5))
        self.status = tk.Label(controls, text="正在打开摄像头...", anchor="w",
                               font=("Microsoft YaHei UI", 10))
        self.status.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.mode_button = tk.Button(controls, text="切换到指尖识别",
                                     command=self.toggle_mode)
        self.mode_button.pack(side=tk.RIGHT, padx=5)
        tk.Button(controls, text="关闭摄像头", command=self.close).pack(side=tk.RIGHT)

        self.cap: cv2.VideoCapture | None = None
        self.running = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        try:
            self.cap = _open_capture(camera_index)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.running = True
            self._update()
        except Exception as exc:  # noqa: BLE001
            self.status.configure(text=f"打开摄像头失败：{exc}")
            messagebox.showerror("摄像头错误", str(exc), parent=self.root)

    def _update(self) -> None:
        if not self.running or self.cap is None:
            return
        ok, frame = self.cap.read()
        if not ok:
            self.status.configure(text="未读取到画面，请检查摄像头是否被其他程序占用")
            self.root.after(100, self._update)
            return

        if self.mode == "shape":
            results = detect_shapes(frame, min_area=self.min_area)
            annotated = annotate(frame, results)
            if self._frame_index % 8 == 0 or len(results) > 0:
                summary = "，".join(
                    f"{item['label_zh']}({item['color_zh']})" for item in results[:5]
                )
                if not summary:
                    summary = "画面中未识别到图形"
                self.status.configure(
                    text=f"几何图形模式：识别到 {len(results)} 个图形：{summary}"
                )
        else:
            if self.hand_detector is None:
                self.toggle_mode()
                return
            hand_result = self.hand_detector.detect(frame)
            annotated = draw_fingertip_annotation(frame, hand_result)
            shape = hand_result.get("shape")
            shape_text = shape["shape_zh"] if shape else "未识别"
            self.status.configure(
                text=f"指尖模式：检测到 {hand_result['hand_count']} 只手，"
                     f"{hand_result['fingertip_count']} 个指尖，图形：{shape_text}"
            )

        rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb)
        pil.thumbnail((820, 560), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(pil)
        self.video.configure(image=self._photo)

        self._frame_index += 1
        self.root.after(30, self._update)

    def toggle_mode(self) -> None:
        if self.mode == "shape":
            if self.hand_detector is None:
                try:
                    self.hand_detector = FingertipShapeDetector()
                except Exception as exc:  # noqa: BLE001
                    messagebox.showerror("模型加载失败", str(exc), parent=self.root)
                    return
            self.mode = "fingertip"
            self.mode_button.configure(text="切换到几何识别")
            self.status.configure(text="指尖模式：请将双手放到摄像头前")
        else:
            self.mode = "shape"
            self.mode_button.configure(text="切换到指尖识别")
            self.status.configure(text="几何图形模式：请将图形对准摄像头")

    def close(self) -> None:
        self.running = False
        if self.hand_detector is not None:
            self.hand_detector.close()
            self.hand_detector = None
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.root.destroy()


def open_camera_window(parent: tk.Misc | None = None, camera_index: int = 0,
                       min_area: int = 200) -> None:
    """供其他模块调用的入口，返回后摄像头窗口仍保持运行。"""
    window = CameraWindow(parent, camera_index, min_area)
    if parent is not None:
        window.root.grab_set()


def main() -> int:
    CameraWindow()
    tk.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
