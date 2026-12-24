"""设备建模：把 YAML 里的设备清单变成一个个 Device 对象，并生成消息。"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

from dc_sim.patterns import SensorSignal, daily_load

CPU_SWING = 20  # CPU 在 baseline 上下最多浮动 20 个百分点


@dataclass
class Device:
    device_id: str
    device_type: str
    rack_id: str | None  # UPS 和空调不属于任何机柜，所以是 None
    signals: dict[str, SensorSignal]  # 每个指标对应一个传感器


@dataclass
class Effect:
    """故障对一台设备的影响。什么都不填就是“没有影响”。"""

    add: dict[str, float] = field(default_factory=dict)  # 在正常值上加多少，会继续触发联动
    fix: dict[str, float] = field(default_factory=dict)  # 直接变成这个值，不加噪声
    state: dict[str, str] = field(default_factory=dict)  # 新的状态


def load_config(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def build_devices(config: dict, rng: np.random.Generator) -> list[Device]:
    devices = []
    for device_type, spec in config["device_types"].items():
        pattern = spec["id_pattern"]
        if "count_per_rack" in spec:  # 服务器、环境传感器：每个机柜都有
            for rack in config["site"]["racks"]:
                for i in range(1, spec["count_per_rack"] + 1):
                    device_id = pattern.format(rack=rack, index=i)
                    devices.append(Device(device_id, device_type, rack, make_signals(spec, rng)))
        else:  # UPS、空调：整个机房共用
            for i in range(1, spec["count"] + 1):
                device_id = pattern.format(index=i)
                devices.append(Device(device_id, device_type, None, make_signals(spec, rng)))
    return devices


def make_signals(spec: dict, rng: np.random.Generator) -> dict[str, SensorSignal]:
    return {name: SensorSignal(metric, rng) for name, metric in spec["metrics"].items()}


def compute_targets(device: Device, spec: dict, ts: datetime, effect: Effect) -> dict[str, float]:
    """这一刻每个指标“理论上”应该是多少（还没有加漂移和噪声）。"""
    base = {name: metric["baseline"] for name, metric in spec["metrics"].items()}
    t = dict(base)  # 复制一份再改，保留原来的 baseline 用来做比较
    for name, amount in effect.add.items():
        t[name] += amount
    swing = 2 * daily_load(ts) - 1  # -1 最闲，1 最忙

    if device.device_type == "server":  # CPU ↑ → 功率 ↑ → 出风温度 ↑ → 风扇加速
        t["cpu_util_pct"] += CPU_SWING * swing
        cpu = t["cpu_util_pct"] + device.signals["cpu_util_pct"].offset  # 算上这台机器的“性格”
        t["power_w"] += 4 * (cpu - base["cpu_util_pct"])
        t["outlet_temp_c"] = t["inlet_temp_c"] + 0.0275 * t["power_w"]
        t["fan_rpm"] += 300 * (t["outlet_temp_c"] - base["outlet_temp_c"])
    elif device.device_type == "ups":  # 服务器用电多 → UPS 负载高
        t["load_pct"] += 10 * swing
        t["output_power_kw"] *= t["load_pct"] / base["load_pct"]
    elif device.device_type == "crac":  # 回风越热 → 空调越费电
        t["return_temp_c"] += 2 * swing
        t["power_kw"] += 0.8 * (t["return_temp_c"] - base["return_temp_c"])
    elif device.device_type == "env_sensor":
        t["temp_c"] += swing
    return t


def make_event(
    device: Device,
    config: dict,
    ts: datetime,
    rng: np.random.Generator,
    effect: Effect | None = None,
) -> dict:
    """生成一台设备在 ts 这一刻的一条消息。"""
    effect = effect or Effect()
    spec = config["device_types"][device.device_type]
    targets = compute_targets(device, spec, ts, effect)
    metrics = {name: device.signals[name].read(targets[name], rng) for name in targets}
    metrics.update(effect.fix)
    event = {
        "event_id": str(uuid.UUID(bytes=rng.bytes(16), version=4)),
        "schema_version": 1,
        "device_id": device.device_id,
        "device_type": device.device_type,
        "rack_id": device.rack_id,
        "event_ts": ts.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "metrics": metrics,
    }
    if "states" in spec:  # 只有 UPS 和空调有状态；第一个就是正常状态
        event["state"] = {name: values[0] for name, values in spec["states"].items()}
        event["state"].update(effect.state)
    return event
