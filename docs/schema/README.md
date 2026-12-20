# 消息格式 v1

Kafka topic `dc.telemetry.raw` 里每条消息是一个 JSON，key 为 `device_id`。

| 字段 | 类型 | 说明 |
|---|---|---|
| `event_id` | string (UUID) | 每条消息唯一，用来去重 |
| `schema_version` | int | 当前为 1，以后改格式时递增 |
| `device_id` | string | 如 `srv-R03-05`、`ups-01`、`crac-02`、`env-R03` |
| `device_type` | string | `server` / `ups` / `crac` / `env_sensor` |
| `rack_id` | string \| null | 所属机柜；UPS 和空调为 null |
| `event_ts` | string (ISO 8601, UTC) | **事件发生的时间**（不是到达时间），流处理按它开窗口 |
| `metrics` | object | 数值指标，键名见 `simulator/config/datacenter.yaml` |
| `state` | object (可选) | UPS 的 `mode`、空调的 `status` 等枚举状态 |

示例见 `telemetry_v1.example.json`。
