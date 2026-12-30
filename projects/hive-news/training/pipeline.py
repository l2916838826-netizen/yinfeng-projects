"""一次完成数据准备、训练与评测。实验写入 local/runs，交付模型不受影响。"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .common import HERE


def execute(module, *args):
    cmd = [sys.executable, "-u", "-m", "training." + module, *map(str, args)]
    print("\n>", subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=HERE, check=True)


def pipeline(options):
    root = (HERE / "local" / "runs" / options.name).resolve()
    if root.parent != (HERE / "local" / "runs").resolve():
        raise ValueError("实验名称不能包含路径")
    if root.exists() and any(root.iterdir()):
        raise ValueError(f"{root} 已有实验，请通过 --name 指定新名称")
    full = options.dataset == "thucnews"
    root.mkdir(parents=True, exist_ok=True)
    raw, data, models = HERE / "local" / "raw", root / "clean", root / "models"
    if full:
        execute("fetch", *(["--bert"] if options.bert else []))
    elif options.bert:
        execute("fetch", "--models-only")
    if options.csv:
        source = options.csv.resolve()
    elif full:
        source = raw
    else:
        source = HERE / "examples" / "labeled.csv"
    execute("prepare", "--source", source, "--out", data, "--limit", options.limit)
    execute("baselines", "--data", data, "--out", models, "--jobs", options.jobs,
            "--subwords", *(["--search"] if full or options.search else []))
    if options.bert:
        ckpt = root / "checkpoints"
        args = ["--data", data, "--checkpoints", ckpt, "--epochs", options.epochs,
                "--threads", options.threads, "--batch", options.batch]
        if options.device:
            args += ["--device", options.device]
        execute("bert", *args)
        execute("bert", *args, "--distill-from", ckpt / "teacher", "--lr", "0.0002")
        execute("compress", "--checkpoints", ckpt, "--data", data, "--work", root / "compressed", "--out", models)
    execute("evaluate", "--data", data, "--models", models)
    print("\n本次实验模型可通过下方命令启动", flush=True)
    print(subprocess.list2cmdline(["python", "run.py", "--models", str(models),
                                  "--db", str(root/"history.sqlite3"), "--port", "8766"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    dataset = p.add_mutually_exclusive_group()
    dataset.add_argument("--dataset", choices=["sample", "thucnews"], default="sample")
    dataset.add_argument("--csv", type=Path, help="自定义 CSV，表头为 text,label")
    p.add_argument("--name", required=True, help="本次实验名称，保存在 local/runs/ 下")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--search", action="store_true")
    p.add_argument("--bert", action="store_true", help="同时运行教师、学生与压缩实验")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--batch", type=int, default=128)
    p.add_argument("--device", help="cpu 或 cuda，默认由 torch 选择")
    args = p.parse_args()
    if min(args.jobs, args.threads, args.epochs, args.batch) < 1 or args.limit < 0:
        p.error("超参数不符合取值范围")
    try:
        pipeline(args)
    except ValueError as e:
        p.error(str(e))
