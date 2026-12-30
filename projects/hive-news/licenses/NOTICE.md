# 来源和许可说明

## 课程参考

[B 站课程 BV1uXkdzYE8j](https://www.bilibili.com/video/BV1uXkdzYE8j/) 的公开分集目录与[黑马程序员课程介绍](https://www.itheima.com/areanew/news/20261210/142653.html)用于确定教学范围。本项目独立实现。未打包课程视频、原始讲义、私有源码或配套训练材料。

## 训练数据与模型

- [THUCNews](http://thuctc.thunlp.org/) 来自清华大学自然语言处理与社会人文计算实验室。本实验采用 [649453932 整理的十分类新闻标题划分](https://github.com/649453932/Chinese-Text-Classification-Pytorch/tree/6cb26819af7b646275aff8a4693676f2849e67f6/THUCNews/data)，保留原始划分顺序并清洗。程序按固定版本下载，不在项目内重新分发原始 20 万条标题。`examples` 中的文本为本项目编写的练习示例，不代表新闻事实。
- UER 中文预训练模型来自 [4 层、256 维模型卡](https://huggingface.co/uer/chinese_roberta_L-4_H-256)及 [2 层、128 维模型卡](https://huggingface.co/uer/chinese_roberta_L-2_H-128)。模型配置采用 BERT 架构，预训练系列名为 Chinese RoBERTa Miniatures。交付版已作新闻分类微调、学生蒸馏和 INT8 量化。权重、配置与字表的原版提交号和校验值见 `training/fetch.py`。预训练框架见 [UER-py](https://github.com/dbiir/UER-py)。
- 可选离线大模型来自 [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)，使用 [ONNX Community INT8 文件](https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct/tree/22942cb7d7ba4cc81bb4673549ca4d4614469b5e)。保留量化主干，将最后位置的输出限制到十个候选词元，增加第 16 层和末层的隐藏状态输出，用于另行训练新闻分类层。修改脚本见 `training/qwen_setup.py`，原许可见 [Apache 2.0](Qwen-Apache-2.0.txt)。
- 数据或权重用于商业用途、再分发或公开发布前，应另行核对对应来源及其使用条款。此处报告描述本次学习实验。

## 词典、字体和工具

- 词频表由 [jieba 词典](https://github.com/fxsjy/jieba/tree/67fa2e36e72f69d9134b8a1037b83fbb070b9775)筛选并补充新闻领域词条。生成脚本见 `training/lexicon.py`，许可见 [MIT](jieba-MIT.txt)。
- 网页拉丁字体为 Public Sans，许可随 [OFL.txt](../static/OFL.txt) 分发。中文采用用户系统字体。图标及频道插图为项目内 SVG。
- 使用 [fastText](https://fasttext.cc/docs/en/supervised-tutorial.html) 的 [fasttext-community](https://pypi.org/project/fasttext-community/) 发行包训练，使用 scikit-learn、PyTorch、Transformers 和 ONNX Runtime 训练或推理。依赖版本见项目根目录的 requirements 文件。
- DeepSeek 为可选服务。接口约定参考 [官方调用说明](https://api-docs.deepseek.com/zh-cn/)。本项目不提供密钥或免费额度。
