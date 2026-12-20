# ADR 0001：流处理选用 Spark Structured Streaming，而不是 Flink

- 状态：已采纳
- 日期：2026-12-20

## 背景
项目需要一个流处理引擎，完成清洗、去重、窗口聚合和规则告警。候选是 Apache Flink 和 Spark Structured Streaming。

## 决策
使用 PySpark（Structured Streaming）。

## 理由
- 作者第一次做流处理，PySpark 用 Python 写，调试最直接。
- 文档、教程和社区资料更多。
- 批处理和流处理使用同一套 DataFrame API，冷热两条路径可以共用转换逻辑。

## 代价
- Spark 是微批处理，延迟在秒级，不是毫秒级。对机房监控足够。
- 不练习 Flink；列入后续扩展方向。
