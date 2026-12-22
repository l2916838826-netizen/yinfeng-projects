# 力练 · 力量训练与恢复管理

一个离线 Windows 桌面应用，用于制定力量举或常规训练计划、记录逐组次数与重量、替换器械动作、导入 Excel 日报，并估算近期训练负荷与恢复趋势。

## 从源码启动

项目使用 Python 3.13。首次运行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

完整功能、数据位置、算法边界和打包方式见 [使用说明.md](使用说明.md)。

## 公开源码版处理

- 不包含打包后的 EXE、虚拟环境或本机训练数据库。
- 默认数据库位于 `%LOCALAPPDATA%\Lilian\training.db`，生成的日报位于用户“文档”目录，均不会被提交。
- `assets/daily.xlsx` 是不含个人记录的程序内部空白底稿。
- 从参考视频提取的 JPG 画面未分发；缺失画面自动回退为程序绘制的姿势示意图，其余功能不变。

疲劳指数、训练模板和恢复建议是程序设定的估算规则，不是医学测量或安全训练许可。
