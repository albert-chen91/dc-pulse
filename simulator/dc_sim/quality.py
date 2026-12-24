"""数据质量问题：故意制造重复、迟到和错误的消息。"""

import numpy as np


def add_duplicates(event: dict, probability: float, rng: np.random.Generator) -> list[dict]:
    """返回要发送的消息：通常是 1 条，偶尔是一模一样的 2 条。"""
    if rng.random() < probability:
        return [event, event]
    return [event]
