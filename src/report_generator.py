"""
HTML 报告生成模块

使用 Jinja2 模板生成排班公平性 HTML 报告，包含：
- 苦值分布直方图
- 科室基尼系数仪表盘
- Top10/Bottom10 排名表
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

try:
    from .analyzer import AnalysisResult, DepartmentAnalysis, FairnessAnalyzer, BurdenScore
except ImportError:
    from analyzer import AnalysisResult, DepartmentAnalysis, FairnessAnalyzer, BurdenScore


def _compute_burden_histogram(burden_scores: List[BurdenScore], bins: int = 10) -> tuple:
    """
    计算苦值分布直方图数据

    Args:
        burden_scores: 苦值列表
        bins: 分箱数量

    Returns:
        (labels, values): 标签列表和计数值列表
    """
    if not burden_scores:
        return [], []

    # 提取苦值分数
    scores = [b.normalized_score for b in burden_scores]
    min_score = min(scores)
    max_score = max(scores)

    # 创建分箱
    if min_score == max_score:
        # 所有值相同，只有一个箱子
        labels = [f"{min_score:.0f}"]
        values = [len(scores)]
        return labels, values

    # 计算箱子边界
    bin_width = (max_score - min_score) / bins
    bin_edges = [min_score + i * bin_width for i in range(bins + 1)]
    bin_counts = [0] * bins

    # 分配每个分数到箱子
    for score in scores:
        # 最后一个箱子包含最大值
        if score == max_score:
            bin_idx = bins - 1
        else:
            bin_idx = int((score - min_score) / bin_width)
            bin_idx = min(bin_idx, bins - 1)
        bin_counts[bin_idx] += 1

    # 生成标签（区间）
    labels = []
    for i in range(bins):
        labels.append(f"{bin_edges[i]:.0f}-{bin_edges[i+1]:.0f}")

    return labels, bin_counts


def _get_top_bottom_nurses(
    all_burden_scores: List[BurdenScore],
    top_n: int = 10,
    bottom_n: int = 10
) -> tuple:
    """
    获取苦值最高和最低的护士列表

    Args:
        all_burden_scores: 所有护士的苦值
        top_n: Top N 数量
        bottom_n: Bottom N 数量

    Returns:
        (top_nurses, bottom_nurses)
    """
    # 按苦值降序排序
    sorted_scores = sorted(all_burden_scores, key=lambda x: x.normalized_score, reverse=True)

    top_nurses = sorted_scores[:top_n]

    # Bottom N 从低到高排序
    bottom_sorted = sorted(sorted_scores[-bottom_n:] if len(sorted_scores) >= bottom_n else sorted_scores,
                          key=lambda x: x.normalized_score)
    bottom_nurses = bottom_sorted

    return top_nurses, bottom_nurses


def generate_html_report(
    analysis_result: AnalysisResult,
    output_path: str,
    template_path: Optional[str] = None
) -> str:
    """
    生成 HTML 公平性报告

    Args:
        analysis_result: 分析结果
        output_path: 输出文件路径
        template_path: 模板路径，默认为项目templates目录

    Returns:
        生成的报告文件路径
    """
    # 确定模板目录
    if template_path is None:
        # 默认为项目根目录下的 templates 目录
        template_dir = Path(__file__).parent.parent / "templates"
    else:
        template_dir = Path(template_path)

    # 创建 Jinja2 环境
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape(['html', 'xml'])
    )

    # 加载模板
    template = env.get_template("report.html")

    # 准备直方图数据
    burden_labels, burden_values = _compute_burden_histogram(analysis_result.all_burden_scores)

    # 获取 Top/Bottom 排名
    top_nurses, bottom_nurses = _get_top_bottom_nurses(analysis_result.all_burden_scores, 10, 10)

    # 计算平均苦值
    if analysis_result.all_burden_scores:
        avg_burden = sum(b.normalized_score for b in analysis_result.all_burden_scores) / len(analysis_result.all_burden_scores)
    else:
        avg_burden = 0.0

    # 准备月度趋势数据
    monthly_trends = analysis_result.monthly_trends
    trend_months = [t.month_label for t in monthly_trends]
    trend_avg_burdens = [t.average_burden for t in monthly_trends]
    trend_fairness_scores = [t.fairness_score for t in monthly_trends]
    trend_ginis = [t.gini_coefficient for t in monthly_trends]

    # 准备模板上下文
    context = {
        # 基本信息
        "generate_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_nurses": analysis_result.total_nurses,
        "total_records": analysis_result.total_records,
        "departments": analysis_result.departments,
        "overall_gini": analysis_result.overall_gini,
        "overall_fairness_score": analysis_result.overall_fairness_score,
        "average_burden": avg_burden,

        # 苦值分布
        "burden_labels": burden_labels,
        "burden_values": burden_values,

        # Top/Bottom 排名
        "top_burden_nurses": top_nurses,
        "bottom_burden_nurses": bottom_nurses,
        "top_n": len(top_nurses),
        "bottom_n": len(bottom_nurses),

        # 科室分析
        "department_analyses": analysis_result.department_analyses,

        # 月度趋势
        "monthly_trends": monthly_trends,
        "trend_months": trend_months,
        "trend_avg_burdens": trend_avg_burdens,
        "trend_fairness_scores": trend_fairness_scores,
        "trend_ginis": trend_ginis,
        "has_trend_data": len(monthly_trends) > 1,
    }

    # 渲染模板
    html_content = template.render(**context)

    # 写入文件
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)

    return str(output_file)


def generate_department_report(
    dept_analysis: DepartmentAnalysis,
    output_path: str,
    template_path: Optional[str] = None
) -> str:
    """
    生成单个科室的 HTML 报告

    Args:
        dept_analysis: 科室分析结果
        output_path: 输出文件路径
        template_path: 模板路径

    Returns:
        生成的报告文件路径
    """
    # 确定模板目录
    if template_path is None:
        template_dir = Path(__file__).parent.parent / "templates"
    else:
        template_dir = Path(template_path)

    # 创建 Jinja2 环境
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape(['html', 'xml'])
    )

    # 加载模板
    template = env.get_template("report.html")

    # 准备直方图数据
    burden_labels, burden_values = _compute_burden_histogram(dept_analysis.burden_scores)

    # Top/Bottom
    sorted_scores = sorted(dept_analysis.burden_scores, key=lambda x: x.normalized_score, reverse=True)
    top_nurses = sorted_scores[:10]
    bottom_nurses = sorted(sorted_scores[-10:] if len(sorted_scores) >= 10 else sorted_scores,
                          key=lambda x: x.normalized_score)

    # 准备上下文
    context = {
        "generate_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_nurses": dept_analysis.total_nurses,
        "total_records": 0,  # 单科室报告不提供总记录数
        "departments": [dept_analysis.department],
        "overall_gini": dept_analysis.gini_coefficient,
        "overall_fairness_score": dept_analysis.fairness_score,
        "average_burden": dept_analysis.average_burden,
        "burden_labels": burden_labels,
        "burden_values": burden_values,
        "top_burden_nurses": top_nurses,
        "bottom_burden_nurses": bottom_nurses,
        "top_n": len(top_nurses),
        "bottom_n": len(bottom_nurses),
        "department_analyses": [dept_analysis],
    }

    # 渲染
    html_content = template.render(**context)

    # 写入
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)

    return str(output_file)


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.insert(0, str(Path(__file__).parent))

    # 使用示例
    from analyzer import FairnessAnalyzer

    # 生成示例数据测试
    print("HTML 报告生成模块测试")
    print("请通过 CLI 或主程序调用 generate_html_report() 函数")
