# 护理排班公平性量化器

## 项目简介

**护理排班公平性量化器 (Nurse-Scheduling-Fairness-Scorer)** 是一款用于量化评估护理排班公平性的 CLI 工具。

### 核心功能

- **苦值指数计算**：基于夜班次数、节假日班次、连班情况等因子，计算每位护士的苦值指数（0-100分）
- **基尼系数分析**：计算科室护士间苦值分配的公平度（0=完全公平，1=完全不公平）
- **HTML 公平性报告**：生成可视化 HTML 报告，包含苦值分布直方图、科室基尼系数仪表盘、苦值排名表
- **CLI 摘要输出**：在终端输出彩色摘要，支持快速查看 Top/Bottom N
- **调拨建议生成**：基于贪心算法生成排班调拨建议

### 适用场景

- 护士长量化评估本科室排班公平性
- 护理部进行科室间排班公平性横向对比
- 等级评审、飞行检查材料准备中的排班合规性自查

## 技术栈

- Python 3.10+
- pandas + openpyxl（数据处理）
- Jinja2（HTML 报告模板）
- rich（终端彩色输出）
- CLI（argparse）

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 生成示例数据

```bash
python data/generate_sample.py --seed 42
```

### 2. 运行分析

```bash
# 生成 HTML 报告
python -m src --input data/sample_scheduling_2025.csv --output data/output/ --format html

# 快速查看 Top 5 苦值最高护士
python -m src --input data/sample_scheduling_2025.csv --top 5

# 导出 CSV 结果
python -m src --input data/sample_scheduling_2025.csv --export csv
```

### 3. 解读报告

#### 苦值指数解读
- **0-30 分**：轻负型，排班相对轻松
- **31-60 分**：正常型，符合科室平均水平
- **61-80 分**：偏重型，夜班/节假日承担较多
- **81-100 分**：过重型，建议优先调整排班

#### 基尼系数解读
| 范围 | 公平性评级 | 说明 |
|------|-----------|------|
| < 0.2 | 优秀 | 科室排班分配非常均衡 |
| 0.2-0.3 | 正常 | 存在一定差异，但可接受 |
| 0.3-0.4 | 偏不公平 | 部分护士承担明显偏多，建议调拨 |
| > 0.4 | 严重不公平 | 需要系统性调整排班方案 |

#### HTML 报告各模块说明
- **苦值分布直方图**：展示全体护士苦值分布，峰值偏右表示整体偏重
- **基尼系数仪表盘**：用仪表盘形式直观显示公平度
- **苦值 Top10/Bottom10 排名表**：列出需要重点关注和可以多加分配的护士

### CLI 示例

```
$ python -m src --input data/sample_scheduling_2025.csv --top 5

╔══════════════════════════════════════════════════════════╗
║           苦值最高 TOP 5                                  ║
╠══════╦══════════╦════════╦════════╦════════╦════════════╣
║ 排名 ║   姓名   ║ 夜班数 ║ 节假日 ║ 连班数 ║   苦值指数 ║
╠══════╬══════════╬════════╬════════╬════════╬════════════╣
║  1   ║ 张三     ║   45   ║   12   ║   8    ║    87.3    ║
║  2   ║ 李四     ║   42   ║   10   ║   6    ║    81.5    ║
...
╚══════╩══════════╩════════╩════════╩════════╩════════════╝
```

## 输入数据格式

支持 CSV/Excel，需包含以下列：

| 列名 | 说明 |
|------|------|
| 工号 | 护士工号 |
| 姓名 | 护士姓名 |
| 日期 | 排班日期（YYYY-MM-DD） |
| 班次 | 日班/夜班/休息/节假日班等 |

## 项目结构

```
nurse-scheduling-fairness/
├── .gitignore
├── README.md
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

## 常见问题

### Q1: 数据格式不对怎么办？

**报错示例**：
```
ValueError: 缺少必填列：工号
```

**解决方法**：
1. 检查 CSV/Excel 文件是否包含所有必填列：工号、姓名、日期、班次
2. 列名可以不完全匹配，系统会自动识别相似列名（如「护士工号」=「工号」）
3. 日期格式支持：YYYY-MM-DD、YYYY/MM/DD、YYYYMMDD
4. 如有特殊列名，可在 `config/default.yaml` 中配置列名映射

### Q2: 如何处理多Excel表？

```bash
# 多个文件合并分析
python -m src --input data/dept1.xlsx --input data/dept2.xlsx --output report/
```

### Q3: 苦值分数和实际感觉不符？

苦值权重可在 `config/default.yaml` 中调整：
```yaml
burden_weights:
  night_shift: 3      # 夜班权重，默认3
  holiday_shift: 2    # 节假日班次权重，默认2
  consecutive_shifts: 1.5  # 连班惩罚系数，默认1.5
  leave_deduction: 0.5    # 请假扣除系数，默认0.5
```

### Q4: 如何生成多年数据对比报告？

```bash
# 先生成多年数据
python data/generate_sample.py --seed 42 --year 2024
python data/generate_sample.py --seed 43 --year 2025

# 运行时会自动识别多年数据并生成趋势分析
python -m src --input data/*.csv --output report/
```

### Q5: HTML 报告无法打开？

确保使用现代浏览器（Chrome、Edge、Firefox、Safari）打开。报告为纯静态 HTML，无需网络连接。

## 许可证

MIT License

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
