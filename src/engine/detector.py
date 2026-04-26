# src/engine/detector - 规则引擎执行器和配置

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any

from ..models.merger import PatientTimeline
from .rules import (
    RuleResult,
    BaseRule,
    BillingBeforeOrder,
    DelayedExecution,
    UnbilledExecution,
    UnrecordedBilling,
    get_all_rules,
    get_rule_by_name,
)


@dataclass
class AuditEngineConfig:
    """审计引擎配置

    Attributes:
        threshold_hours: 执行延迟阈值（小时），默认4.0
        enabled_rules: 启用的规则名称列表，None 表示全部启用
        min_severity: 最小严重级别（1-3），低于此级别的不报告
    """
    threshold_hours: float = 4.0
    enabled_rules: Optional[List[str]] = None  # None 表示全部启用
    min_severity: int = 1  # 报告所有级别


class AuditEngine:
    """审计引擎 - 整合四个规则检测器

    支持配置阈值和启用/禁用特定规则。
    """

    def __init__(self, config: Optional[AuditEngineConfig] = None):
        """初始化审计引擎

        Args:
            config: 审计配置，如果为 None 使用默认配置
        """
        self.config = config or AuditEngineConfig()

        # 初始化规则
        self.rules: List[BaseRule] = []
        self._setup_rules()

    def _setup_rules(self) -> None:
        """根据配置设置规则"""
        all_rules = get_all_rules()

        # 根据配置的 enabled_rules 过滤
        if self.config.enabled_rules is None:
            # 全部启用
            self.rules = all_rules
        else:
            # 只启用指定的规则
            for rule in all_rules:
                rule_name = rule.get_name().lower()
                if rule_name in [r.lower() for r in self.config.enabled_rules]:
                    self.rules.append(rule)

        # 为 DelayedExecution 设置阈值
        for rule in self.rules:
            if isinstance(rule, DelayedExecution):
                rule.threshold_hours = self.config.threshold_hours
                rule.threshold = timedelta(hours=self.config.threshold_hours)

    def detect_all(
        self,
        patient_timelines: Dict[str, PatientTimeline]
    ) -> List[RuleResult]:
        """对所有患者时间线运行检测

        Args:
            patient_timelines: 患者时间线字典（key 为 patient_id）

        Returns:
            所有检测到的异常结果列表
        """
        all_results: List[RuleResult] = []

        for patient_id, timeline in patient_timelines.items():
            for rule in self.rules:
                if not rule.enabled:
                    continue

                try:
                    results = rule.detect(timeline)
                    # 根据 min_severity 过滤
                    filtered_results = [
                        r for r in results
                        if r.severity >= self.config.min_severity
                    ]
                    all_results.extend(filtered_results)
                except Exception as e:
                    # 单个规则的检测错误不中断整个流程
                    print(f"Warning: Rule {rule.get_name()} failed for patient {patient_id}: {e}")
                    continue

        return all_results

    def detect_for_patient(
        self,
        timeline: PatientTimeline
    ) -> List[RuleResult]:
        """对单个患者时间线运行检测

        Args:
            timeline: 患者时间线

        Returns:
            检测到的异常结果列表
        """
        results: List[RuleResult] = []

        for rule in self.rules:
            if not rule.enabled:
                continue

            try:
                rule_results = rule.detect(timeline)
                filtered_results = [
                    r for r in rule_results
                    if r.severity >= self.config.min_severity
                ]
                results.extend(filtered_results)
            except Exception as e:
                print(f"Warning: Rule {rule.get_name()} failed: {e}")
                continue

        return results

    @staticmethod
    def to_csv(results: List[RuleResult], output_path: str) -> None:
        """将检测结果导出为 CSV 文件

        Args:
            results: 检测结果列表
            output_path: 输出文件路径
        """
        if not results:
            # 写入空文件（只有表头）
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'patient_id', 'anomaly_type', 'severity',
                    'description', 'timestamp', 'related_ids'
                ])
            return

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # 写入表头
            writer.writerow([
                'patient_id', 'anomaly_type', 'severity',
                'description', 'timestamp', 'related_ids'
            ])

            # 写入数据行
            for result in results:
                writer.writerow([
                    result.patient_id,
                    result.anomaly_type,
                    result.severity,
                    result.description,
                    result.timestamp.strftime('%Y-%m-%d %H:%M:%S') if result.timestamp else '',
                    ';'.join(result.related_ids) if result.related_ids else ''
                ])

    @staticmethod
    def get_summary_stats(results: List[RuleResult]) -> Dict[str, Any]:
        """获取检测结果汇总统计

        Args:
            results: 检测结果列表

        Returns:
            包含统计信息的字典
        """
        total = len(results)
        by_type: Dict[str, int] = {}
        by_severity: Dict[int, int] = {1: 0, 2: 0, 3: 0}
        patients: set = set()

        for result in results:
            patients.add(result.patient_id)
            by_type[result.anomaly_type] = by_type.get(result.anomaly_type, 0) + 1
            by_severity[result.severity] = by_severity.get(result.severity, 0) + 1

        return {
            'total_anomalies': total,
            'total_patients': len(patients),
            'by_type': by_type,
            'by_severity': by_severity,
        }

    def get_rule_status(self) -> List[Dict[str, Any]]:
        """获取当前规则状态"""
        return [
            {
                'name': rule.get_name(),
                'enabled': rule.enabled,
                'type': rule.__class__.__name__,
            }
            for rule in self.rules
        ]


def create_engine(
    threshold_hours: float = 4.0,
    enabled_rules: Optional[List[str]] = None,
    min_severity: int = 1,
) -> AuditEngine:
    """创建审计引擎的便捷函数

    Args:
        threshold_hours: 执行延迟阈值（小时）
        enabled_rules: 启用的规则名称列表，None 表示全部启用
        min_severity: 最小严重级别

    Returns:
        配置好的 AuditEngine 实例
    """
    config = AuditEngineConfig(
        threshold_hours=threshold_hours,
        enabled_rules=enabled_rules,
        min_severity=min_severity,
    )
    return AuditEngine(config)