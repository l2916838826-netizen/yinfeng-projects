# 项目作品集 / Yinfeng Projects

这里完整收录八个可独立运行或构建的项目源码，作为一个公开的学习与作品展示合集。仓库只包含源码、必要的公开素材、测试和运行说明；不会提交本机数据库、依赖目录、可执行文件、个人文档或浏览器配置。

## 项目一览

| 项目 | 简介 | 技术 |
| --- | --- | --- |
| [伴我童行 · 婴幼儿智能居家看护](projects/care-companion/README.md) | 本机运行的姿态识别、风险提醒、告警复核与成长记录 Web 原型 | Python、SQLite、JavaScript、MediaPipe |
| [明理 · 数学推理助手](projects/math-assistant/README.md) | 结合符号计算、规则匹配和分步展示的离线数学工具 | Python、SymPy、Tkinter |
| [CBELMS 跨境电商物流管理系统](projects/cbelms/README.md) | 覆盖订单、仓储、运输、清关、计费和系统管理的 Web 应用 | Python、SQLite、JavaScript、Three.js |
| [图形与颜色识别](projects/shape-recognizer/README.md) | 识别几何图形、颜色以及双手指尖围成图形的桌面与命令行工具 | Python、OpenCV、MediaPipe、NumPy |
| [力练 · 训练与恢复管理](projects/lilian/README.md) | 生成力量训练计划、记录逐组负荷、导入日报并展示恢复趋势 | Python、PySide6、SQLite、Excel |
| [JavaEE 学生选课系统](projects/javaee-course-selection/README.md) | 学生、教师、管理员三端选课与成绩管理 | Java、Servlet、JSP、JDBC、SQL Server |
| [健身房会员管理系统](projects/gym-management/README.md) | 会员、教练、课程、预约、订单和经营报表管理 | Python、SQLite、原生 Web |
| [YINFENG 个人作品集](projects/yinfeng-portfolio/README.md) | 带三维场景、项目档案和交互展示的个人网站 | HTML、CSS、JavaScript、Three.js |

## 快速入口

- 伴我童行：进入 `projects/care-companion`，运行 `python server.py --open`，访问 `http://127.0.0.1:8765`。
- 数学助手：按项目 README 创建虚拟环境并安装 `requirements.txt`，再运行 `python app.py`。
- CBELMS：进入 `projects/cbelms`，运行 `python server.py`，访问 `http://127.0.0.1:8000`。
- 图形与颜色识别：按 README 安装 `requirements.txt`，运行 `python recognizer.py --demo`；指尖识别前再运行 `python download_model.py`。
- 力练：按项目 README 创建 Python 3.13 虚拟环境并安装 `requirements.txt`，再运行 `python main.py`。
- 选课系统：按项目 README 初始化 SQL Server、设置数据库环境变量并构建 WAR。
- 健身房系统：进入 `projects/gym-management`，运行 `python server.py`。
- 个人作品集：直接用浏览器打开 `projects/yinfeng-portfolio/index.html`。

## 公开版本的数据与隐私处理

- JavaEE 选课系统的数据库地址、用户名和密码不再写入仓库；应用从 `COURSE_DB_USER`、`COURSE_DB_PASSWORD` 等环境变量读取凭据。初始化脚本只创建明确标注为虚构的演示账号，不再修改 SQL Server 管理员账号。
- 所有 SQLite 数据库文件均已排除，并在首次启动时由代码创建。公开的种子脚本只保留明确虚构的演示记录，不使用真实姓名、学号、手机号、成绩或客户资料。伴我童行和力练的本机档案不会进入仓库。
- 伴我童行只分发项目自带的 MediaPipe 运行库、模型及许可说明；界面图片由项目说明记录为虚构生成素材，不包含真实家庭影像。随附截图仅展示虚构宝宝“小满”和明确标注的模拟状态。
- 图形与颜色识别不直接保存可重新下载的第三方模型权重；下载脚本固定上游版本并校验 SHA-256，本地下载目录已被 Git 忽略。
- 力练不包含从参考视频提取的画面文件，也不包含用户数据库或生成的日报。对应动作会自动回退为程序绘制的姿势示意图；工作表底稿不含个人训练记录。
- 个人作品集保留原本用于公开展示的姓名、教育经历与项目说明；公开源码版移除了简历 PDF、内嵌简历数据、邮箱和电话等直接联系方式。
- 作品截图中出现的个人姓名、教师姓名与账号、学号派生编号和成绩页面标识已做不可逆遮盖，并再次用 OCR 复核；其余截图只展示明确标注的模拟数据或合成项目数据。
- 简历、课程报告、内部材料、压缩包、未脱敏运行截图、日志、虚拟环境、Tomcat/Eclipse 运行目录、浏览器配置和打包产物不进入公开仓库。

## 关于演示账号

这是作品展示与教学用途的代码合集。部分项目为了能够开箱运行，保留了公开的本地演示账号，例如 `admin123`。这些字符串只用于本地虚构演示数据，不是任何真实服务的密钥或密码；请勿在真实部署中继续使用。若你曾在其他网站使用相同密码，请另行更换。

真实 API Key、访问令牌、数据库密码和客户资料不应加入本仓库。提交前可使用密钥扫描工具与人工复核检查改动。
