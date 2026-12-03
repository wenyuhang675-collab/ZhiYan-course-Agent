"""视频清单：slug → 元信息。

新增视频时在这里加一条，然后跑 demo/prepare.py 生成演示数据。
"""
from __future__ import annotations

import json
from pathlib import Path

VIDEO_DIR = Path(r"C:\Users\文宇航\Desktop\资料\AI智能体\视频")

VIDEOS: dict[str, dict[str, str]] = {
    "deadlock": {
        "title": "2.4.1 死锁的概念",
        "course": "操作系统",
        "video": str(VIDEO_DIR / "[039]--2.4.1 死锁的概念.mp4"),
        "note": "概念辨析型：16 页 PPT，含歌词类比与哲学家进餐图示",
    },
    "producer-consumer": {
        "title": "2.3.5 生产者-消费者问题",
        "course": "操作系统",
        "video": str(VIDEO_DIR / "[034]--2.3.5_1_1 生产者-消费者问题.mp4"),
        "note": "推演型：含 P/V 操作代码与缓冲区图示",
    },
}


def load() -> dict[str, dict[str, str]]:
    return dict(VIDEOS)


def save(path: Path) -> None:
    path.write_text(json.dumps(VIDEOS, ensure_ascii=False, indent=1), encoding="utf-8")
