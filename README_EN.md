# Specimen Cross-System Traceability and Reconciliation Tool for Research Biobanks

## Project Overview

The Specimen Cross-System Traceability and Reconciliation Tool is a professional tool for automatically cross-validating the consistency status of the same specimen ID across LIS (Laboratory Information System), Biobank Management System (storage records), and Research Project Management System (associated projects).

This tool can detect compliance risks such as "laboratory specimens privately transferred to research biobank" or "research specimen source mismatched with LIS records", generate visualized discrepancy reports, and assist in research compliance audits.

**Core Feature**: Based on rule engine and set operations, no LLM dependency, results are interpretable and traceable.

## Features

- **Multi-System Data Collection**: Supports collecting specimen data from LIS, Biobank Management System, and Research Project Management System
- **Specimen Code Alignment**: Automatically handles encoding differences between systems, enabling intelligent specimen ID matching
- **Consistency Detection Rules**:
  - Existence Detection: Discover cross-system specimen absence or anomalous presence
  - Status Detection: Discover specimen status contradictions (e.g., destroyed specimens still in research biobank)
  - Temporal Sequence Detection: Discover time paradoxes (e.g., storage time earlier than sampling time)
- **Visualized Discrepancy Reports**: Generate discrepancy reports in HTML/Markdown/Excel formats with chart visualization
- **Risk Classification**: Classify issues by severity level (High Risk / Medium Risk / Low Risk)

## Installation

### Requirements

- Python 3.9+
- pip or uv package manager

### Installation Steps

```bash
# Clone repository
git clone https://github.com/yourusername/specimen-trace-tool.git
cd specimen-trace-tool

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

## Usage Examples

### Quick Start

Experience the complete workflow with sample data:

```bash
# One-click complete workflow (collect → analyze → report)
python run.py run --config config/config.example.yaml --report-format html
```

### Step-by-Step Execution

#### 1. Configure Data Sources

Copy the example configuration file and modify:

```bash
cp config/config.example.yaml config/config.yaml
```

Edit `config.yaml` to configure data source connection information for LIS, Biobank, and Research Project Management System.

#### 2. Collect Data

```bash
# Collect data from all systems
python run.py collect --config config/config.example.yaml

# Collect only LIS data
python run.py collect --config config/config.example.yaml --system lis

# Collect multiple systems in parallel
python run.py collect --config config/config.example.yaml --parallel
```

**Output Example:**

```
Starting data collection...
Config file: config/config.example.yaml
Output directory: data/collected

[Collecting] LIS System... ✓ 16 specimens
[Collecting] Biobank System... ✓ 16 specimens
[Collecting] Project System... ✓ 7 projects

Collection complete!
- Total specimens: 32
- LIS specimens: 16
- Biobank specimens: 16
- Research projects: 7
- Duration: 0.15 seconds
```

#### 3. Execute Consistency Analysis

```bash
python run.py analyze --input data/collected --output data/reports
```

**Output Example:**

```
Starting consistency detection analysis...
Input data: data/collected
Output directory: data/reports

Total specimens detected: 31

Issue statistics:
  Critical issues: 3
  High risk: 31
  Medium risk: 21
  Total: 55

Set operation detection:
  LIS-only specimens: 16
  Biobank-only specimens: 15
  Intersection specimens: 0

State machine detection:
  Valid transitions: 32
  Invalid transitions: 16

Temporal sequence detection:
  Valid: 29
  Anomalous: 3

Analysis results saved: data/reports/analysis_result.json
```

#### 4. Generate Reports

```bash
# Generate HTML report (with visualization charts)
python run.py report --input data/reports/analysis_result.json --format html

# Generate Markdown report
python run.py report --input data/reports/analysis_result.json --format markdown

# Generate Excel report
python run.py report --input data/reports/analysis_result.json --format excel
```

**Generated Report Files:**

```
data/reports/
├── report.html          # HTML discrepancy report (54KB)
├── severity_bar_chart.png    # Issue severity bar chart
├── severity_pie_chart.png    # Issue severity pie chart
└── summary_dashboard.png     # Summary dashboard
```

#### 5. Export Results

```bash
# Export to CSV format
python run.py export --input data/reports/analysis_result.json --format csv

# Export to Excel format (with summary)
python run.py export --input data/reports/analysis_result.json --format excel --include-summary
```

### Detection Results Example

When running with sample data, the tool detects the following issues:

| Issue Type | Count | Risk Level | Description |
|------------|-------|------------|-------------|
| Destroyed specimen still in research biobank | 2 | Critical | LIS marked as destroyed, but biobank still has storage record |
| Specimen with unknown source | 2 | High | Biobank specimen has no corresponding record in LIS |
| Missing informed consent | 2 | High | Research specimen has no informed consent record |
| Time paradox | 3 | High | Storage time earlier than collection time, etc. |
| Project-associated specimen not found | 2 | Medium | Specimen associated with research project does not exist in system |

### Command Line Help

```bash
# View version
python run.py --version

# View help
python run.py --help
python run.py collect --help
python run.py analyze --help
python run.py report --help
python run.py export --help
```

## Sample Data

The project includes sample data files for demonstration and testing:

- `data/sample_lis_data.csv` - 16 LIS specimen records (including 4 anomalous specimens)
- `data/sample_biobank_data.csv` - 16 Biobank specimen records (including 6 anomalous specimens)
- `data/sample_project_data.csv` - 7 Research project records (including 2 anomalous projects)

### Anomalous Specimen Description

The sample data contains the following anomalies for testing detection rules:

| Specimen ID | Anomaly Type | Description |
|-------------|--------------|-------------|
| LIS-009, LIS-010 | Destroyed but in biobank | LIS marked as destroyed, but biobank has storage record |
| BIO-007, BIO-008 | Unknown source | Biobank specimen has no corresponding record in LIS |
| BIO-009, BIO-010 | Missing informed consent | Research specimen has no informed consent record |
| BIO-011 | Time paradox | Storage time earlier than collection time |
| BIO-012 | Time logic error | Retrieval time earlier than storage time |
| LIS-013 | Time anomaly | Test time earlier than collection time |
| LIS-014 | Future time | Collection time is a future date |
| PRJ-003, PRJ-007 | Associated specimen not found | Specimen associated with project does not exist in system |

## Technical Architecture

```
specimen-trace-tool/
├── src/
│   ├── models/          # Data model definitions
│   │   ├── specimen.py  # Specimen model (LIS/Biobank)
│   │   ├── project.py   # Research project model
│   │   ├── config.py    # Configuration model
│   │   └── result.py    # Detection result model
│   ├── collectors/      # Data collection modules
│   │   ├── lis_collector.py      # LIS collector
│   │   ├── biobank_collector.py  # Biobank collector
│   │   ├── project_collector.py  # Project collector
│   │   └── coordinator.py        # Collection coordinator
│   ├── processors/      # Data processing modules
│   │   ├── cleaner.py   # Data cleaning
│   │   └── aligner.py   # Code alignment
│   ├── rules/           # Detection rule definitions
│   │   ├── existence_rules.py  # Existence rules
│   │   ├── status_rules.py     # Status rules
│   │   └── time_rules.py       # Time rules
│   ├── engine/          # Rule engine
│   │   ├── rule_engine.py       # Rule engine core
│   │   ├── set_detector.py      # Set operation detector
│   │   ├── state_detector.py    # State machine detector
│   │   ├── time_detector.py     # Temporal sequence detector
│   │   └── consistency_engine.py # Consistency detection engine
│   ├── reporters/       # Report generation modules
│   │   ├── report_generator.py  # Report generator
│   │   ├── visualizer.py        # Visualization generator
│   │   └── exporter.py          # Report exporter
│   ├── cli/             # Command line interface
│   │   ├── main.py      # CLI main entry
│   │   └── commands/    # Subcommand implementations
│   ├── config/          # Configuration management
│   ├── workflow/        # Workflow pipeline
│   └── utils/           # Utility functions
├── tests/               # Test files (1167 test cases)
├── data/                # Data directory
├── config/              # Configuration files
├── templates/           # Report templates
└── docs/                # Documentation
```

### Core Modules

- **Data Collection Layer**: Supports database, API, and file data sources
- **Data Processing Layer**: Data cleaning, code alignment, format standardization
- **Rule Engine Layer**: Set operation detector, state machine detector, temporal sequence detector
- **Report Generation Layer**: Multi-format report generation, visualization charts

### Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Data Collection Phase                           │
├─────────────────┬─────────────────┬─────────────────┐
│   LIS System    │   Biobank System│   Project Mgmt  │
│  (Lab Records)  │  (Storage Recs) │  (Assoc. Proj)  │
└────────┬────────┴────────┬────────┴────────┬────────┘
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      Data Cleaning & Alignment               │
│  - Specimen ID standardization (trim spaces, unify case,    │
│    handle prefixes)                                         │
│  - Status standardization (Chinese-English mapping)         │
│  - Code alignment (fuzzy matching, rule matching)           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Consistency Detection Engine            │
├─────────────────┬─────────────────┬─────────────────┐
│  Set Operation  │  State Machine  │  Temporal Seq   │
│  Detection      │  Detection      │  Detection      │
│  - Intersection │  - Transition   │  - Time paradox │
│  - Unknown src  │  - Status conf. │  - Interval anom│
└────────┬────────┴────────┬────────┴────────┬────────┘
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      Report Generation                       │
│  - HTML/Markdown/Excel reports                              │
│  - Visualization charts (bar, pie, dashboard)               │
│  - Issue classification (Critical/High/Medium/Low)          │
└─────────────────────────────────────────────────────────────┘
```

## Detection Rules Description

### Existence Rules

| Rule | Description | Risk Level |
|------|-------------|------------|
| LIS specimen exists in biobank | Laboratory specimen transferred to research biobank | High |
| Biobank specimen not found in LIS | Research specimen source unknown | High |
| Research project associated specimen missing | Project data incomplete | Medium |

### Status Rules

| Rule | Description | Risk Level |
|------|-------------|------------|
| LIS destroyed but biobank still has record | Specimen status contradiction | High |
| Biobank status contradicts LIS status | Cross-system status inconsistency | Medium |

### Temporal Sequence Rules

| Rule | Description | Risk Level |
|------|-------------|------------|
| Research storage earlier than LIS sampling | Time paradox | High |
| Biobank retrieval earlier than storage | Time logic error | High |

## Documentation

- [User Guide](docs/user_guide.md) - Installation, configuration, and usage details
- [Configuration Reference](docs/configuration.md) - Configuration file structure and parameters
- [Detection Rules Reference](docs/rules_reference.md) - Rule definitions and descriptions

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
