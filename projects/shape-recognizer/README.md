# 图形识别程序

用 Python + OpenCV 识别图片里的几何图形和颜色。

## 功能

- 识别圆形、椭圆、三角形、正方形、矩形、四边形、五边形、六边形、七边形和多边形
- 识别黑、白、灰、红、橙、黄、绿、青、蓝、紫、粉等颜色
- 输出每个图形的中心点、包围盒、面积和置信度
- 命令行和图形界面两种使用方式

## 安装依赖

```bash
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## 命令行使用

生成示例图并识别：

```bash
python recognizer.py --demo
```

识别自己的图片并保存标注结果：

```bash
python recognizer.py -i 图片.jpg -o 标注结果.jpg
```

输出 JSON 结果：

```bash
python recognizer.py -i 图片.jpg --json
```

## 图形界面

```bash
python gui.py
```

点击“选择图片”即可识别，点击“生成示例图”可查看自带演示，点击“打开摄像头”可实时识别。

## 摄像头实时识别

```bash
python camera.py
```

打开摄像头后，画面会实时标注识别到的图形和颜色，点击“关闭摄像头”或直接关闭窗口即可退出。

如果设备有多个摄像头，可以在 `camera.py` 里把 `camera_index` 改成 0、1、2 等序号，
或者调用 `open_camera_window(camera_index=1)`。

## 指尖构成图形

摄像头窗口右上角点击“切换到指尖识别”，程序会检测双手的指尖，把指尖连成的凸多边形
识别成三角形、四边形、五边形等图形。

该功能使用 MediaPipe 手部关键点模型。模型权重属于可重新下载的第三方文件，公开仓库不直接保存它；首次使用前请运行：

```bash
python download_model.py
```

模型会保存到 `models/hand_landmarker.task`。下载脚本固定到上游版本，并在启用前核对 SHA-256，校验失败不会保留文件。`models/` 已加入忽略规则，不会被误提交。

## 说明

- 适合背景干净、图形对比明显的图片。
- 摄像头识别时建议把图形画在白纸上，并保证光线充足，效果会更好。
- 指尖识别需要光线良好、手指完整出现在画面内。
- 照片中的真实物体、复杂场景建议改用深度学习模型，例如 YOLO 或 MobileNet。
