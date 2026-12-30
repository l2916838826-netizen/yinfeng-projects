"""批量导入 UTF-8 的逗号分隔文件。输入文本和参考标签保持逐行对应。"""
import csv
import io

from .text import LABELS, validate_text


def parse_csv(value, limit):
    if not isinstance(value, str):
        raise ValueError("请提供 CSV 文本")
    stream = io.StringIO(value.lstrip("\ufeff"), newline="")
    try:
        reader = csv.reader(stream, strict=True)
        fields = [f.strip().lower() for f in next(reader, [])]
        text_col = next((i for i,name in enumerate(fields) if name in
                         {"text","title","新闻文本","标题","新闻标题"}), None)
        if text_col is None:
            raise ValueError("CSV 需要表头 text 或 title，参考频道列为可选的 label")
        # 导出表中的预测值不能再作为真值参与评测，只接收人工复核值或明确的参考列。
        reference = next((i for i,name in enumerate(fields) if name == "reference"), None)
        if reference is None and ("confidence" not in fields or "reviewed" in fields):
            reference = next((i for i,name in enumerate(fields) if name in
                              {"label","标签","频道","参考频道"}), None)
        texts, labels = [], []
        for row in reader:
            if not any(cell.strip() for cell in row):
                continue
            if len(row) != len(fields):
                raise ValueError(f"CSV 第 {reader.line_num} 行列数不符，含英文逗号的文本请用双引号包裹")
            text = " ".join(row[text_col].split())
            label = row[reference].strip() if reference is not None else ""
            if "reviewed" in fields and row[fields.index("reviewed")].strip() != "1":
                label = ""
            if label.isascii() and label.isdigit() and len(label) == 1:
                label = LABELS[int(label)]
            if label and label not in LABELS:
                raise ValueError(f"CSV 第 {reader.line_num} 行含未知的频道标签")
            try:
                validate_text(text)
            except ValueError as err:
                raise ValueError(f"CSV 第 {reader.line_num} 行：{err}") from None
            texts.append(text)
            labels.append(label)
            if len(texts) > limit:
                raise ValueError(f"CSV 最多导入 {limit} 条新闻")
    except csv.Error as err:
        raise ValueError("CSV 格式有误，请检查引号和列分隔符") from err
    if not texts:
        raise ValueError("CSV 中没有新闻内容")
    return {"texts": texts, "labels": labels if any(labels) else None}
