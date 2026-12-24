"""检查设备列表、消息格式和时序模式。"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from dc_sim.devices import build_devices, load_config, make_event
from dc_sim.patterns import daily_load

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config/datacenter.yaml")
MONDAY = datetime(2026, 12, 21, tzinfo=UTC)


def simulate(seed: int, hours: int = 24) -> list[dict]:
    """每小时采样一次，返回所有消息。"""
    rng = np.random.default_rng(seed)
    devices = build_devices(CONFIG, rng)
    times = [MONDAY + timedelta(hours=h) for h in range(hours)]
    return [make_event(d, CONFIG, ts, rng) for ts in times for d in devices]


def test_53_unique_devices():
    ids = [event["device_id"] for event in simulate(seed=42, hours=1)]
    assert len(ids) == 53
    assert len(set(ids)) == 53


def test_same_seed_gives_same_events():
    assert simulate(seed=42) == simulate(seed=42)
    assert simulate(seed=42) != simulate(seed=7)


def test_values_match_schema_and_range():
    for event in simulate(seed=42):
        spec = CONFIG["device_types"][event["device_type"]]
        assert set(event["metrics"]) == set(spec["metrics"])
        assert ("state" in event) == ("states" in spec)
        for name, value in event["metrics"].items():
            low, high = spec["metrics"][name]["valid_range"]
            assert low <= value <= high, f"{event['device_id']}.{name} = {value}"


def test_busy_by_day_and_quiet_on_weekend():
    afternoon = MONDAY + timedelta(hours=15)
    night = MONDAY + timedelta(hours=3)
    saturday = afternoon + timedelta(days=5)
    assert daily_load(afternoon) > daily_load(saturday) > daily_load(night)


def test_server_metrics_move_together():
    events = [e for e in simulate(seed=42) if e["device_id"] == "srv-R01-01"]
    cpu = [e["metrics"]["cpu_util_pct"] for e in events]
    for name in ["power_w", "outlet_temp_c", "fan_rpm"]:
        other = [e["metrics"][name] for e in events]
        assert np.corrcoef(cpu, other)[0, 1] > 0.9, name  # 1 表示完全同步


def test_battery_is_full_when_online():
    for event in simulate(seed=42):
        if event["device_type"] == "ups":
            assert event["metrics"]["battery_pct"] == 100
