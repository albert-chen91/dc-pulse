"""检查故障场景：该受影响的设备变了，不该受影响的没变。"""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from dc_sim.devices import build_devices, load_config, make_event
from dc_sim.scenarios import SCENARIOS, get_effect

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config/datacenter.yaml")
TS = datetime(2026, 12, 21, 9, tzinfo=UTC)


def snapshot(scenario: str | None, minutes: float) -> dict[str, dict]:
    """故障发生 minutes 分钟后，每台设备的消息。"""
    rng = np.random.default_rng(42)
    events = {}
    for device in build_devices(CONFIG, rng):
        effect = get_effect(scenario, minutes, device, CONFIG)
        events[device.device_id] = make_event(device, CONFIG, TS, rng, effect)
    return events


def test_all_scenarios_in_config_are_implemented():
    assert set(SCENARIOS) == set(CONFIG["scenarios"])


def test_nothing_changes_before_the_fault():
    assert snapshot("crac_failure", minutes=-1) == snapshot(None, minutes=0)


def test_crac_failure_heats_only_its_own_racks():
    normal, fault = snapshot(None, 0), snapshot("crac_failure", 20)
    assert fault["crac-01"]["state"]["status"] == "fault"
    assert fault["crac-01"]["metrics"]["power_kw"] == 0

    def rise(device_id: str, metric: str) -> float:
        return fault[device_id]["metrics"][metric] - normal[device_id]["metrics"][metric]

    assert rise("srv-R01-01", "inlet_temp_c") > 10
    assert rise("srv-R01-01", "outlet_temp_c") > 10  # 联动：进风热，出风也热
    assert rise("env-R02", "temp_c") > 10
    assert rise("srv-R05-01", "inlet_temp_c") == 0


def test_ups_battery_drains():
    ups = snapshot("ups_on_battery", 20)["ups-01"]
    assert ups["state"]["mode"] == "on_battery"
    assert ups["metrics"]["input_voltage_v"] == 0
    assert ups["metrics"]["battery_pct"] == 70


def test_fan_vibration_grows():
    early = snapshot("fan_bearing_wear", 10)["srv-R02-03"]["metrics"]["vibration_mm_s"]
    late = snapshot("fan_bearing_wear", 60)["srv-R02-03"]["metrics"]["vibration_mm_s"]
    assert late > early + 2


def test_hot_spot_raises_cpu_and_power_in_one_rack():
    normal, fault = snapshot(None, 0), snapshot("hot_spot", 5)
    before, after = normal["srv-R04-01"]["metrics"], fault["srv-R04-01"]["metrics"]
    assert after["cpu_util_pct"] > before["cpu_util_pct"] + 20
    assert after["power_w"] > before["power_w"] + 80
    assert fault["srv-R01-01"] == normal["srv-R01-01"]
