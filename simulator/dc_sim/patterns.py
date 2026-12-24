"""时序模式：让数值像真的一样随时间变化。"""

import math
from datetime import datetime

import numpy as np


def daily_load(ts: datetime) -> float:
    """业务繁忙程度，0 最闲、1 最忙：15 点最高，凌晨 3 点最低，周末打四折。"""
    hour = ts.hour + ts.minute / 60
    wave = math.sin((hour - 9) / 24 * 2 * math.pi)  # -1 到 1
    load = (wave + 1) / 2  # 换算成 0 到 1
    return load * 0.4 if ts.weekday() >= 5 else load


class SensorSignal:
    """一个传感器：在目标值上叠加 个体差异 + 缓慢漂移 + 噪声。"""

    def __init__(self, metric: dict, rng: np.random.Generator):
        self.low, self.high = metric["valid_range"]
        size = 0 if metric.get("steady") else metric["baseline"]  # steady：读数不抖动
        self.noise = size * 0.01
        self.offset = rng.normal(0, size * 0.03)  # 设备的“性格”，之后不变
        self.drift = 0.0

    def read(self, target: float, rng: np.random.Generator) -> float:
        # 每次在上一次的漂移上走一小步；乘 0.999 是为了不让它越走越远
        self.drift = self.drift * 0.999 + rng.normal(0, self.noise * 0.05)
        value = target + self.offset + self.drift + rng.normal(0, self.noise)
        return round(min(max(value, self.low), self.high), 2)  # 限制在合理范围内
