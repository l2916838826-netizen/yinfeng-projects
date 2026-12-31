# 项目依赖说明

[返回项目首页](README.md) · [另外八个演示项目的依赖](https://github.com/l2916838826-netizen/demo/blob/main/DEPENDENCIES.md)

两个项目独立运行，默认端口分别为 8765 和 8090。下列 PowerShell 命令均以仓库根目录为起点。

## 蜂窝头条 · 中文新闻分类

建议使用 64 位 Python 3.11～3.13。工作台只依赖 Flask、NumPy 和 ONNX Runtime。Windows 双击 `projects/hive-news/start.bat` 即可启动。手动安装可按以下步骤操作。

```powershell
Set-Location projects/hive-news
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --open
```

用 `Ctrl+C` 结束服务。macOS 或 Linux 将解释器路径改为 `.venv/bin/python`。

- [运行依赖](projects/hive-news/requirements.txt) 可运行五个内置模型和[可选本地 Qwen](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-qwen.zip)。将扩展包解压到 `projects/hive-news`，重启后选择对应模型。
- [训练依赖](projects/hive-news/requirements-train.txt) 用于重训、调参、量化和蒸馏。请按[训练指南](projects/hive-news/docs/training.md)另建环境。使用[教师和学生检查点](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-checkpoints.zip)可以跳过微调。
- 在项目目录运行 `python -B -m unittest discover -s tests -v` 检查本地服务。未安装 Qwen 扩展时跳过相应测试。浏览器回归另需 Playwright 及 Edge 或 Chrome。
- DeepSeek 是可选服务，可按[使用说明](projects/hive-news/README.md)配置。提交前请检查 API 密钥、个人数据及本地记录均未加入版本库。

## 青禾市集 · 生鲜电商平台

[项目说明](projects/qinghe-mall/README.md) · [完整依赖与安装指南](projects/qinghe-mall/DEPENDENCIES.md) · [数据库配置与验收](projects/qinghe-mall/docs/开发与验收.md)

源码构建需要 JDK 17+、Maven 3.9+、Node.js 22.13+ 和 pnpm 11.25.0。后端依赖由 [pom.xml](projects/qinghe-mall/pom.xml) 管理，具体版本可查看 [Maven 依赖树](projects/qinghe-mall/docs/maven-dependency-tree.txt)。前端依赖见 [package.json](projects/qinghe-mall/web/package.json) 与 [pnpm-lock.yaml](projects/qinghe-mall/web/pnpm-lock.yaml)。

```powershell
Set-Location projects/qinghe-mall
.\build.cmd
.\start.cmd
```

构建脚本先编译前端，再将网页和 Java 服务合并为一个可执行 JAR。默认使用内嵌 Tomcat 与 H2 文件数据库，无需单独安装数据库或应用服务器。MySQL 8 和 Redis 可按需启用。打开[顾客商城](http://127.0.0.1:8090/)与[商家后台](http://127.0.0.1:8090/#/admin)可演示完整订单流程，结束后运行 `.\stop.cmd`。

**MQ 双实例演示**需要 MySQL、RabbitMQ 和 Redis。[compose.mq.yml](projects/qinghe-mall/compose.mq.yml) 提供独立的本机服务、数据卷及健康检查。构建后执行 `.\start-mq.cmd` 和 `.\stop-mq.cmd` 启停。使用已有中间件时可按[接入及测试步骤](projects/qinghe-mall/docs/异步下单与防超卖.md)设置环境变量后执行 `.\start-mq.cmd -External`。

Windows x64 也可以按[本机依赖说明](projects/qinghe-mall/docs/异步下单与防超卖.md#windows-本机组件)准备组件。[准备脚本](projects/qinghe-mall/scripts/prepare-mq-windows.ps1)包含四个下载文件的名称与 SHA-256 校验值，完成后用 `.\start-mq-windows.cmd` 启动。
