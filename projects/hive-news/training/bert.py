"""微调 UER 中文 BERT，或用教师软标签蒸馏两层学生。"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
from pathlib import Path
from time import perf_counter

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset
from transformers import BertForSequenceClassification, get_linear_schedule_with_warmup

from hive.text import LABELS, MAX_TOKENS, CharTokenizer
from .common import DATA, HERE, metrics, read_split, verified_stats, write_json

LOCAL = HERE / "local"


class NewsDataset(Dataset):
    def __init__(self, rows, tokenizer):
        texts, labels = rows
        # 一次编码，多轮复用；collate 仅补齐当前批次，减少无效注意力计算。
        self.ids = [tokenizer.encode(t) for t in texts]
        self.labels = labels

    def __len__(self):
        return len(self.ids)

    def __getitem__(self, index):
        return index, self.ids[index], self.labels[index]


def collate(batch):
    indices, rows, y = zip(*batch)
    size = max(map(len, rows))
    ids = torch.tensor([row + [0] * (size - len(row)) for row in rows], dtype=torch.long)
    return torch.tensor(indices), ids, ids.ne(0).long(), torch.tensor(y, dtype=torch.long)


def loader(dataset, args, shuffle=False):
    return DataLoader(dataset, batch_size=args.batch, shuffle=shuffle, num_workers=0,
                      collate_fn=collate, pin_memory=args.device.startswith("cuda"))


@torch.inference_mode()
def predict(model, dataset, args):
    model.eval()
    scores = torch.zeros(len(dataset), len(LABELS))
    for idx, ids, mask, _ in loader(dataset, args):
        scores[idx] = model(input_ids=ids.to(args.device),
                            attention_mask=mask.to(args.device)).logits.float().cpu()
    return scores


def distillation_loss(logits, labels, teacher_logits=None, temperature=3.0, alpha=0.6):
    hard = F.cross_entropy(logits, labels)
    if teacher_logits is None:
        return hard
    soft = F.kl_div(F.log_softmax(logits / temperature, dim=-1),
                    F.softmax(teacher_logits / temperature, dim=-1),
                    reduction="batchmean") * temperature ** 2
    return alpha * soft + (1 - alpha) * hard


def run(args):
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    kind = "student" if args.distill_from else "teacher"
    base = args.base / kind
    destination = args.checkpoints / kind
    if args.distill_from and args.distill_from.resolve() == destination.resolve():
        raise ValueError("教师和学生的保存目录不能相同")
    destination.mkdir(exist_ok=True, parents=True)
    data_id = verified_stats(args.data)["splits"]["train"]["sha256"]
    print(kind, args.device, "预编码数据", flush=True)
    tokenizer = CharTokenizer(base / "vocab.txt")
    train_rows = read_split(args.data, "train")
    train = NewsDataset(train_rows, tokenizer)
    dev = NewsDataset(read_split(args.data, "dev"), tokenizer)
    stream = loader(train, args, shuffle=True)
    soft_targets = None
    if args.distill_from:
        print("教师在训练集上生成软标签", flush=True)
        meta = json.loads((args.distill_from / "training.json").read_text(encoding="utf-8"))
        if meta["train_sha256"] != data_id or meta["labels"] != list(LABELS):
            raise ValueError("教师与当前数据集不一致")
        teacher = BertForSequenceClassification.from_pretrained(args.distill_from, local_files_only=True)
        teacher.to(args.device)
        teacher_tokenizer = CharTokenizer(args.distill_from / "vocab.txt")
        teacher_dataset = train if teacher_tokenizer.vocab == tokenizer.vocab else NewsDataset(
            train_rows, teacher_tokenizer)
        soft_targets = predict(teacher, teacher_dataset, args)
        del teacher, teacher_dataset

    model = BertForSequenceClassification.from_pretrained(
        base, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)),
        label2id={s: i for i, s in enumerate(LABELS)}, local_files_only=True,
        weights_only=True, attn_implementation="sdpa")
    model.to(args.device)
    if len(tokenizer.vocab) != model.config.vocab_size:
        raise ValueError("预训练模型词表不匹配")
    decay, stable = [], []
    for name, parameter in model.named_parameters():
        (stable if name.endswith(("bias", "LayerNorm.weight")) else decay).append(parameter)
    optimizer = torch.optim.AdamW([{"params": decay, "weight_decay": .01},
                                   {"params": stable, "weight_decay": 0.}], lr=args.lr)
    steps = args.epochs * len(stream)
    scheduler = get_linear_schedule_with_warmup(optimizer, math.ceil(steps * .06), steps)
    best_f1, best_epoch, log = -1., None, []
    started = perf_counter()
    for epoch in range(1, args.epochs + 1):
        model.train()
        epoch_loss = 0.
        for step, (idx, ids, mask, labels) in enumerate(stream, 1):
            labels = labels.to(args.device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(input_ids=ids.to(args.device), attention_mask=mask.to(args.device)).logits
            target = soft_targets[idx].to(args.device) if soft_targets is not None else None
            loss = distillation_loss(logits, labels, target, args.temperature, args.alpha)
            if not torch.isfinite(loss):
                raise RuntimeError("损失出现异常数值，请减小学习率")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step()
            scheduler.step()
            epoch_loss += float(loss.detach()) * len(idx)
            if step == 1 or step % 100 == 0:
                print(f"epoch {epoch}/{args.epochs}, {step}/{len(stream)}, "
                      f"loss {loss.item():.4f}, {perf_counter() - started:.1f}s", flush=True)
        scores = predict(model, dev, args)
        report = metrics(dev.labels, scores.argmax(1).numpy())
        row = {"epoch": epoch, "train_loss": round(epoch_loss / len(train), 6),
               "dev_macro_f1": report["macro_f1"], "dev_accuracy": report["accuracy"],
               "elapsed_seconds": round(perf_counter() - started, 1)}
        print(row, flush=True)
        log.append(row)
        if report["macro_f1"] > best_f1:
            best_epoch, best_f1 = epoch, report["macro_f1"]
            model.save_pretrained(destination, safe_serialization=True)
            shutil.copyfile(base / "vocab.txt", destination / "vocab.txt")
        write_json(destination / "training.json", {
            "kind": kind, "labels": LABELS, "max_tokens": MAX_TOKENS,
            "seed": args.seed, "lr": args.lr, "batch": args.batch, "epochs": args.epochs,
            "train_sha256": data_id, "best_epoch": best_epoch, "history": log,
            "distillation": {"temperature": args.temperature, "alpha": args.alpha} if args.distill_from else None,
        })


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--base", type=Path, default=LOCAL / "base")
    p.add_argument("--checkpoints", type=Path, default=LOCAL / "checkpoints")
    p.add_argument("--distill-from", type=Path, help="微调后的教师目录，启用知识蒸馏")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--batch", type=int, default=128)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--temperature", type=float, default=3.)
    p.add_argument("--alpha", type=float, default=.6, help="蒸馏损失权重")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = p.parse_args()
    if min(args.epochs, args.batch, args.threads, args.lr, args.temperature) <= 0 or not 0 <= args.alpha <= 1:
        p.error("轮次、批大小、线程、学习率和温度必须为正数，alpha 在 0 到 1 之间")
    run(args)
