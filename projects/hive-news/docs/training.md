# 从新闻标题到可部署模型

本项目对照[课程的公开分集目录](https://www.bilibili.com/video/BV1uXkdzYE8j/)，按六天的学习顺序组织。页面已经带有推理权重。只有要改数据、调参或复现训练时才需安装下列依赖。

## 环境与第一轮实验

使用 Python 3.11～3.13 的独立环境。下列命令在项目根目录的 PowerShell 中执行。完整实验在 Windows、64 位 Python 3.13、CPU 上验证。

```powershell
python -m venv .venv-train
$py = ".\.venv-train\Scripts\python.exe"
& $py -m pip install -r requirements-train.txt
& $py -m training.pipeline --name first
& $py run.py --models local/runs/first/models --db local/runs/first/history.sqlite3 --port 8766 --open
```

这次训练在本机运行，使用 `examples/labeled.csv` 里的 100 条原创短标题。每类 8 条训练、1 条验证、1 条测试。目的在于走通管线，小样本指标不能代表模型泛化效果。要重新做实验，请换一个 `--name`，避免覆盖上一次的权重。

完整复现可以用以下任一命令。第一次下载时需要连接 GitHub 原始文件服务及 Hugging Face，程序会逐文件校验 SHA-256。`--dataset thucnews` 会对三套基线自动使用开发集选参。`--bert` 会进一步下载两份预训练权重、训练教师和学生、执行压缩实验及独立测试。

```powershell
& $py -m training.pipeline --name baseline --dataset thucnews
& $py -m training.pipeline --name full --dataset thucnews --bert --device cpu
```

可先加 `--limit 1000 --epochs 1` 缩小实验，表示训练集每类最多 1,000 条，验证和测试集每类最多 100 条。生产评分应当保留完整测试集。自有数据示例为 `& $py -m training.pipeline --name mine --csv D:\data\news.csv`。文件为 UTF-8，表头 `text,label`，每类清洗后至少 5 条，并包含全部十类。若只复核了少数频道，需先补齐其他类别的可信样本。

## 直接复用本次的训练检查点

下载 [教师和学生模型检查点包](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-checkpoints.zip)，解压到含 `run.py` 的目录。`checkpoints/teacher` 和 `checkpoints/student` 分别保存三轮微调和蒸馏后选出的最佳参数。确认 `checkpoints/teacher/model.safetensors` 存在。在上面的训练环境中，执行以下命令可直接用原创标题比较 PyTorch FP32 和部署 INT8 预测。程序不需要下载数据。

```powershell
& $py -m training.compare_exports --output local/verification.json
```

对照脚本核对训练记录、标签与词表，仅比较可在一个窗口内处理的标题。可用 `--csv` 换成自己的 `text,label` 数据。两版预测相同表示输出一致，两者也可能同时分错。结果与文件校验值见检查点包中的 `checkpoints/verification.json`。

若要从这些检查点重新做剪枝、SVD、量化以及全量测试，执行下列命令。只需要获取课题所用的标题数据，无需再次下载预训练 BERT。完整数据与权重的标识会由程序校验。输出保存在 `local/replay`，不改写自带模型。

```powershell
& $py -m training.fetch
& $py -m training.prepare --out local/replay/clean
& $py -m training.compress --checkpoints checkpoints --data local/replay/clean --work local/replay/variants --out local/replay/models
& $py -m training.evaluate --data local/replay/clean --models local/replay/models
```

仅需复现实验的学生训练时，在同一份清洗数据上使用 `--distill-from checkpoints/teacher`，并为学生准备 UER 的原始预训练参数。检查点保留分类模型参数、配置、词表和训练轨迹，不包含优化器或调度器状态。

## 按课程逐步复现

下表对应分集编号。相关模块为独立编写的实现，命令均可附加 `--help`。逐步运行时，数据默认位于 `local/clean`，权重位于 `local/models`，与项目根目录下的交付模型分开。

| 视频 | 学习任务 | 本项目入口 |
| --- | --- | --- |
| P1～P18 | 业务目标、清洗、EDA、TF-IDF、随机森林 | `training/fetch.py`、`prepare.py`、`baselines.py` |
| P19～P33 | Flask、模型 API、字词级 FastText 与选参 | `hive/web.py`、`hive/engines.py`、`training/baselines.py` |
| P34～P43 | 预测与部署、数据集、批处理、BERT 训练 | `hive/classify.py`、`training/bert.py` |
| P44～P51 | BERT 预测、大模型提示词与 DeepSeek 调用 | `training/compress.py`、`hive/llm.py`、`hive/qwen.py` |
| P52～P63 | 模型压缩、量化、蒸馏目标与学生模型 | `training/bert.py` 和 `training/compress.py` |
| P64～P69 | 知识蒸馏、剪枝、预测和评估 | `training/bert.py`、`compress.py`、`evaluate.py` |

### 第一天　数据准备与基线

```powershell
& $py -m training.fetch
& $py -m training.prepare
& $py -m training.baselines --models forest --jobs 3
```

- 输入采用公开 [THUCNews 十分类划分](https://github.com/649453932/Chinese-Text-Classification-Pytorch/tree/6cb26819af7b646275aff8a4693676f2849e67f6/THUCNews/data)。单行由标题、制表符、编号组成。编号依次为财经 0、房产 1、股票 2、教育 3、科技 4、社会 5、时政 6、体育 7、游戏 8、娱乐 9。完整频道顺序在 `hive/text.py`。
- 规范化全角字符和字母大小写，移除网页标签、网址、异常空白，再用去掉标点和空格的标题识别近似格式重复。先训练、再验证、后测试。重复样本只保留一次，同一集合的冲突标注按组排除，不让后续集合的相同标题再次进入。未做语义改写去重。
- `local/clean/data.json` 含原始行数、清洗计数、各频道分布、字符长度统计和切分文件校验值。TF-IDF 只用训练集拟合，使用单字和相邻双字、对数词频、平滑 IDF 及 L2 归一化。随机森林包含 64 棵树，每棵最多 2,400 个叶节点。
- 部署时导出词表、IDF、节点和叶概率，避免依赖 Python 对象反序列化。导出器把抽样预测与原始 scikit-learn 输出逐项核对。

### 第二天　FastText 与 Flask

```powershell
& $py -m training.baselines --models fasttext fasttext_word --search --subwords --jobs 3
& $py -m training.evaluate
& $py run.py --models local/models --db local/experiment.sqlite3 --port 8766 --open
```

- 使用 `fasttext-community` 的原生有监督训练和 softmax 损失。字级输入显式列出单字和双字。词级方案以精简词频表做动态规划分词，再加入相邻词组。`--subwords` 增加词内字和双字，以改善未登录词的表现。这里显式生成所有特征，因此 fastText 内置的哈希桶关闭。
- `--search` 对三组学习率、轮数和维度逐一训练，在验证集上选择准确率最高的组合。省略参数仅跑首组。`--jobs 1` 可减少异步更新导致的结果波动。`--save-bin` 可额外保留 fastText 原生权重。
- 线性分类器满足 `mean(E[tokens]) × Wᵀ = mean((E × Wᵀ)[tokens])`。导出前将词向量与分类矩阵预乘，按十个频道保存半精度行，保留行末词元。在线仅需查表和均值，训练后自动核验导出误差。
- 服务端使用应用工厂和按需加载的模型仓库，分类、对比、批处理和复核共用统一标签。接口见 [API 手册](api.md)。

### 第三、四天　预训练模型微调

```powershell
& $py -m training.fetch --bert
& $py -m training.bert --epochs 3 --batch 128 --threads 6 --device cpu
& $py -m training.compress --models teacher
```

教师采用 UER 中文预训练的 4 层 BERT 架构，隐藏维度 256。区分预训练权重与分类任务新增参数。初次加载提示分类层、池化层等待训练属于预期行为。中文文本采用固定词表逐字编码，添加 CLS 和 SEP，每批按最长序列补齐，最多 40 个词元。使用 AdamW、线性预热和衰减、梯度裁剪。每轮用验证集宏 F1 选出目前最优检查点，保存为 safetensors。

完整测试集不参与训练、选参、教师选择或温度校准。训练集标题以短文本为主。线上超过 38 个非空白字符时，BERT 分成不超过 28 个字符的近等长片段，相邻重叠 6 字。各段按新增字数加权，标题所在的首段权重加倍。这是导语场景的实用处理方式，长文章需要独立评估。

外部 DeepSeek 的提示词、输出约束和异常处理见 `hive/llm.py`。只允许十类频道，标签越界或响应解析失败会显示明确错误，不会自动换模型。网页的模型对比和批量预测不会触发外部服务。

### 第五、六天　蒸馏、量化和剪枝

```powershell
& $py -m training.bert --distill-from local/checkpoints/teacher --lr 0.0002 --epochs 3 --batch 128 --threads 6 --device cpu
& $py -m training.compress --models student
& $py -m training.evaluate
& $py run.py --models local/models --db local/experiment.sqlite3 --port 8766 --open
```

1. **蒸馏**　学生为 2 层、128 维中文 BERT。教师仅在训练集生成软标签，按样本索引读取，避免洗牌造成错位。损失为 `(1−α) CE(y, z_s) + α T² KL(p_t || p_s)`，其中 `p = softmax(z/T)`，默认 `α=0.6`、`T=3`。推理时无需教师。
2. **量化**　先用三个不同长度输入核对 PyTorch 与 ONNX 的 logits，再对 Gather、MatMul 和 Gemm 等算子使用动态 INT8 量化。线上使用 ONNX Runtime CPU 推理。
3. **结构化剪枝**　每层根据 Q、K、V 与输出投影的绝对权重和，删除得分最低的注意力头。实验直接评测删除后的网络，不把剪枝当作必然的加速或提分方法。
4. **低秩分解**　对教师前馈层的线性映射做截断 SVD，使用秩 160 的两层映射。与剪枝分开进行，对照结果写入教师元数据。
5. **校准与评估**　对每个部署模型单独在验证集上拟合一个正温度，最小化负对数似然。该温度与蒸馏温度意义不同。`training.evaluate` 核验切分文件，计算准确率、宏平均指标、Top-3、混淆矩阵和预热后单条耗时。

## 本地语言模型扩展

可以直接[下载 Qwen 离线扩展](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news-qwen.zip)并解压到含 `run.py` 的目录。需要自行重建时，先完成数据清洗。以下命令使用独立目录，避免改动交付的可选扩展。

```powershell
& $py -m training.qwen_setup --out local/models/qwen
& $py -m training.qwen_head --root local/models/qwen
& $py -m training.qwen_compare --root local/models/qwen
& $py -m training.qwen_evaluate --root local/models/qwen
```

首次准备需下载约 519 MB 的模型与词表并校验。若已有官方 `model_int8.onnx` 和同目录的 `tokenizer.json`，可向第一条命令传入 `--source` 直接指定原始文件。部署扩展内的 `qwen.onnx` 已修改输出层，不能充当原始文件。

受限提示词模式读取十个候选词元的分数。为保证每个选项都是一个词元，提示词用“政治”代表“时政”。实际部署的 Qwen 版本冻结量化主干，对第 16 层和末层分别取均值和末位表示，拼接成 3,584 维特征，用训练集每个频道前 1,000 条训练逻辑回归。验证集每类前 100 条用于选参和温度校准。`qwen_compare` 只取同一验证集每类前 20 条比较提示词与分类层。最终 `qwen_evaluate` 单独跑完整测试集。

## 复核数据再训练

从历史页导出经过人工确认的数据，合并审校合格的新增样本，按十类检查数量。项目不把低置信度预测直接当作真值。使用新的实验名运行 `training.pipeline --csv`，先检查混淆矩阵和各类别的召回率，再以 `--models` 指向新目录。旧目录可保留作对照。不同数据切分生成的模型不要混在同一个评测目录中。
