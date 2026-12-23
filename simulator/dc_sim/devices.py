"""设备建模：把 YAML 里的设备清单变成一个个 Device 对象。"""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Device:
    device_id: str
    device_type: str
    rack_id: str | None  # UPS 和空调不属于任何机柜，所以是 None


def load_config(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def build_devices(config: dict) -> list[Device]:
    devices = []
    for device_type, spec in config["device_types"].items():
        pattern = spec["id_pattern"]
        if "count_per_rack" in spec:  # 服务器、环境传感器：每个机柜都有
            for rack in config["site"]["racks"]:
                for i in range(1, spec["count_per_rack"] + 1):
                    device_id = pattern.format(rack=rack, index=i)
                    devices.append(Device(device_id, device_type, rack))
        else:  # UPS、空调：整个机房共用
            for i in range(1, spec["count"] + 1):
                devices.append(Device(pattern.format(index=i), device_type, None))
    return devices


if __name__ == "__main__":
    all_devices = build_devices(load_config("simulator/config/datacenter.yaml"))
    print("设备总数：", len(all_devices))
    for device in all_devices[:3] + all_devices[-3:]:
        print(device)
