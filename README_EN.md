# Order-Billing-Nursing Three-Way Timeline Alignment Audit Tool

## Project Overview

This tool aligns HIS (Hospital Information System) order execution tables, nursing records tables, and billing records tables by patient ID and timestamp. It uses a rule engine to detect suspicious breakpoints such as "billing before order," "abnormal execution intervals," and "execution without billing," outputting an HTML patient timeline (with suspicious nodes highlighted) and a CSV list of suspicious points.

Suitable for use by medical insurance offices, audit departments, and information technology departments.

## Features

- Three-way timeline alignment: Aligns orders, nursing records, and billing records by patient ID and timestamp
- Suspicious breakpoint detection:
  - Billing before order (BillingBeforeOrder)
  - Delayed execution (DelayedExecution)
  - Execution without billing (UnbilledExecution)
  - Billing without execution (UnrecordedBilling)
- HTML visualization report: Patient timeline with suspicious nodes highlighted
- CSV export: List of suspicious points for further analysis
- Supports custom column name mapping, compatible with HIS systems from different vendors

## Tech Stack

- Python (data processing + rule engine)
- HTML/CSS/JS visualization (offline-capable, no external dependencies)
- pandas, click, jinja2

## Directory Structure

```
order-billing-nursing-timeline-auditor/
├── .gitignore
├── README.md
├── buymeacoffee.png
├── requirements.txt
├── data/
│   └── generator.py          # Synthetic data generator
├── templates/
│   └── audit_report.html     # HTML report template
└── src/
    ├── __init__.py
    ├── __main__.py
    ├── models/
    │   ├── __init__.py
    │   ├── schemas.py        # Data model definitions
    │   ├── loader.py         # CSV loader
    │   └── merger.py         # Timeline merger
    ├── engine/
    │   ├── __init__.py
    │   ├── rules.py          # Suspicious type detection rules
    │   └── detector.py       # Audit engine
    ├── cli/
    │   ├── __init__.py
    │   └── main.py           # CLI main command
    └── visualizer/
        ├── __init__.py
        └── html_generator.py # HTML report generator
```

## Usage

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Generate Sample Data

```bash
python -m src generate-sample
```

### Run Audit

```bash
python -m src audit \
  --orders data/sample_his_orders.csv \
  --nursing data/sample_nursing_records.csv \
  --billing data/sample_billing_records.csv \
  --output audit_report.html
```

### Data Format Requirements

**HIS Orders Table (CSV)**
- order_id, patient_id, order_time, exec_time, order_type, item_name

**Nursing Records Table (CSV)**
- record_id, patient_id, record_time, action, nurse_id, notes

**Billing Records Table (CSV)**
- bill_id, patient_id, bill_time, amount, item_type, order_id_ref

## Output Description

- HTML report: Patient timeline visualization with suspicious nodes highlighted
- CSV report (optional): List of suspicious points
- Console summary: Total patients, total anomalies, count by anomaly type
