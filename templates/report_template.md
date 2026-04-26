# {{ title }}

**生成时间**: {{ generated_time }}

---

## 检测概览

| 指标 | 数值 |
|------|------|
| 标本总数 | {{ total_specimens }} |
| 问题总数 | {{ total_issues }} |
| 严重问题 | {{ critical_count }} |
| 高风险问题 | {{ high_count }} |
| 中风险问题 | {{ medium_count }} |
| 低风险问题 | {{ low_count }} |

---

{% if issues %}
## 问题列表

共发现 **{{ issues|length }}** 条问题。

| 问题编号 | 标本编号 | 问题类型 | 严重程度 | 检测阶段 | 问题描述 | 来源系统 |
|----------|----------|----------|----------|----------|----------|----------|
{% for issue in issues %}
| `{{ issue.issue_id }}` | `{{ issue.specimen_id }}` | {{ issue.issue_type }} | **{{ issue.severity }}** | {{ issue.phase }} | {{ issue.description }} | {{ issue.source_systems | join(', ') }} |
{% endfor %}

{% else %}
## 检测结果

✅ **未发现问题**

所有标本数据一致性检测通过。

{% endif %}

---

{% if recommendations %}
## 处理建议

{% for rec in recommendations %}
- {{ rec }}
{% endfor %}

{% endif %}

{% if set_summary %}
## 集合运算检测结果

| 指标 | 数值 |
|------|------|
| LIS 标本总数 | {{ set_summary.lis_total }} |
| 生物库标本总数 | {{ set_summary.biobank_total }} |
| 交集标本数（两系统共有） | {{ set_summary.intersection }} |
| LIS 独有标本数 | {{ set_summary.lis_only }} |
| 生物库独有标本数 | **{{ set_summary.biobank_only }}** |

> **说明**：生物库独有标本需核查来源、知情同意和伦理审批情况。

{% endif %}

{% if state_summary %}
## 状态机检测结果

| 指标 | 数值 |
|------|------|
| 检测标本总数 | {{ state_summary.total }} |
| 状态流转有效 | {{ state_summary.valid }} |
| 状态流转异常 | {{ state_summary.invalid }} |
{% if state_summary.critical > 0 %}
| 严重异常 | **{{ state_summary.critical }}** |
{% endif %}
{% if state_summary.high > 0 %}
| 高风险异常 | {{ state_summary.high }} |
{% endif %}

{% endif %}

{% if time_summary %}
## 时间序检测结果

| 指标 | 数值 |
|------|------|
| 检测标本总数 | {{ time_summary.total }} |
| 时间序正常 | {{ time_summary.valid }} |
| 时间序异常 | {{ time_summary.invalid }} |
{% if time_summary.critical > 0 %}
| 严重异常 | **{{ time_summary.critical }}** |
{% endif %}
{% if time_summary.high > 0 %}
| 高风险异常 | {{ time_summary.high }} |
{% endif %}

> **说明**：时间序异常包括入库早于采集、出库早于入库、销毁早于采集等情况。

{% endif %}

---

*科研生物库标本跨系统溯源对账工具*

*生成时间: {{ generated_time }}*