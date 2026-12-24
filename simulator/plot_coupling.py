"""画出一台服务器的四个指标，检查它们是不是一起变化。"""

import matplotlib.pyplot as plt
import pandas as pd

METRICS = ["cpu_util_pct", "power_w", "outlet_temp_c", "fan_rpm"]

df = pd.read_json("data/telemetry.jsonl", lines=True)
df["event_ts"] = pd.to_datetime(df["event_ts"])
one = df[df["device_id"] == "srv-R01-01"]

fig, axes = plt.subplots(len(METRICS), 1, sharex=True, figsize=(12, 8))
for ax, name in zip(axes, METRICS, strict=True):
    ax.plot(one["event_ts"], one["metrics"].str[name], linewidth=0.8)
    ax.set_ylabel(name)
axes[0].set_title("srv-R01-01: metrics move together (UTC)")
fig.tight_layout()
fig.savefig("data/coupling.png", dpi=120)
print("已保存 data/coupling.png")
