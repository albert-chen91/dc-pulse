"""画出每个机柜的平均进风温度，检查空调故障的效果。"""

import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_json("data/telemetry.jsonl", lines=True)
df["event_ts"] = pd.to_datetime(df["event_ts"])
servers = df[df["device_type"] == "server"].copy()
servers["inlet"] = servers["metrics"].str["inlet_temp_c"]
by_rack = servers.groupby(["event_ts", "rack_id"])["inlet"].mean().unstack()

by_rack.plot(figsize=(12, 4), linewidth=1)
plt.ylabel("inlet temp (°C)")
plt.xlabel("")
plt.title("Average inlet temperature by rack (UTC)")
plt.tight_layout()
plt.savefig("data/scenario.png", dpi=120)
print("已保存 data/scenario.png")
