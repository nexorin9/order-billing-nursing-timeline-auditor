"""CLI 主命令入口"""
import click
import sys
from datetime import datetime
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.models.loader import load_his_orders, load_nursing_records, load_billing_records
from src.models.merger import merge_by_patient
from src.engine.detector import AuditEngine, AuditEngineConfig
from src.visualizer import HtmlReportGenerator
from data.generator import generate_all_samples


@click.group()
@click.version_option(version='1.0.0')
def cli():
    """医嘱-计费-护理三向时间线对齐审计工具

    用于检测HIS医嘱、护理记录和计费记录之间的时间线异常。
    适合医保办、审计科、信息科使用。
    """
    pass


def find_csv_files(input_dir: str) -> dict:
    """在目录中查找匹配的 CSV 文件

    Returns:
        dict with keys: 'orders', 'nursing', 'billing'
    """
    input_path = Path(input_dir)
    csv_files = list(input_path.glob('*.csv'))

    result = {
        'orders': None,
        'nursing': None,
        'billing': None
    }

    # 常见的文件名模式
    patterns = {
        'orders': ['his_orders', 'orders', '医嘱', 'order'],
        'nursing': ['nursing', '护理', 'nurse'],
        'billing': ['billing', '计费', 'bill', 'charge']
    }

    for csv_file in csv_files:
        fname_lower = csv_file.stem.lower()
        for data_type, keywords in patterns.items():
            if any(kw in fname_lower for kw in keywords):
                if result[data_type] is None:
                    result[data_type] = str(csv_file)

    return result


@cli.command('audit')
@click.option('--orders', type=str, help='HIS医嘱记录 CSV 文件路径')
@click.option('--nursing', type=str, help='护理记录 CSV 文件路径')
@click.option('--billing', type=str, help='计费记录 CSV 文件路径')
@click.option('--output', default='audit_report.html', type=str, help='输出 HTML 报告路径')
@click.option('--threshold', default=4.0, type=float, help='执行延迟阈值（小时）')
@click.option('--csv', type=str, default=None, help='CSV 异常报告输出路径')
@click.option('--no-html', is_flag=True, help='不生成 HTML 报告')
@click.option('--severity-filter', type=str, default=None, help='按严重级别筛选 (1=低,2=中,3=高)，多个用逗号分隔')
@click.option('--type-filter', type=str, default=None, help='按异常类型筛选，多个用逗号分隔')
@click.option('--sort-by', type=click.Choice(['time', 'severity', 'patient_id']), default='time', help='排序方式')
@click.option('--sort-order', type=click.Choice(['asc', 'desc']), default='desc', help='排序顺序')
@click.option('--input-dir', type=str, default=None, help='批量处理模式：输入包含 CSV 文件的目录路径')
@click.option('--batch-summary', is_flag=True, help='批量模式：生成汇总报告')
def audit(orders, nursing, billing, output, threshold, csv, no_html, severity_filter, type_filter, sort_by, sort_order, input_dir, batch_summary):
    """执行审计分析

    加载三个 CSV 文件，检测时间线异常，输出报告。
    """
    # 批量处理模式
    if input_dir:
        csv_files = find_csv_files(input_dir)
        missing = [k for k, v in csv_files.items() if v is None]
        if missing:
            click.echo(f'错误: 在目录 {input_dir} 中未找到以下文件: {", ".join(missing)}', err=True)
            click.echo('请确保目录包含 his_orders, nursing, billing 相关的 CSV 文件')
            sys.exit(1)

        orders = csv_files['orders']
        nursing = csv_files['nursing']
        billing = csv_files['billing']
        click.echo(f'自动发现文件:')
        click.echo(f'  医嘱: {orders}')
        click.echo(f'  护理: {nursing}')
        click.echo(f'  计费: {billing}')
    else:
        # 验证必要参数
        if not orders or not nursing or not billing:
            click.echo('错误: 在非批量模式下必须提供 --orders, --nursing, --billing 三个参数', err=True)
            click.echo('或者使用 --input-dir 进入批量处理模式')
            sys.exit(1)

    click.echo('=' * 60)
    click.echo('医嘱-计费-护理时间线审计工具')
    click.echo('=' * 60)

    # 加载数据
    click.echo('\n[1/5] 加载数据文件...')
    try:
        orders_data = load_his_orders(orders)
        click.echo(f'  - 医嘱记录: {len(orders_data)} 条')
    except Exception as e:
        click.echo(f'  - 错误: 无法加载医嘱文件 - {e}', err=True)
        sys.exit(1)

    try:
        nursing_data = load_nursing_records(nursing)
        click.echo(f'  - 护理记录: {len(nursing_data)} 条')
    except Exception as e:
        click.echo(f'  - 错误: 无法加载护理文件 - {e}', err=True)
        sys.exit(1)

    try:
        billing_data = load_billing_records(billing)
        click.echo(f'  - 计费记录: {len(billing_data)} 条')
    except Exception as e:
        click.echo(f'  - 错误: 无法加载计费文件 - {e}', err=True)
        sys.exit(1)

    # 合并时间线
    click.echo('\n[2/5] 合并患者时间线...')
    timelines = merge_by_patient(orders_data, nursing_data, billing_data)
    click.echo(f'  - 患者数量: {len(timelines)}')

    # 运行检测
    click.echo(f'\n[3/5] 运行异常检测 (阈值: {threshold} 小时)...')
    config = AuditEngineConfig(
        threshold_hours=threshold
    )
    engine = AuditEngine(config)
    results = engine.detect_all(timelines)
    click.echo(f'  - 检测到 {len(results)} 个异常')

    # 应用过滤
    if severity_filter or type_filter:
        click.echo('\n[3.1/5] 应用过滤条件...')
        filtered_results = []

        severity_levels = None
        if severity_filter:
            severity_levels = set(int(s.strip()) for s in severity_filter.split(','))

        anomaly_types = None
        if type_filter:
            anomaly_types = set(type_filter.split(','))

        for r in results:
            if severity_levels and r.severity not in severity_levels:
                continue
            if anomaly_types and r.anomaly_type not in anomaly_types:
                continue
            filtered_results.append(r)

        click.echo(f'  - 过滤后剩余 {len(filtered_results)} 个异常')
        results = filtered_results

    # 应用排序
    if sort_by or sort_order:
        reverse = (sort_order == 'desc')
        click.echo(f'\n[3.2/5] 排序 (by={sort_by}, order={sort_order})...')

        if sort_by == 'time':
            results.sort(key=lambda x: x.timestamp or datetime.min, reverse=reverse)
        elif sort_by == 'severity':
            results.sort(key=lambda x: x.severity, reverse=reverse)
        elif sort_by == 'patient_id':
            results.sort(key=lambda x: x.patient_id, reverse=reverse)

    # 输出 CSV 报告
    if csv:
        click.echo(f'\n[4/5] 导出 CSV 报告...')
        engine.to_csv(results, csv)
        click.echo(f'  - 已保存到: {csv}')

    # 输出 HTML 报告
    if not no_html:
        click.echo(f'\n[5/5] 生成 HTML 报告...')
        try:
            generator = HtmlReportGenerator()
            generator.generate_report(timelines, results, output)
            click.echo(f'  - 已保存到: {output}')
        except Exception as e:
            click.echo(f'  - 警告: HTML 报告生成失败 - {e}', err=True)

    # 打印汇总
    click.echo('\n' + '=' * 60)
    click.echo('审计汇总')
    click.echo('=' * 60)
    click.echo(f'患者总数: {len(timelines)}')
    click.echo(f'异常总数: {len(results)}')

    # 按类型统计
    type_counts = {}
    for r in results:
        type_counts[r.anomaly_type] = type_counts.get(r.anomaly_type, 0) + 1

    click.echo('\n异常类型分布:')
    type_names = {
        'billing_before_order': '  计费在医嘱前',
        'delayed_execution': '  执行延迟',
        'unbilled_execution': '  有执行无计费',
        'unrecorded_billing': '  有计费无执行',
    }
    for t, name in type_names.items():
        count = type_counts.get(t, 0)
        click.echo(f'  {name}: {count}')

    # 严重级别统计
    severity_counts = {1: 0, 2: 0, 3: 0}
    for r in results:
        severity_counts[r.severity] = severity_counts.get(r.severity, 0) + 1

    click.echo('\n严重级别分布:')
    click.echo(f'  高 (3): {severity_counts.get(3, 0)}')
    click.echo(f'  中 (2): {severity_counts.get(2, 0)}')
    click.echo(f'  低 (1): {severity_counts.get(1, 0)}')

    click.echo('\n' + '=' * 60)


@cli.command('generate-sample')
@click.option('--output-dir', default='data', type=str, help='输出目录')
def generate_sample(output_dir):
    """生成示例数据

    在指定目录生成三个示例 CSV 文件，用于测试和演示。
    """
    click.echo('生成示例数据...')

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    try:
        generate_all_samples(str(output_path))
        click.echo(f'示例数据已生成到: {output_dir}')
        click.echo('  - sample_his_orders.csv')
        click.echo('  - sample_nursing_records.csv')
        click.echo('  - sample_billing_records.csv')
    except Exception as e:
        click.echo(f'生成失败: {e}', err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()