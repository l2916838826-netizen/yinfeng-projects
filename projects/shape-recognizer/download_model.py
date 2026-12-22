"""下载 MediaPipe 手部关键点模型。"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path


MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
EXPECTED_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    target = Path(__file__).resolve().with_name("models") / "hand_landmarker.task"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and sha256(target) == EXPECTED_SHA256:
        print(f"模型已存在且 SHA-256 校验通过：{target}")
        return 0
    print(f"正在下载手部模型到 {target}")
    partial = target.with_suffix(".task.part")
    try:
        urllib.request.urlretrieve(MODEL_URL, partial)
        actual = sha256(partial)
        if actual != EXPECTED_SHA256:
            raise RuntimeError(
                f"模型 SHA-256 校验失败：期望 {EXPECTED_SHA256}，实际 {actual}"
            )
        partial.replace(target)
    finally:
        if partial.exists():
            partial.unlink()
    print(f"下载完成，文件大小 {target.stat().st_size} 字节")
    return 0


if __name__ == "__main__":
    sys.exit(main())
