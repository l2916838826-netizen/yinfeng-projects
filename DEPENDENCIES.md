# 项目依赖说明

[仓库中的 9 个项目](README.md) 可以独立运行，只需准备所选项目的环境。以下命令以 Windows PowerShell 为例。

## 直接打开或用 Python 标准库启动

个人作品集可以直接打开。下表中的三个 Python 服务首次启动时会自动创建 SQLite 数据库，无需安装数据库服务器。请在对应的项目目录中运行启动命令。

| 项目目录 | 运行环境 | 启动方式 | 本地地址 |
| --- | --- | --- | --- |
| [个人作品集](projects/yinfeng-portfolio/README.md) · `projects/yinfeng-portfolio` | 现代浏览器 | 双击 `index.html` | 本地文件 |
| [伴我童行](projects/care-companion/README.md) · `projects/care-companion` | Python 3.11+、Edge 或 Chrome | `python server.py --open` | <http://127.0.0.1:8765/> |
| [CBELMS 跨境电商物流](projects/cbelms/README.md) · `projects/cbelms` | Python 3.10+、浏览器 | `python server.py` | <http://127.0.0.1:8000/> |
| [健身房会员管理](projects/gym-management/README.md) · `projects/gym-management` | Python 3.8+、浏览器 | `python server.py` | <http://127.0.0.1:8000/> |

**同时运行 CBELMS 和健身房系统**时，两者默认都使用端口 `8000`。可以在另一个 PowerShell 窗口进入 `projects/cbelms`，用以下命令将 CBELMS 改到 <http://127.0.0.1:8001/>。

```powershell
$env:CBELMS_PORT = "8001"
python server.py
```

- **个人作品集和 CBELMS** 已内置 Three.js r160，无需运行 `npm install`。浏览器不支持 WebGL 时，个人作品集会显示静态模型图。
- **伴我童行**已附带 [MediaPipe Tasks Vision 0.10.21 和姿态模型](projects/care-companion/第三方说明.md)。视频识别需要浏览器支持 WebAssembly、WebGL 2 和 Web Worker，使用实时画面时还需授权摄像头。

## 需要安装 Python 包的项目

| 项目目录 | Python 环境 | 第三方包 | 启动参数 |
| --- | --- | --- | --- |
| [明理 · 数学推理助手](projects/math-assistant/README.md) · `projects/math-assistant` | Python 3.13（已测试）、Tkinter | `sympy==1.14.0`、`matplotlib==3.11.2`、`Pillow==13.0.0` · [版本清单](projects/math-assistant/requirements.txt) | `app.py` |
| [图形与颜色识别](projects/shape-recognizer/README.md) · `projects/shape-recognizer` | Python 3，图形界面需要 Tkinter | `opencv-contrib-python>=5.1`、`numpy>=2.0`、`Pillow>=10.0`、`mediapipe>=1.4` · [版本清单](projects/shape-recognizer/requirements.txt) | `recognizer.py --demo` 或 `gui.py` |
| [力练 · 训练与恢复管理](projects/lilian/README.md) · `projects/lilian` | Windows、Python 3.13、SQLite | `PySide6-Essentials==6.12.1`、`openpyxl==3.1.5` · [版本清单](projects/lilian/requirements.txt) | `main.py` |

先用 `python --version` 确认解释器版本，再为每个项目单独创建虚拟环境。以明理为例，从仓库根目录执行以下命令。

```powershell
Set-Location projects/math-assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

运行其他项目时，替换第一行的目录和最后一行的启动参数。后续启动只需进入对应目录，执行最后一行。依赖版本以各项目的 `requirements.txt` 为准。

- **图形与颜色识别**的示例图无需摄像头或模型。首次使用指尖识别前，在该项目目录联网运行 `.\.venv\Scripts\python.exe download_model.py`，脚本会下载并校验 `models/hand_landmarker.task`。
- **力练**可以直接在程序中记录训练。手动编辑导出的日报时才需要 Excel 或兼容的表格软件。

## JavaEE 学生选课系统

构建需要 **JDK 17 和 Maven 3.9+**，运行需要 **Tomcat 9 和 SQL Server**。从仓库根目录执行以下命令生成 `target/course-selection.war`。

```powershell
Set-Location projects/javaee-course-selection/course-selection-system
mvn clean package
```

| 组件 | 版本 | 来源 |
| --- | --- | --- |
| Servlet API / JSP API | 4.0.1 / 2.3.3 | [pom.xml](projects/javaee-course-selection/course-selection-system/pom.xml) 声明为 `provided`，运行时由 Tomcat 9 提供 |
| JSTL | 1.2 | Maven 下载并打入 WAR |
| Microsoft SQL Server JDBC 驱动 | 11.2.0.jre17 | 仓库已包含 [WEB-INF/lib](projects/javaee-course-selection/course-selection-system/src/main/webapp/WEB-INF/lib/) 下的 JAR |

部署前请按 [选课系统运行说明](projects/javaee-course-selection/README.md) 初始化演示库，并为 Tomcat 进程设置 `COURSE_DB_USER` 和 `COURSE_DB_PASSWORD`。如需更改默认的 `localhost:1433` 或库名 `CourseSelectionDB`，请设置 `COURSE_DB_URL`。**初始化脚本会重建五张业务表，请仅在演示库中执行。**

## 青禾市集 · 生鲜电商平台

[项目说明](projects/qinghe-mall/README.md) · [完整依赖与安装指南](projects/qinghe-mall/DEPENDENCIES.md) · [数据库配置与验收](projects/qinghe-mall/docs/开发与验收.md)

源码构建需要 JDK 17+、Maven 3.9+、Node.js 22.13+ 和 pnpm 11.25.0。后端依赖由 [pom.xml](projects/qinghe-mall/pom.xml) 管理，具体版本可查看 [Maven 依赖树](projects/qinghe-mall/docs/maven-dependency-tree.txt)。前端依赖见 [package.json](projects/qinghe-mall/web/package.json) 与 [pnpm-lock.yaml](projects/qinghe-mall/web/pnpm-lock.yaml)。

```powershell
Set-Location projects/qinghe-mall
.\build.cmd
.\start.cmd
```

构建脚本先编译前端，再将网页和 Java 服务合并为一个可执行 JAR。默认使用内嵌 Tomcat 与 H2 文件数据库，无需单独安装数据库或应用服务器。MySQL 8 和 Redis 可按需启用。打开[顾客商城](http://127.0.0.1:8090/)与[商家后台](http://127.0.0.1:8090/#/admin)可演示完整订单流程，结束后运行 `.\stop.cmd`。

## 可选的测试和打包工具

- **伴我童行**的前端测试需要 Node.js 22.12+，启动服务无需 Node.js。
- **CBELMS** 的浏览器检查脚本需要 Edge 和 `websocket-client`，生成 Word 测试报告的 `tests/run_tests.py` 需要 `python-docx`。常规单元测试使用标准库 `unittest`。
- **明理和力练**打包为 Windows 可执行文件时可安装 PyInstaller，具体命令见 [明理说明](projects/math-assistant/README.md) 和 [力练使用说明](projects/lilian/使用说明.md)。
