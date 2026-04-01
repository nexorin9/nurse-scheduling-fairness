# Nurse Scheduling Fairness Quantifier

## Project Overview

**Nurse Scheduling Fairness Quantifier (Nurse-Scheduling-Fairness-Scorer)** is a CLI tool for quantifying and evaluating the fairness of nursing schedules.

### Core Features

- **Burden Index Calculation**: Calculates a burden index (0-100) for each nurse based on night shifts, holiday shifts, consecutive shifts, and other factors
- **Gini Coefficient Analysis**: Calculates the fairness of burden distribution among nurses in a department (0 = perfectly fair, 1 = perfectly unfair)
- **HTML Fairness Report**: Generates a visual HTML report with burden distribution histogram, department Gini coefficient dashboard, and burden ranking table
- **CLI Summary Output**: Colorful terminal output for quickly viewing Top/Bottom N
- **Shift Transfer Suggestions**: Generates scheduling transfer suggestions based on a greedy algorithm

### Use Cases

- Head nurses quantitatively evaluating scheduling fairness in their department
- Nursing departments conducting horizontal comparisons of scheduling fairness across departments
- Self-inspection of scheduling compliance during grade reviews and unannounced inspections

## Tech Stack

- Python 3.10+
- pandas + openpyxl (data processing)
- Jinja2 (HTML report templates)
- rich (terminal colorful output)
- CLI (argparse)

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### 1. Generate Sample Data

```bash
python data/generate_sample.py --seed 42
```

### 2. Run Analysis

```bash
# Generate HTML report
python -m src --input data/sample_scheduling_2025.csv --output data/output/ --format html

# Quickly view Top 5 highest burden nurses
python -m src --input data/sample_scheduling_2025.csv --top 5

# Export CSV results
python -m src --input data/sample_scheduling_2025.csv --export csv
```

### 3. Understanding the Report

#### Burden Index Interpretation
- **0-30**: Light burden - relatively relaxed schedule
- **31-60**: Normal - at department average level
- **61-80**: Heavy - more night shifts/holidays than average
- **81-100**: Overloaded - schedule adjustment recommended as priority

#### Gini Coefficient Interpretation
| Range | Fairness Rating | Description |
|-------|-----------------|-------------|
| < 0.2 | Excellent | Schedule distribution is very balanced |
| 0.2-0.3 | Normal | Some differences exist, but acceptable |
| 0.3-0.4 | Unfair | Some nurses bear significantly more, transfer recommended |
| > 0.4 | Severely Unfair | Systematic schedule adjustment needed |

#### HTML Report Modules
- **Burden Distribution Histogram**: Shows the burden distribution of all nurses; a right-skewed peak indicates overall heaviness
- **Gini Coefficient Dashboard**: Uses a dashboard format to visually display fairness
- **Top10/Bottom10 Burden Ranking**: Lists nurses requiring priority attention and those who can take on more

### CLI Example

```
$ python -m src --input data/sample_scheduling_2025.csv --top 5

╔══════════════════════════════════════════════════════════╗
║           TOP 5 Highest Burden                             ║
╠══════╦══════════╦════════╦════════╦════════╦════════════╣
║ Rank ║   Name   ║NightCnt║ Holiday║ConsCnt ║ Burden Index║
╠══════╬══════════╬════════╬════════╬════════╬════════════╣
║  1   ║ Zhang San ║   45   ║   12   ║   8    ║    87.3    ║
║  2   ║ Li Si     ║   42   ║   10   ║   6    ║    81.5    ║
...
╚══════╩══════════╩════════╩════════╩════════╩════════════╝
```

## Input Data Format

Supports CSV/Excel with the following columns:

| Column | Description |
|--------|-------------|
| 工号 | Nurse ID |
| 姓名 | Nurse Name |
| 日期 | Schedule Date (YYYY-MM-DD) |
| 班次 | Shift type: day/night/off/holiday shift, etc. |

## Project Structure

```
nurse-scheduling-fairness/
├── .gitignore
├── README.md
├── README_EN.md
├── buymeacoffee.png
├── requirements.txt
├── data/
│   ├── generate_sample.py
│   └── sample_scheduling_2025.csv
├── src/
│   ├── __main__.py
│   ├── burden_index.py
│   ├── gini.py
│   ├── data_loader.py
│   ├── analyzer.py
│   ├── reporter.py
│   ├── report_generator.py
│   └── shift_transfer.py
├── templates/
│   └── report.html
├── config/
│   └── default.yaml
└── tests/
    ├── test_burden_index.py
    ├── test_gini.py
    ├── test_data_loader.py
    ├── test_analyzer.py
    └── test_report_generator.py
```

## FAQ

### Q1: What if the data format is incorrect?

**Error Example**:
```
ValueError: Missing required column: 工号
```

**Solution**:
1. Check if the CSV/Excel file contains all required columns: 工号, 姓名, 日期, 班次
2. Column names don't need to match exactly - the system automatically identifies similar names (e.g., "护士工号" = "工号")
3. Supported date formats: YYYY-MM-DD, YYYY/MM/DD, YYYYMMDD
4. For special column names, configure column mapping in `config/default.yaml`

### Q2: How to handle multiple Excel files?

```bash
# Merge and analyze multiple files
python -m src --input data/dept1.xlsx --input data/dept2.xlsx --output report/
```

### Q3: The burden score doesn't match actual feeling?

Burden weights can be adjusted in `config/default.yaml`:
```yaml
burden_weights:
  night_shift: 3      # Night shift weight, default 3
  holiday_shift: 2    # Holiday shift weight, default 2
  consecutive_shifts: 1.5  # Consecutive shift penalty factor, default 1.5
  leave_deduction: 0.5    # Leave deduction factor, default 0.5
```

### Q4: How to generate multi-year comparison reports?

```bash
# Generate multi-year data first
python data/generate_sample.py --seed 42 --year 2024
python data/generate_sample.py --seed 43 --year 2025

# The tool automatically recognizes multi-year data and generates trend analysis
python -m src --input data/*.csv --output report/
```

### Q5: HTML report won't open?

Use a modern browser (Chrome, Edge, Firefox, Safari). The report is pure static HTML and requires no internet connection.

## License

MIT License
