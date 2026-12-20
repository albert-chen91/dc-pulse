"""检查设备清单和消息格式示例是否自洽。"""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((ROOT / "simulator/config/datacenter.yaml").read_text())
EXAMPLE = json.loads((ROOT / "docs/schema/telemetry_v1.example.json").read_text())


def device_count() -> int:
    racks = len(CONFIG["site"]["racks"])
    types = CONFIG["device_types"]
    total = 0
    for spec in types.values():
        if "count_per_rack" in spec:
            total += spec["count_per_rack"] * racks
        else:
            total += spec["count"]
    return total


def test_total_device_count_is_53():
    # 40 台服务器 + 4 UPS + 4 空调 + 5 环境传感器
    assert device_count() == 53


def test_valid_ranges_are_ordered():
    for dtype, spec in CONFIG["device_types"].items():
        for name, metric in spec["metrics"].items():
            low, high = metric["valid_range"]
            assert low < high, f"{dtype}.{name}"
            assert low <= metric["baseline"] <= high, f"{dtype}.{name} baseline 超出范围"


def test_example_message_matches_config():
    assert EXAMPLE["schema_version"] == 1
    expected = set(CONFIG["device_types"][EXAMPLE["device_type"]]["metrics"])
    assert set(EXAMPLE["metrics"]) == expected
    for name, value in EXAMPLE["metrics"].items():
        low, high = CONFIG["device_types"]["server"]["metrics"][name]["valid_range"]
        assert low <= value <= high
