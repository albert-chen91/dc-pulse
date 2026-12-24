"""故障场景：每个函数回答“故障发生 minutes 分钟后，这台设备受什么影响”。"""

import math

from dc_sim.devices import Device, Effect


def crac_failure(minutes: float, device: Device, config: dict) -> Effect:
    """crac-01 停机，它负责的机柜在 10–20 分钟内升温约 15°C。"""
    rise = 15 * (1 - math.exp(-minutes / 8))  # 先快后慢，逐渐接近 15
    if device.device_id == "crac-01":
        return Effect(
            add={"supply_temp_c": rise, "return_temp_c": rise},
            fix={"power_kw": 0.0, "compressor_vib_mm_s": 0.0},
            state={"status": "fault"},
        )
    if device.rack_id in config["device_types"]["crac"]["cools"]["crac-01"]:
        if device.device_type == "server":
            return Effect(add={"inlet_temp_c": rise})
        return Effect(add={"temp_c": rise})  # 环境传感器
    return Effect()


def ups_on_battery(minutes: float, device: Device, config: dict) -> Effect:
    """市电中断：所有 UPS 切到电池，每分钟掉 1.5% 的电。"""
    if device.device_type == "ups":
        battery = round(max(100 - 1.5 * minutes, 0.0), 2)
        return Effect(
            fix={"input_voltage_v": 0.0, "battery_pct": battery},
            state={"mode": "on_battery"},
        )
    return Effect()


def fan_bearing_wear(minutes: float, device: Device, config: dict) -> Effect:
    """srv-R02-03 的风扇轴承磨损，振动每分钟增加 0.05 mm/s。"""
    if device.device_id == "srv-R02-03":
        return Effect(add={"vibration_mm_s": 0.05 * minutes})
    return Effect()


def hot_spot(minutes: float, device: Device, config: dict) -> Effect:
    """R04 机柜的负载突增。"""
    if device.rack_id == "R04" and device.device_type == "server":
        return Effect(add={"cpu_util_pct": 35})
    return Effect()


SCENARIOS = {
    "crac_failure": crac_failure,
    "ups_on_battery": ups_on_battery,
    "fan_bearing_wear": fan_bearing_wear,
    "hot_spot": hot_spot,
}


def get_effect(name: str | None, minutes: float, device: Device, config: dict) -> Effect:
    if name is None or minutes < 0:  # 没有注入故障，或者故障还没发生
        return Effect()
    return SCENARIOS[name](minutes, device, config)
