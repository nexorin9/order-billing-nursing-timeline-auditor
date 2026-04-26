"""HTML 报告生成器 - 将审计数据注入 HTML 模板"""
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..models.merger import PatientTimeline
from ..engine.rules import RuleResult


class HtmlReportGenerator:
    """HTML 报告生成器

    使用 Jinja2 模板引擎将审计数据渲染为 HTML 报告
    """

    def __init__(self, template_path: Optional[str] = None):
        """初始化报告生成器

        Args:
            template_path: HTML 模板路径，默认为 templates/audit_report.html
        """
        if template_path is None:
            # 默认模板路径
            template_dir = Path(__file__).parent.parent.parent / 'templates'
            template_path = template_dir / 'audit_report.html'

        self.template_path = Path(template_path)
        if not self.template_path.exists():
            raise FileNotFoundError(f"Template not found: {self.template_path}")

        # 初始化 Jinja2 环境
        self.env = Environment(
            loader=FileSystemLoader(self.template_path.parent),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def generate_report(
        self,
        patient_timelines: Dict[str, PatientTimeline],
        results: List[RuleResult],
        output_path: str
    ) -> None:
        """生成完整的 HTML 审计报告

        Args:
            patient_timelines: 患者时间线字典 {patient_id: PatientTimeline}
            results: 规则检测结果列表
            output_path: 输出 HTML 文件路径
        """
        # 准备数据
        report_data = self._prepare_report_data(patient_timelines, results)

        # 加载并渲染模板
        template = self.env.get_template(self.template_path.name)
        html_content = template.render(report_data)

        # 写入文件
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(html_content, encoding='utf-8')

    def generate_json_data(
        self,
        patient_timelines: Dict[str, PatientTimeline],
        results: List[RuleResult]
    ) -> Dict[str, Any]:
        """生成报告数据字典（可用于调试或自定义渲染）

        Args:
            patient_timelines: 患者时间线字典
            results: 规则检测结果列表

        Returns:
            包含所有报告数据的字典
        """
        return self._prepare_report_data(patient_timelines, results)

    def _prepare_report_data(
        self,
        patient_timelines: Dict[str, PatientTimeline],
        results: List[RuleResult]
    ) -> Dict[str, Any]:
        """准备报告数据

        Args:
            patient_timelines: 患者时间线字典
            results: 规则检测结果列表

        Returns:
            适合传递给模板的数据字典
        """
        # 处理患者数据
        patients = []
        for patient_id, timeline in patient_timelines.items():
            patient_data = {
                'patient_id': patient_id,
                'orders': [self._order_to_dict(o) for o in timeline.orders],
                'nursing_records': [self._nursing_to_dict(n) for n in timeline.nursing_records],
                'billing_records': [self._billing_to_dict(b) for b in timeline.billing_records],
                'events': [self._event_to_dict(e) for e in timeline.events],
            }
            patients.append(patient_data)

        # 处理异常结果
        anomalies = []
        for result in results:
            anomaly_data = {
                'patient_id': result.patient_id,
                'anomaly_type': result.anomaly_type,
                'severity': result.severity,
                'description': result.description,
                'timestamp': result.timestamp.isoformat() if result.timestamp else None,
                'related_ids': result.related_ids,
            }
            anomalies.append(anomaly_data)

        # 计算统计信息
        stats = self._calculate_stats(patient_timelines, anomalies)

        return {
            'patients': patients,
            'anomalies': anomalies,
            'stats': stats
        }

    def _order_to_dict(self, order) -> Dict[str, Any]:
        """将 HisOrder 转换为字典"""
        return {
            'order_id': order.order_id,
            'patient_id': order.patient_id,
            'order_time': order.order_time.isoformat() if order.order_time else None,
            'exec_time': order.exec_time.isoformat() if order.exec_time else None,
            'order_type': order.order_type,
            'item_name': order.item_name,
        }

    def _nursing_to_dict(self, nursing) -> Dict[str, Any]:
        """将 NursingRecord 转换为字典"""
        return {
            'record_id': nursing.record_id,
            'patient_id': nursing.patient_id,
            'record_time': nursing.record_time.isoformat() if nursing.record_time else None,
            'action': nursing.action,
            'nurse_id': nursing.nurse_id,
            'notes': nursing.notes,
        }

    def _billing_to_dict(self, billing) -> Dict[str, Any]:
        """将 BillingRecord 转换为字典"""
        return {
            'bill_id': billing.bill_id,
            'patient_id': billing.patient_id,
            'bill_time': billing.bill_time.isoformat() if billing.bill_time else None,
            'amount': billing.amount,
            'item_type': billing.item_type,
            'order_id_ref': billing.order_id_ref,
        }

    def _event_to_dict(self, event) -> Dict[str, Any]:
        """将 TimelineEvent 转换为字典"""
        return {
            'event_type': event.event_type,
            'event_time': event.event_time.isoformat() if event.event_time else None,
            'event_id': event.event_id,
            'data': None  # 原始数据对象不序列化到 JSON
        }

    def _calculate_stats(
        self,
        patient_timelines: Dict[str, PatientTimeline],
        anomalies: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """计算汇总统计信息"""
        total_patients = len(patient_timelines)
        total_anomalies = len(anomalies)

        # 计算事件总数
        total_events = 0
        for timeline in patient_timelines.values():
            total_events += timeline.get_event_count()

        # 计算异常类型分布
        type_counts = {}
        for anomaly in anomalies:
            atype = anomaly['anomaly_type']
            type_counts[atype] = type_counts.get(atype, 0) + 1

        return {
            'total_patients': total_patients,
            'total_anomalies': total_anomalies,
            'total_events': total_events,
            'type_counts': type_counts
        }