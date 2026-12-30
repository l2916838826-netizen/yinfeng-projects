# 蜂窝头条 · 中文新闻分类工作台

输入新闻标题，从财经、房产、股票、教育、科技、社会、时政、体育、游戏、娱乐中选择一个频道。项目包含中文网页、Flask API、命令行、可用的模型权重、训练代码和独立测试报告。

这是参考[黑马程序员《蜂窝头条》课程](https://www.bilibili.com/video/BV1uXkdzYE8j/)和[课程介绍](https://www.itheima.com/areanew/news/20261210/142653.html)独立编写的学习项目。使用公开的 THUCNews 十分类标题划分，没有使用课程私有源码或原始配套数据。交付模型已经训练好，使用工作台不需要先训练。

![蜂窝头条工作台中的科技标题和五个模型的实际预测](docs/preview.png)

## 启动

从仓库克隆后进入 `projects/hive-news`，也可[单独下载蜂窝头条](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news.zip)。二者均已包含五个轻量模型，可直接使用。需要本地大模型或 PyTorch 训练权重时，请查看[扩展包与校验值](https://github.com/l2916838826-netizen/yinfeng-projects/releases/tag/hive-news-v1.0.0)。

**Windows** 解压后双击 `start.bat`。电脑上已有可用的 Python 和三个运行库时，可直接离线启动。缺少依赖时，脚本会在项目下建立 `.venv` 并尝试联网安装。请保持命令窗口打开，按 `Ctrl+C` 停止服务。

**手动运行** 建议使用 64 位 Python 3.11～3.13。下列命令均在含 `run.py` 的项目根目录执行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --open
```

macOS 或 Linux 使用 `.venv/bin/python`。服务仅监听本机，默认地址为 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。端口被占用时执行 `python run.py --port 8770 --open`，或用 `--port 0` 自动分配。请从服务访问页面，直接双击 HTML 无法调用模型。

需要临时演示时，可运行 `python run.py --port 8769 --idle-minutes 60 --open`。连续 60 分钟没有新请求后，临时服务自动退出。正常双击脚本不限制空闲时间。

## 三分钟试用

1. 首屏会实际预测一条示例。点击“换个示例”比较不同新闻，点击“全部频道”查看十个类别，点击“影响词语”观察删除候选词后概率如何变化。示例预览不保存。
2. 输入自己的新闻，选模型并按 `Ctrl+Enter`。选择“保存到历史记录”后，记录将写入本机 `instance/history.sqlite3`。模型对比只调用轻量本地模型。
3. 切换“批量分类”，导入 [十条新闻](examples/batch.txt) 或 [100 条带标签的练习数据](examples/labeled.csv)。后一份可显示本批准确率，支持仅查看错分样本。每批最多 200 条，每条最多 2,000 字。
4. 打开“模型评测”，点击模型名称查看各频道的精确率、召回率、F1 和混淆矩阵。报告将独立测试结果与压缩实验的验证结果分开。
5. 在“历史记录”里选择“建议复核”，点击新闻，选择人工复核标签并保存。切换到“仅已复核”再导出 CSV，可整理后作为下一轮训练数据。复核不会自动修改模型。

### 命令行

```powershell
python cli.py "中国女排直落三局战胜对手，晋级世界联赛半决赛" --model bert --explain
python cli.py "多所高校公布新学年招生计划" --model all
```

`all` 比较五个轻量模型，命令行默认不记录新闻。模型切换不会发送外部请求。

## 模型选择

| 模型 | ID | 推荐用途 |
| --- | --- | --- |
| BERT Mini | `bert` | 默认模型，使用中文预训练权重微调，再导出 INT8 |
| FastText 字级 | `fasttext` | 短标题快速批处理，显式使用单字和相邻双字 |
| FastText 词级 | `fasttext_word` | 对照分词、相邻词和词内子词的效果 |
| TF-IDF 随机森林 | `forest` | 演示传统机器学习与树模型导出 |
| BERT Tiny | `student` | 两层蒸馏学生，适合比较模型体积和效果 |
| Qwen2.5 0.5B | `qwen` | 可选本地扩展，冻结语言模型并训练十分类层 |
| DeepSeek / 兼容接口 | `llm` | 可选提示词分类，需自行配置，不提供虚构概率 |

**本地 Qwen**　下载 [Qwen 离线扩展](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-qwen.zip)，将压缩包内的 `models` 文件夹合并到有 `run.py` 的项目目录，确认路径为 `models/qwen/qwen.onnx`，再重新启动。只在选择这个模型时载入大权重。使用 `python cli.py "新闻标题" --model qwen_prompt` 可以复现受限词表提示词模式。该模式与训练过的分类层分别评测。

**可选 DeepSeek**　默认关闭。按 [DeepSeek 官方文档](https://api-docs.deepseek.com/zh-cn/)设置服务进程的 `DEEPSEEK_API_KEY`。PowerShell 中可在当前窗口输入下列命令，避免把真实密钥直接写进命令历史或项目文件。

```powershell
$secret = Read-Host "DeepSeek API Key" -AsSecureString
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
python run.py --open
```

网页选中外部模型后会单独询问是否发送当前文本。外部服务可能计费，不要提交敏感信息。兼容服务可设置 `HIVE_LLM_URL` 为完整的 Chat Completions 地址，配合 `HIVE_LLM_MODEL` 和独立的 `HIVE_LLM_KEY`。本机回环地址支持无密钥 HTTP。示例没有附带任何付费密钥。

## 继续学习

本项目保留了独立训练的教师与学生模型 FP32 检查点。可选下载 [FP32 检查点](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-checkpoints.zip)，解压到含 `run.py` 的目录后，在训练环境执行 `python -m training.compare_exports`。可直接检查 100 条示例在量化前后的预测差异，无需下载数据或重新训练。

- [训练与课程对应](docs/training.md)　从离线小样本开始，可完整复现数据清洗、三种基线、BERT 微调、压缩和大模型实验。
- [实验报告](docs/results.md)　附测试集成绩、错分方向、压缩前后对比和限制。机器可读数据见 [report.json](models/report.json)。
- [接口手册](docs/api.md)　含调用示例、保存与复核、批量格式和错误处理。
- [数据与第三方材料](licenses/NOTICE.md)　含数据来源、模型版本、词典和字体说明。

## 目录

```text
hive/          清洗、分词、模型推理、Flask 接口与 SQLite
static/        网页、响应式样式、频道插图与本地字体
models/        部署模型、词表与离线评测报告
checkpoints/   可选的教师与学生 FP32 检查点
training/      下载校验、训练、压缩、评测与流水线
examples/      原创 TXT 与带标签的 CSV 练习数据
tests/         单元、接口和浏览器回归测试
docs/          实验记录、训练与接口手册
licenses/      来源与许可说明
```

## 测试与边界

```powershell
python -B -m unittest discover -s tests -v
```

可选浏览器测试需安装 `playwright`，使用已安装的 Edge 或 Chrome。例如 `python -m tests.browser_flow --browser msedge`。测试使用临时数据库，外部大模型调用使用模拟响应。未安装 Qwen 扩展时，对应测试将跳过。

训练材料是历史新闻标题，跨领域、长文章、新术语和混合主题可能产生误判。十分类是闭集选择，最高分不代表新闻真实，也不代表必然分类正确。工作台供本机学习与演示，未配置多人账号、权限隔离和公网网关。
