"""可选步骤。复现随项目提供的精简中文词频表，来源见 licenses。"""
import gzip
import re
from pathlib import Path

from .fetch import ROOT, download

SOURCE = ("https://raw.githubusercontent.com/fxsjy/jieba/"
          "67fa2e36e72f69d9134b8a1037b83fbb070b9775/jieba/dict.txt")
CHECKSUM = "7197c3211ddd98962b036cdf40324d1ea2bfaa12bd028e68faa70111a88e12a8"
TARGET = Path(__file__).resolve().parents[1] / "hive" / "zh-words.tsv.gz"
TERMS = """人工智能 大模型 生成式 机器学习 折叠屏 处理器 智能手机 操作系统 半导体 端侧 自研 算力 数据中心
国产芯片 高考 招生计划 本科 学区房 房贷 首套房 新房 二手房 楼盘 股市 涨停 跌停 个股 大盘 上市公司 年报
交易所 股价 货币政策 新能源 央行 消防员 电影 票房 影院 档期 导演 半决赛 总决赛 新版本 副本 网游
手游 电子竞技 电竞 外交部 发言人 记者会 首脑会晤""".split()


def build(source, target=TARGET):
    freq = {}
    for line in source.read_text(encoding="utf-8").splitlines():
        word, n, *_ = line.split()
        if re.fullmatch(r"[\u3400-\u9fff]{1,6}", word) and (len(word) == 1 or int(n) >= 5):
            freq[word] = int(n)
    for word in TERMS:
        freq[word] = max(180, freq.get(word, 0))
    raw = "".join(f"{w}\t{n}\n" for w, n in sorted(freq.items()))
    target.write_bytes(gzip.compress(raw.encode(), mtime=0))


if __name__ == "__main__":
    source = ROOT / "jieba-dict.txt"
    download(source, SOURCE, CHECKSUM)
    build(source)
