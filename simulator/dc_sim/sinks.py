"""输出目的地：每个 sink 都有 write() 和 close()，以后加 Kafka 也照这个样子写。"""

import json
from pathlib import Path


class StdoutSink:
    """打印到屏幕。"""

    def write(self, event: dict) -> None:
        print(json.dumps(event, ensure_ascii=False))

    def close(self) -> None:
        pass  # 屏幕不需要关闭


class FileSink:
    """写到 JSONL 文件：一行一条 JSON。"""

    def __init__(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)  # 没有 data/ 文件夹就自动创建
        self.file = path.open("w", encoding="utf-8")

    def write(self, event: dict) -> None:
        self.file.write(json.dumps(event, ensure_ascii=False) + "\n")

    def close(self) -> None:
        self.file.close()
