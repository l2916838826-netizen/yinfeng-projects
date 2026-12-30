# Flask 接口手册

服务默认监听 `http://127.0.0.1:8765`。以下示例不访问外网。POST、PATCH 使用 UTF-8 JSON 对象。客户端默认不保存分类记录，需显式传入 `save: true`。浏览器界面提供保存勾选项。

## 用 PowerShell 调用

```powershell
$base = "http://127.0.0.1:8765"
$body = @{
    text = "高校公布新学年本科招生计划"
    model = "fasttext"
    compare = $true
    save = $false
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/classify" -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

## 用 Python 调用

```python
import json
from urllib.request import Request, urlopen

data = {"texts": ["中国女排直落三局战胜对手，晋级世界联赛半决赛", "电影节公布最佳导演奖"], "model": "fasttext"}
request = Request("http://127.0.0.1:8765/api/batch",
                  data=json.dumps(data, ensure_ascii=False).encode("utf8"),
                  headers={"Content-Type": "application/json"})
with urlopen(request, timeout=20) as response:
    for row in json.load(response)["results"]:
        print(row["label"], row["confidence"])
```

## 路由

| 方法 | 路径 | 内容 |
| --- | --- | --- |
| GET | `/api/health` | 轻量模型可用性和服务标识，至少一个模型已部署时返回 200 |
| GET | `/api/meta` | 默认模型、频道、长度限制、各模型的可用性及是否支持批量 |
| POST | `/api/classify` | 一条 `text`，可选 `model`、`save`、`explain`、`compare`、`allow_external` |
| POST | `/api/compare` | 一条 `text`，返回轻量本地模型结果，跳过远端和可选大权重，不写历史 |
| POST | `/api/batch` | 数组 `texts`，可指定 `model`、`save`，按输入顺序返回 |
| POST | `/api/parse-csv` | 字符串 `csv`，预览解析后的 `texts` 和可选 `labels`，不分类、不保存 |
| GET | `/api/report` | 数据统计、独立测试结果、验证集压缩实验和可用的扩展评测 |
| GET | `/api/history` | 搜索、筛选与分页 |
| GET | `/api/history.csv` | 导出符合筛选条件的全部条目，UTF-8 BOM |
| GET | `/api/history/<id>` | 一条记录的原始输入、预测和复核标签 |
| PATCH | `/api/history/<id>` | `{"label":"体育"}` 设定复核频道，`{"label":null}` 撤回复核 |
| DELETE | `/api/history/<id>` | 删除一条历史记录，网页操作前需确认 |

所有布尔选项使用真正的 JSON 布尔值。`/api/classify` 的 `explain` 默认开启，其余开关默认关闭。`model` 支持 `bert`、`fasttext`、`fasttext_word`、`forest` 和 `student`。`qwen` 需要扩展，`llm` 需要服务配置，两者只接受单条。调用外部 `llm` 还需显式传入 `allow_external: true`。

## 结果字段

| 字段 | 含义 |
| --- | --- |
| `model`、`label` | 使用的模型 ID 与首选频道 |
| `confidence` | 首选频道分数，范围 0～1。没有同类概率时为 null |
| `ranked` | 十个频道按概率降序排列，每项为 `label` 和 `score`。外部生成式结果为空数组 |
| `evidence` | 逐次删除候选词首次出现，返回首选频道概率下降最大的至多五个词。`drop` 为绝对概率差 |
| `elapsed_ms` | 该次推理的毫秒数。轻量模型不含首次加载、解释及写库。外部请求包括网络，可选 Qwen 首次运行包括加载 |
| `review`、`reason` | 复核提醒和额外说明，可能为空字符串 |
| `comparison` | `compare=true` 时追加的本地模型摘要，当前模型复用原测量值 |
| `id`、`created` | 只在保存成功后返回，时间为 UTC |

`evidence` 仅用于 160 字以内的轻量模型单条预测。逐次删除得到的是局部敏感性，各词分数不能相加。首选概率低于 0.6、与第二名差值低于 0.15，或缺少中文上下文时，接口会提示复核。

## 文件和记录

- 批量接受 1～200 条，每条最多 2,000 个字符。整批先校验再预测。任一条无效时不写入该批次，返回出错序号。请求体上限为 3 MiB，网页文件导入上限为 2 MiB。
- CSV 使用英文逗号分隔，首行至少含 `text` 或 `title`。可选 `label` 为中文频道或 0～9 的类别编号。含英文逗号的字段请按 CSV 标准加双引号。改写导入文本会移除参考标签，避免行号错位。
- `/api/history?q=女排&label=体育&model=fasttext&reviewed=1&offset=0&limit=10` 中，`label` 筛选原始预测，`reviewed=1` 限于已复核条目，`limit` 为 1～100。查询按最新记录优先排序。
- `reviewed=0` 表示全部，`reviewed=unreviewed` 表示全部未复核，`reviewed=pending` 只返回收到提醒且仍未复核的记录。相同筛选可以用于历史 CSV。
- 历史 CSV 的 `label` 优先采用复核值，`prediction` 保留原预测，`reviewed` 标记是否人工确认。用于再训练时请导出已复核记录。再次导入批量结果时，系统只把 `reference` 或经过人工确认的标签作为参考。
- 返回错误形式为 `{"error":"原因"}`。400 表示输入错误，403 表示不接受的来源，404 表示记录不存在，413 表示请求体过大，415 表示类型错误，502 表示上游模型调用失败。不会自动用另一个模型伪装为成功结果。
