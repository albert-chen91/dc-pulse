"""命令行入口：uv run python -m dc_sim --duration 10m --sink file"""

import argparse
from datetime import UTC, datetime, timedelta

import numpy as np

from dc_sim.devices import build_devices, load_config, make_event
from dc_sim.quality import add_duplicates
from dc_sim.scenarios import SCENARIOS, get_effect
from dc_sim.sinks import FileSink, StdoutSink

UNITS = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}


def parse_duration(text: str) -> timedelta:
    """把 '60s'、'10m'、'24h' 变成 timedelta。"""
    number, unit = text[:-1], text[-1:]
    if unit not in UNITS or not number.isdigit() or int(number) == 0:
        raise argparse.ArgumentTypeError(f"看不懂的时长：{text!r}，应该像 60s、10m、24h")
    return timedelta(**{UNITS[unit]: int(number)})


def parse_start(text: str) -> datetime:
    """把 '2026-12-21T00:00:00Z' 变成 datetime；没写时区就当作 UTC。"""
    ts = datetime.fromisoformat(text)
    return ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)


def main() -> None:
    parser = argparse.ArgumentParser(prog="dc_sim", description="数据中心传感器模拟器")
    parser.add_argument("--config", default="simulator/config/datacenter.yaml")
    parser.add_argument("--start", type=parse_start, default=datetime.now(UTC))
    parser.add_argument("--duration", type=parse_duration, default="1m")
    parser.add_argument("--step", type=parse_duration, default="1s")
    parser.add_argument("--sink", choices=["stdout", "file"], default="stdout")
    parser.add_argument("--out", default="data/telemetry.jsonl")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scenario", choices=list(SCENARIOS), help="注入一种故障")
    parser.add_argument("--scenario-at", type=parse_duration, default="10m", help="多久后发生")
    parser.add_argument("--dirty", action="store_true", help="混入有质量问题的数据")
    args = parser.parse_args()

    config = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    devices = build_devices(config, rng)
    quality_rng = np.random.default_rng(args.seed + 1)  # 单独一个，不影响正常数据
    duplicate_probability = config["quality_issues"]["duplicate_probability"] if args.dirty else 0
    sink = FileSink(args.out) if args.sink == "file" else StdoutSink()

    count = 0
    ts = args.start
    try:
        while ts < args.start + args.duration:
            minutes = (ts - args.start - args.scenario_at) / timedelta(minutes=1)
            for device in devices:
                effect = get_effect(args.scenario, minutes, device, config)
                event = make_event(device, config, ts, rng, effect)
                for message in add_duplicates(event, duplicate_probability, quality_rng):
                    sink.write(message)
                    count += 1
            ts += args.step  # 模拟时间往前跳一步，不真的等待
    finally:
        sink.close()  # 就算中途出错，也保证文件被关好

    if args.sink == "file":
        print(f"写入 {count} 条消息到 {args.out}")


if __name__ == "__main__":
    main()
