"""几何图形识别程序的图形界面。运行: python gui.py"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import cv2
from PIL import Image, ImageTk

from recognizer import annotate, detect_shapes, imread_unicode, make_demo_image
from camera import open_camera_window


class ShapeRecognizerApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("图形识别程序")
        self.root.geometry("1000x760")
        self._photo: ImageTk.PhotoImage | None = None

        toolbar = tk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=10, pady=8)
        tk.Button(toolbar, text="选择图片", command=self.choose_image).pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="生成示例图", command=self.run_demo).pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="打开摄像头", command=self.open_camera).pack(side=tk.LEFT, padx=5)

        self.canvas = tk.Canvas(self.root, bg="#f2f2f2")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.info = tk.Text(self.root, height=9, state=tk.DISABLED, font=("Microsoft YaHei UI", 10))
        self.info.pack(fill=tk.X, padx=10, pady=(5, 10))

    def _show_results(self, image, results, title: str) -> None:
        annotated = annotate(image, results)
        rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb)
        self._fit_to_canvas(pil)

        lines = [f"{title}：识别到 {len(results)} 个图形"]
        for item in results:
            x, y, w, h = item["bbox"]
            lines.append(
                f"{item['label_zh']}，{item['color_zh']}，"
                f"置信度 {item['confidence']}%，位置 ({x},{y})，尺寸 {w}x{h}"
            )
        self._set_info("\n".join(lines))

    def _fit_to_canvas(self, pil: Image.Image) -> None:
        self.root.update_idletasks()
        cw = max(self.canvas.winfo_width(), 300)
        ch = max(self.canvas.winfo_height(), 300)
        pil.thumbnail((cw - 20, ch - 20), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(pil)
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self._photo, anchor=tk.CENTER)

    def _set_info(self, text: str) -> None:
        self.info.configure(state=tk.NORMAL)
        self.info.delete("1.0", tk.END)
        self.info.insert(tk.END, text)
        self.info.configure(state=tk.DISABLED)

    def choose_image(self) -> None:
        path = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.bmp *.webp"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            image = imread_unicode(path)
            results = detect_shapes(image)
            self._show_results(image, results, Path(path).name)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("读取失败", str(exc))

    def run_demo(self) -> None:
        image = make_demo_image()
        results = detect_shapes(image)
        self._show_results(image, results, "示例图")

    def open_camera(self) -> None:
        open_camera_window(self.root)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    ShapeRecognizerApp().run()
