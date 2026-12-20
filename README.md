# DC Pulse：数据中心机房实时监控数据平台

> 一个端到端的流式数据工程项目：模拟一间有几十台服务器、UPS 和精密空调的机房，把它们持续产生的传感器数据**采集 → 流式处理 → 存储 → 可视化**，同时支持**秒级实时监控**和**历史分析**。

![status](https://img.shields.io/badge/status-in%20progress-yellow)
![python](https://img.shields.io/badge/python-3.12-blue)
![terraform](https://img.shields.io/badge/IaC-terraform-purple)

---

## 目录

1. [项目背景](#1-项目背景)
2. [系统架构](#2-系统架构)
3. [技术栈与选型理由](#3-技术栈与选型理由)
4. [模拟的机房](#4-模拟的机房)
5. [数据设计](#5-数据设计)
6. [目录结构](#6-目录结构)
7. [快速开始（本地）](#7-快速开始本地)
8. [部署到云上](#8-部署到云上)
9. [开发路线图](#9-开发路线图)
10. [成本控制](#10-成本控制)
11. [关键设计决策](#11-关键设计决策)
12. [后续可扩展方向](#12-后续可扩展方向)

---

## 1. 项目背景

数据中心的运维团队需要回答两类问题：

| 类型 | 例子 | 对延迟的要求 | 由谁负责 |
|---|---|---|---|
| **实时监控** | 3 号机柜进风温度是不是正在飙升？哪台 UPS 切到了电池供电？ | 秒级 | 热路径：Kafka → Spark → InfluxDB → Grafana |
| **历史分析** | 上个月每天的 PUE 是多少？哪台空调故障最频繁？功率和温度有什么关系？ | 分钟到小时级 | 冷路径：Kafka → Spark → S3 → Snowflake → dbt |

本项目把这两条路径搭在同一套数据流上，这也是业界常见的 **Lambda / Kappa 风格**架构的简化版。

---

## 2. 系统架构

```mermaid
flowchart LR
    subgraph SRC["① 数据源"]
        G["Python 传感器模拟器<br/>numpy 时序模式 + Faker 元数据"]
    end

    subgraph MQ["② 消息队列 · Confluent Cloud"]
        T1[("dc.telemetry.raw")]
        T2[("dc.telemetry.dlq<br/>坏数据")]
    end

    subgraph PROC["③ 流处理 · AWS EC2"]
        S1["Spark 热路径作业<br/>清洗 / 去重 / 1 分钟窗口聚合 / 规则告警"]
        S2["Spark 冷路径作业<br/>落地明细 Parquet"]
    end

    subgraph HOT["④ 热存储 + 实时看板"]
        I[("InfluxDB 3 Core")]
        GF["Grafana"]
    end

    subgraph COLD["⑤ 冷存储 + 数仓"]
        S3[("S3 数据湖<br/>Parquet, 按 dt/hour 分区")]
        SP["Snowpipe<br/>自动导入"]
        SF[("Snowflake<br/>RAW → STAGING → MARTS")]
        DBT["dbt 建模 + 测试"]
    end

    G -->|JSON, key=device_id| T1
    T1 --> S1
    T1 --> S2
    S1 -->|解析失败| T2
    S1 -->|清洗后明细 + 聚合 + 告警| I
    I --> GF
    S2 --> S3 --> SP --> SF
    DBT -->|建模| SF

    TF["Terraform<br/>管理 AWS + Confluent + Snowflake"] -.-> MQ
    TF -.-> PROC
    TF -.-> COLD
```

**一句话解释每个组件在干什么：**

- **模拟器**：假装自己是机房里几十台设备，每秒发一次读数。
- **Kafka**：数据的"中转站"，生产者和消费者解耦，下游挂了数据也不会丢。
- **Spark Structured Streaming**：从 Kafka 读数据，清洗、去重、按时间窗口聚合，再分发到两个地方。
- **InfluxDB**：专门存"带时间戳的数字"的数据库，查最近几小时的曲线非常快。
- **Grafana**：画实时曲线、热力图，并在温度超标时发告警。
- **S3**：便宜的长期存储，所有原始明细都以 Parquet 文件留一份。
- **Snowflake + dbt**：数据仓库，把原始数据整理成可以直接回答业务问题的表。
- **Terraform**：用代码描述所有云资源，一条命令创建，一条命令销毁。

---

## 3. 技术栈与选型理由

| 层 | 选用 | 理由 |
|---|---|---|
| 数据生成 | Python 3.12 + **numpy**（时序）+ Faker（元数据） | Faker 擅长生成假名字、序列号，但不会生成"有规律的时序数据"；日周期、漂移、噪声、故障要用 numpy 自己写 |
| 消息队列 | Apache Kafka（本地 KRaft 模式 / 云上 Confluent Cloud Basic 集群） | 业界标准；Confluent 托管省去运维 |
| 流处理 | **Spark Structured Streaming（PySpark 4.x）** | 用 Python 写、调试简单、岗位需求多；批流同一套 API，冷热两条路径都能写 |
| 时序库 | InfluxDB 3 Core（开源，Docker 部署） | 定位就是"最近数据的高速查询"，正好对应实时监控；支持 SQL；长期历史交给 Snowflake |
| 数据湖 | Amazon S3 + Parquet | 数据不被任何一个试用账号"绑架"；Snowflake 过期后数据还在 |
| 数据仓库 | Snowflake + Snowpipe | 自动从 S3 导入；VARIANT 类型直接存 JSON |
| 数仓建模 | **dbt Core** | 把 SQL 变成有版本、有测试、有文档的工程代码，是现在数据岗面试的高频考点 |
| 可视化 | Grafana（自托管） | 原生支持 InfluxDB，自带告警 |
| 基础设施 | Terraform（aws / confluent / snowflake 三个 provider） | 全部资源代码化，可重复、可销毁 |
| 运行环境 | 单台 EC2 + Docker Compose | 对学习项目来说最省钱，避免 EMR / MSK / EKS 的高额费用 |
| 工程化 | uv、ruff、pytest、pre-commit、GitHub Actions | 让项目看起来像"真实团队的代码" |

---

## 4. 模拟的机房

### 4.1 设备清单（可在 `simulator/config/datacenter.yaml` 修改）

| 设备 | 数量 | 位置 | 指标 |
|---|---|---|---|
| 服务器 `srv-R{rack}-{u}` | 40 台（5 个机柜 × 8） | R01–R05 | 进风温度、出风温度、CPU 利用率、功率(W)、风扇转速、振动(mm/s) |
| UPS `ups-{n}` | 4 台 | 配电室 | 输入电压、输出负载%、电池电量%、电池温度、输出功率(kW)、供电模式 |
| 精密空调 CRAC `crac-{n}` | 4 台 | 机房两侧 | 送风温度、回风温度、湿度%、压缩机振动、功率(kW)、运行状态 |
| 环境传感器 `env-R{rack}` | 5 个 | 每个机柜一个 | 温度、湿度 |

### 4.2 时序模式（让数据"像真的"）

- **日周期**：业务高峰（工作日白天）CPU 利用率更高 → 正弦曲线叠加工作日/周末差异
- **指标联动**：CPU ↑ → 功率 ↑ → 出风温度 ↑；空调功率随回风温度变化
- **缓慢漂移**：随机游走，模拟传感器老化
- **噪声**：高斯噪声
- **每台设备有自己的"性格"**：基线和噪声幅度各不相同（用固定随机种子，可复现）

### 4.3 故障场景（可通过命令行注入）

| 场景 | 表现 | 用来测试 |
|---|---|---|
| `crac_failure` | 某台空调停机，附近机柜温度在 10–20 分钟内持续上升 | 温度告警、窗口聚合 |
| `ups_on_battery` | 市电中断，UPS 切电池，电量逐渐下降 | 状态变化告警 |
| `fan_bearing_wear` | 某台服务器风扇振动值缓慢上升 | 趋势检测 |
| `hot_spot` | 单个机柜负载突增 | 热力图 |

### 4.4 数据质量问题（故意制造，用来练习处理）

- 乱序 / 迟到事件（时间戳比当前晚几十秒）→ 练习 **watermark**
- 重复消息 → 练习**去重**
- 缺失字段、`NaN`、物理上不可能的值（如湿度 150%）→ 练习**校验和死信队列（DLQ）**

---

## 5. 数据设计

### 5.1 Kafka Topics

| Topic | Key | 分区数 | 说明 |
|---|---|---|---|
| `dc.telemetry.raw` | `device_id` | 6 | 所有原始读数（同一设备进同一分区，保证顺序） |
| `dc.telemetry.dlq` | `device_id` | 1 | 解析或校验失败的消息，附带错误原因 |

### 5.2 消息格式（v1 使用 JSON）

```json
{
  "event_id": "8f14e45f-ea2c-4a1e-9c1b-2b6f0d1e7a55",
  "schema_version": 1,
  "device_id": "srv-R03-05",
  "device_type": "server",
  "rack_id": "R03",
  "event_ts": "2026-12-20T21:15:03.250Z",
  "metrics": {
    "inlet_temp_c": 23.8,
    "outlet_temp_c": 35.1,
    "cpu_util_pct": 61.2,
    "power_w": 412.5,
    "fan_rpm": 7200,
    "vibration_mm_s": 0.8
  }
}
```

### 5.3 InfluxDB（热数据）

| 表 (measurement) | Tags | Fields | 保留时间 |
|---|---|---|---|
| `telemetry` | device_id, device_type, rack_id | 各项指标 | 7 天 |
| `telemetry_1m` | device_id, device_type, rack_id | avg / max / min | 30 天 |
| `alerts` | device_id, rule | value, threshold, severity | 30 天 |
| `facility` | — | it_power_kw, cooling_power_kw, pue | 30 天 |

> **PUE（电能使用效率）** = 机房总功率 ÷ IT 设备功率，是数据中心最重要的效率指标，越接近 1 越好。

### 5.4 Snowflake（冷数据）

```
DC_PULSE
├── RAW          raw_telemetry (record VARIANT, file_name, loaded_at)   ← Snowpipe 写入
├── STAGING      stg_telemetry                                          ← dbt: 展开 JSON、类型转换、去重
└── MARTS        dim_device                                             ← dbt seed
                 fct_device_metrics_hourly                              ← 每设备每小时统计
                 mart_pue_daily                                         ← 每日 PUE
                 mart_incident_summary                                  ← 告警/故障汇总
```

---

## 6. 目录结构

```
dc-pulse/
├── simulator/                  # ① 传感器模拟器
│   ├── dc_sim/
│   │   ├── devices.py          #   设备建模
│   │   ├── patterns.py         #   日周期 / 漂移 / 噪声
│   │   ├── scenarios.py        #   故障注入
│   │   ├── quality.py          #   制造乱序、重复、坏值
│   │   ├── sinks.py            #   输出到 stdout / 文件 / Kafka
│   │   └── __main__.py         #   命令行入口
│   ├── config/datacenter.yaml
│   └── tests/
├── streaming/                  # ③ Spark 作业
│   ├── jobs/
│   │   ├── hot_path.py         #   → InfluxDB
│   │   └── cold_path.py        #   → Parquet / S3
│   ├── dc_stream/              #   可单元测试的转换函数
│   └── tests/
├── warehouse/                  # ⑤ 数仓
│   ├── snowflake/              #   stage / pipe / 表 DDL（参考用）
│   └── dbt/                    #   dbt 项目
├── dashboards/grafana/         # ④ 数据源 + 看板 JSON（自动加载）
├── infra/                      # Terraform
│   ├── modules/
│   │   ├── network/
│   │   ├── compute/
│   │   └── storage/
│   ├── confluent/
│   ├── snowflake/
│   └── envs/dev/
├── docker/
│   ├── docker-compose.yml      # 本地全套环境
│   └── docker-compose.cloud.yml
├── docs/
│   ├── adr/                    # 架构决策记录
│   └── images/                 # 截图、架构图
├── .github/workflows/ci.yml
├── .env.example
├── Makefile
└── README.md
```

---

## 7. 快速开始（本地）

> 本地版本不需要任何云账号，也不花钱。

**前置条件**：Docker Desktop（建议分配 ≥ 8 GB 内存）、Python 3.12、[uv](https://docs.astral.sh/uv/)

```bash
git clone https://github.com/<your-name>/dc-pulse.git
cd dc-pulse
cp .env.example .env

make up          # 启动 Kafka、InfluxDB、Grafana、Spark
make simulate    # 启动模拟器（默认 53 台设备，每秒 1 条）
make scenario name=crac_failure   # 注入一次空调故障
```

打开 http://localhost:3000 （Grafana，默认账号见 `.env`），可以看到：

- **机房总览**：机柜温度热力图、总功率、实时 PUE
- **设备详情**：单台设备的所有指标曲线
- **管道健康**：每秒消息数、Kafka 消费延迟（lag）、DLQ 数量、端到端延迟

```bash
make test        # 运行全部单元测试
make down        # 停止并清理
```

---

## 8. 部署到云上

```bash
cd infra/envs/dev
terraform init
terraform plan
terraform apply          # 创建 AWS + Confluent + Snowflake 全部资源

# 用完一定要销毁！
terraform destroy
```

Terraform 会创建：

- **AWS**：VPC 与子网、安全组（Grafana 只对你自己的 IP 开放）、EC2（通过 user_data 自动安装 Docker 并启动服务）、S3 桶（数据湖 + Terraform 状态）、IAM 角色、SSM Parameter Store（存放密钥）、S3 事件通知
- **Confluent Cloud**：Environment、Basic 集群、Topics、Service Account、API Key
- **Snowflake**：Warehouse（X-Small，60 秒自动挂起）、Database / Schemas、Role、Storage Integration、Stage、Pipe

> 所有密钥都只存在 `.env`（本地，已被 `.gitignore` 忽略）或 SSM Parameter Store 中，**绝不提交到 Git**。

---

## 9. 开发路线图

> 时间按每周 10–12 小时估算，总共约 8–10 周。
> ⚠️ **Confluent Cloud 和 Snowflake 的免费额度都只有 30 天**，所以前三个阶段全部在本地完成，等代码成熟后再在同一个 30 天窗口里集中上云。

### 阶段 0：准备与设计（2–3 天）
- [ ] 建 GitHub 仓库、目录骨架、uv / ruff / pre-commit
- [ ] 确定设备清单和消息格式（本 README 第 4、5 节）
- [ ] AWS 账号：开启 MFA、创建非 root 的管理员用户、设置 AWS Budgets 预算告警
- [ ] **暂时不要**注册 Confluent 和 Snowflake

**完成标准**：仓库能 clone，README 写清楚要做什么。

### 阶段 1：传感器模拟器（1 周）
- [ ] 用 YAML 描述设备，用 numpy 实现日周期、联动、漂移、噪声
- [ ] 实现 4 种故障场景和 3 类数据质量问题
- [ ] 先输出到 stdout / JSONL 文件，不依赖 Kafka
- [ ] 用 pytest 测试：固定随机种子结果可复现、数值在物理合理范围内
- [ ] 用 Jupyter 画几张图，确认数据"看起来像真的"

**完成标准**：`python -m dc_sim --duration 10m --sink file` 生成的数据画出来能看到日周期和故障。

### 阶段 2：本地端到端 MVP（1 周）
- [ ] `docker-compose.yml`：Kafka（KRaft 模式）、InfluxDB 3 Core、Grafana
- [ ] 模拟器加 Kafka sink（`confluent-kafka` 库）
- [ ] 写一个**临时的** Python consumer 把数据写进 InfluxDB（阶段 3 会被 Spark 替换）
- [ ] Grafana 用 provisioning 自动配置数据源，做第一个看板

**完成标准**：`make up && make simulate` 后 2 分钟内在 Grafana 看到实时曲线。

### 阶段 3：Spark 流处理（2 周）
- [ ] 把 Spark 加进 docker-compose，用 PySpark 读 Kafka
- [ ] 解析 + 校验；失败的消息写入 DLQ topic
- [ ] 基于 `event_id` 去重（`dropDuplicatesWithinWatermark`）
- [ ] 基于事件时间的 1 分钟滚动窗口聚合 + watermark（处理迟到数据）
- [ ] 规则告警：进风温度超阈值、UPS 切电池、振动持续上升
- [ ] 计算机房 PUE
- [ ] 热路径用 `foreachBatch` 写 InfluxDB（触发间隔约 5 秒）
- [ ] 冷路径写 Parquet 到本地目录，按 `dt=/hour=` 分区（触发间隔约 5 分钟，避免小文件）
- [ ] 把转换逻辑抽成纯函数，用本地 SparkSession 写单元测试
- [ ] 删除阶段 2 的临时 consumer

**完成标准**：注入 `crac_failure` 后 Grafana 出现温度上升和告警；坏数据进入 DLQ；重启 Spark 作业后数据不丢不重（checkpoint 生效）。

### 阶段 4：上云 + Terraform（1.5–2 周）
- [ ] 先做 AWS 部分（不受 30 天限制）：S3 远程状态、VPC、安全组、EC2 + user_data、S3 数据湖、IAM、SSM
- [ ] 把本地 compose 部署到 EC2，冷路径改写 `s3a://`
- [ ] 🕐 **注册 Confluent Cloud（30 天倒计时开始）**
- [ ] 用 confluent provider 创建集群、topics、service account、API key
- [ ] 模拟器和 Spark 改连 Confluent（SASL_SSL）
- [ ] 确认 `terraform destroy` 能干净删除所有资源

**完成标准**：`terraform apply` 一条命令起完整环境，`terraform destroy` 一条命令清理干净。

### 阶段 5：Snowflake + dbt（1–1.5 周）
- [ ] 🕐 **注册 Snowflake（紧跟阶段 4，尽量和 Confluent 的窗口重叠）**
- [ ] 用 snowflake provider 创建 warehouse / database / schemas / role
- [ ] 配置 Storage Integration（需要和 AWS IAM 角色互相信任，通常要 apply 两次）
- [ ] 创建 Stage + Pipe（auto_ingest），S3 新文件自动导入 RAW 表
- [ ] dbt：staging → dim / fct → marts，加上 not_null、unique、取值范围等测试
- [ ] 写几条分析 SQL：每日 PUE、最热机柜 Top 5、故障次数统计

**完成标准**：S3 落地的新文件几分钟内出现在 Snowflake；`dbt build` 全部通过。

### 阶段 6：打磨与展示（1 周）
- [ ] Grafana 三个看板 + 告警规则，导出 JSON 入库
- [ ] GitHub Actions：ruff、pytest、`terraform fmt -check` / `validate`、`dbt compile`
- [ ] `docs/adr/` 写 3–5 篇架构决策记录（见第 11 节）
- [ ] 截图、GIF、3 分钟演示视频
- [ ] 记录真实花费和遇到的坑
- [ ] 试用期结束前 `terraform destroy`，保留本地演示模式

**完成标准**：一个陌生人照着 README 能在本地跑起来。

---

## 10. 成本控制

| 服务 | 免费额度（以注册时官网为准） | 注意事项 |
|---|---|---|
| AWS | 新账号 $100 + 最多再赚 $100 抵扣金，Free 计划最长 6 个月 | 设预算告警；不用时 `stop` EC2；不要用 MSK / EMR / NAT Gateway |
| Confluent Cloud | 约 $400 抵扣金，30 天 | 只用 Basic 集群；topic 保留时间设短；用完立刻删 |
| Snowflake | $400 抵扣金，30 天 | 只用 X-Small warehouse，`AUTO_SUSPEND = 60`；不用 AI / 无服务器高级功能 |

**省钱习惯：**
1. 每天结束工作时 `make cloud-stop`（停 EC2、停模拟器）
2. Snowflake 设置 Resource Monitor，额度用到 80% 自动挂起
3. 所有资源打上 `project = dc-pulse` 标签，方便在账单里查
4. 试用到期前一周把关键结果截图、导出

---

## 11. 关键设计决策

| 决策 | 没选的方案 | 理由 |
|---|---|---|
| 用 **Spark** 而不是 Flink | Apache Flink / PyFlink | 第一次做流处理，PySpark 文档和社区资料最多、调试最直观；Flink 作为后续扩展 |
| **先 JSON，后 Avro** | 一开始就用 Avro + Schema Registry | 降低入门难度；Confluent 的 Avro 消息带 5 字节头，PySpark 的 `from_avro` 需要额外处理，放到扩展阶段 |
| 加一层 **S3 数据湖** | Spark 直接写 Snowflake | 解耦：Snowflake 试用到期数据仍在；S3 + Parquet 是业界标准落地层；还能练 Snowpipe |
| **单台 EC2 + Docker Compose** | EKS / EMR / MSK | 学习项目流量很小（约 50 条/秒），托管大数据服务按小时计费很贵 |
| **冷热两个 Spark 查询分开** | 一个查询同时写两处 | 两边的触发间隔不同（5 秒 vs 5 分钟），分开后各自有 checkpoint，互不影响 |
| **加 dbt** | 在 Snowflake 里手写 SQL | 可测试、可版本管理、自动生成文档，是数据岗的必备技能 |

---

## 12. 后续可扩展方向

- 用 Avro + Confluent Schema Registry 做 schema 演进
- 用 Flink SQL（Confluent Cloud 托管）重写一版热路径，对比两者差异
- 简单的异常检测（滚动 z-score / Isolation Forest）替代固定阈值
- Airflow / Dagster 调度 dbt 每小时运行
- 用 Great Expectations 或 Soda 做数据质量监控
- 试用到期后的离线版本：用 DuckDB 直接查询 S3 / 本地 Parquet 替代 Snowflake

---

## License

MIT
