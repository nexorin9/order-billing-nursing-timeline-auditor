# 医嘱-计费-护理三向时间线对齐审计工具

## 项目简介

医嘱-计费-护理三向时间线对齐审计工具 — 读取 HIS 医嘱执行表、护理记录表、计费记录表三张 CSV，按患者 ID+时间戳对齐，用规则引擎检测「计费在医嘱前」「执行间隔异常」「执行无计费」等可疑断点，输出 HTML 患者时间轴（可疑节点高亮）和 CSV 可疑点清单。

适合医保办、审计科、信息科使用。

## 功能特性

- 三向时间线对齐：将医嘱、护理记录、计费记录按患者 ID 和时间戳对齐
- 可疑断点检测：
  - 计费在医嘱前（BillingBeforeOrder）
  - 执行间隔异常（DelayedExecution）
  - 有执行无计费（UnbilledExecution）
  - 有计费无执行（UnrecordedBilling）
- HTML 可视化报告：患者时间轴，可疑节点高亮显示
- CSV 导出：可疑点清单，方便进一步分析
- 支持自定义列名映射，兼容不同厂商 HIS 系统

## 技术栈

- Python（数据处理 + 规则引擎）
- HTML/CSS/JS 可视化（离线可用，无外部依赖）
- pandas、click、jinja2

## 目录结构

```
order-billing-nursing-timeline-auditor/
├── .gitignore
├── README.md
├── buymeacoffee.png
├── requirements.txt
├── data/
│   └── generator.py          # 合成数据生成器
├── templates/
│   └── audit_report.html     # HTML 报告模板
└── src/
    ├── __init__.py
    ├── __main__.py
    ├── models/
    │   ├── __init__.py
    │   ├── schemas.py        # 数据模型定义
    │   ├── loader.py         # CSV 加载器
    │   └── merger.py         # 时间线合并器
    ├── engine/
    │   ├── __init__.py
    │   ├── rules.py          # 可疑类型检测规则
    │   └── detector.py       # 审计引擎
    ├── cli/
    │   ├── __init__.py
    │   └── main.py           # CLI 主命令
    └── visualizer/
        ├── __init__.py
        └── html_generator.py # HTML 报告生成器
```

## 使用方法

### 安装依赖

```bash
pip install -r requirements.txt
```

### 生成示例数据

```bash
python -m src generate-sample
```

### 执行审计

```bash
python -m src audit \
  --orders data/sample_his_orders.csv \
  --nursing data/sample_nursing_records.csv \
  --billing data/sample_billing_records.csv \
  --output audit_report.html
```

### 数据格式要求

**HIS 医嘱表 (CSV)**
- order_id, patient_id, order_time, exec_time, order_type, item_name

**护理记录表 (CSV)**
- record_id, patient_id, record_time, action, nurse_id, notes

**计费记录表 (CSV)**
- bill_id, patient_id, bill_time, amount, item_type, order_id_ref

## 输出说明

- HTML 报告：患者时间轴可视化，可疑节点高亮
- CSV 报告（可选）：可疑点清单
- 控制台摘要：总患者数、异常总数、各类型异常计数

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |