"""画出几台服务器一周的 CPU 曲线，用眼睛检查数据像不像真的。"""

import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_json("data/telemetry.jsonl", lines=True)
df["event_ts"] = pd.to_datetime(df["event_ts"])  # 文字变成真正的时间
for device_id in ["srv-R01-01", "srv-R03-05", "srv-R05-08"]:
    one = df[df["device_id"] == device_id]
    plt.plot(one["event_ts"], one["metrics"].str["cpu_util_pct"], label=device_id, linewidth=0.8)

plt.gcf().set_size_inches(12, 4)
plt.ylabel("CPU %")
plt.title("CPU utilization over one week (UTC)")
plt.legend()
plt.tight_layout()
plt.savefig("data/week.png", dpi=120)
print("已保存 data/week.png")
