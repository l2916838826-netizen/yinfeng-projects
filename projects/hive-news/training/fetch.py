"""获取可复现实验所需的公开数据与预训练权重，不会在服务启动时执行。"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / "local"
SOURCES = {
    "raw": (
        "https://raw.githubusercontent.com/649453932/Chinese-Text-Classification-Pytorch/"
        "6cb26819af7b646275aff8a4693676f2849e67f6/THUCNews/data/",
        {
            "class.txt": "005e8813ad639c219e5902dc84889202b4a717b4238497d26c3fbd5e43927a86",
            "train.txt": "ba6fcbbb8fb809a9eb2be443b6b4db533c147861d94ebe0931b8c6092d8abe94",
            "dev.txt": "6ed73aa2c57ee1560c8f76570d48735c4b1c29ae4983fe3523d56e115813e175",
            "test.txt": "ebecc8c896635ad69730083ca7b81d37c42c9a5779bc05c9d2479d894e34f026",
        }),
    "base/teacher": (
        "https://huggingface.co/uer/chinese_roberta_L-4_H-256/resolve/"
        "68d674689f3c9d425e5436149c8acece077187f1/",
        {
            "config.json": "e0c8ad2f73ad1e93565e972486985a168087adddc998168dca19c4188265b661",
            "vocab.txt": "45bbac6b341c319adc98a532532882e91a9cefc0329aa57bac9ae761c27b291c",
            "pytorch_model.bin": "c60f6fde023a817b263dab52a4d0767ae139be98971da4a1a070c695ad24612e",
        }),
    "base/student": (
        "https://huggingface.co/uer/chinese_roberta_L-2_H-128/resolve/"
        "151f4204cbb5784c4126a89a94ef0bb044273ac0/",
        {
            "config.json": "609dc78e1e2b5d4aaaaacacb7c1a18b2fe33f33abce38631ff48918e647da3d5",
            "vocab.txt": "f7863b040bae29ac474065729355252248c92d41141c1e09fbf21dd3e593a238",
            "pytorch_model.bin": "194e5adf1875070804fb6117eb52f66be1fbcfb6a0f04c885e1f85f707ea423c",
        })
}


def matches(path, expected):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected


def download(path, url, expected):
    if matches(path, expected):
        print("已校验", path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    for attempt in range(3):
        try:
            print(f"下载 {path.name} → {path.parent}", flush=True)
            with urlopen(Request(url, headers={"User-Agent": "hive-news/1.0"}), timeout=90) as response:
                with temp.open("wb") as stream:
                    shutil.copyfileobj(response, stream)
            if not matches(temp, expected):
                raise ValueError(f"内容校验失败，未使用 {path.name}。请核对来源和版本")
            os.replace(temp, path)
            return
        except (OSError, ValueError):
            temp.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bert", action="store_true", help="同时下载教师与学生的预训练权重")
    mode.add_argument("--models-only", action="store_true", help="只下载教师与学生权重，不下载新闻数据")
    args = parser.parse_args()
    for folder, (url, files) in SOURCES.items():
        if folder == "raw" and args.models_only:
            continue
        if folder != "raw" and not (args.bert or args.models_only):
            continue
        for filename, sha in files.items():
            download(args.root / folder / filename, url + filename, sha)
