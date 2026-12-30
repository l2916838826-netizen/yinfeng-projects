"""从命令行执行本地分类，输出 JSON，不保存历史。"""
import argparse
import json
import os
from pathlib import Path

from hive.classify import Classifier
from hive.text import validate_text

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", help="用引号括起的标题或导语")
    parser.add_argument("--model", default="bert", choices=["bert", "student", "forest", "fasttext",
                                                               "fasttext_word", "qwen", "qwen_prompt", "all"])
    parser.add_argument("--models", type=Path, default=Path(os.getenv(
        "HIVE_MODELS", Path(__file__).resolve().parent / "models")))
    parser.add_argument("--explain", action="store_true")
    args = parser.parse_args()
    classifier = Classifier(args.models)
    try:
        keys = list(classifier.models.meta) if args.model == "all" else [args.model]
        if not keys:
            raise ValueError("没有可用的本地模型")
        results = [classifier.predict(k, validate_text(args.text), args.explain) for k in keys]
    except ValueError as e:
        parser.error(str(e))
    print(json.dumps(results if args.model == "all" else results[0], ensure_ascii=False, indent=2))
