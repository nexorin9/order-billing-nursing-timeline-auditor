# src/engine/rules - 可疑类型检测规则

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from ..models.schemas import HisOrder, NursingRecord, BillingRecord
from ..models.merger import PatientTimeline


@dataclass
class RuleResult:
    """规则检测结果

    Attributes:
        patient_id: 患者ID
        anomaly_type: 异常类型（如 'billing_before_order', 'delayed_execution'）
        severity: 严重级别（1-3，3最高）
        description: 异常描述
        timestamp: 异常发生时间
        related_ids: 相关记录ID列表
    """
    patient_id: str
    anomaly_type: str
    severity: int  # 1=低, 2=中, 3=高
    description: str
    timestamp: datetime
    related_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'patient_id': self.patient_id,
            'anomaly_type': self.anomaly_type,
            'severity': self.severity,
            'description': self.description,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'related_ids': self.related_ids,
        }


class BaseRule:
    """规则基类"""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def detect(self, timeline: PatientTimeline) -> List[RuleResult]:
        """检测异常，子类实现"""
        raise NotImplementedError

    def get_name(self) -> str:
        return self.__class__.__name__


class BillingBeforeOrder(BaseRule):
    """计费在医嘱前检测

    检测逻辑：
    - 找到所有计费记录，检查是否存在 bill_time < order_time 的情况
    - 这可能表示：系统时间错误、数据回溯、或潜在的计费问题
    """

    def detect(self, timeline: PatientTimeline) -> List[RuleResult]:
        results = []
        for billing in timeline.billing_records:
            # 查找是否有对应的医嘱
            related_order = None
            for order in timeline.orders:
                if billing.order_id_ref and order.order_id == billing.order_id_ref:
                    related_order = order
                    break

            # 检查计费时间是否早于医嘱时间
            if related_order and billing.bill_time and related_order.order_time:
                if billing.bill_time < related_order.order_time:
                    # 计费时间早于医嘱时间
                    results.append(RuleResult(
                        patient_id=timeline.patient_id,
                        anomaly_type='billing_before_order',
                        severity=3,  # 高严重性
                        description=f'计费时间（{billing.bill_time.strftime("%Y-%m-%d %H:%M")}）早于关联医嘱开立时间（{related_order.order_time.strftime("%Y-%m-%d %H:%M")}），计费项目：{billing.item_type}',
                        timestamp=billing.bill_time,
                        related_ids=[billing.bill_id, related_order.order_id]
                    ))

        return results


class DelayedExecution(BaseRule):
    """执行延迟检测

    检测逻辑：
    - 对于有执行时间的医嘱，检查 exec_time - order_time 是否超过阈值
    - 默认阈值：4小时（可通过构造参数修改）
    """

    def __init__(self, threshold_hours: float = 4.0, enabled: bool = True):
        super().__init__(enabled=enabled)
        self.threshold_hours = threshold_hours
        self.threshold = timedelta(hours=threshold_hours)

    def detect(self, timeline: PatientTimeline) -> List[RuleResult]:
        results = []
        for order in timeline.orders:
            if order.exec_time and order.order_time:
                time_diff = order.exec_time - order.order_time
                if time_diff > self.threshold:
                    # 计算延迟程度
                    hours_late = time_diff.total_seconds() / 3600
                    severity = 2 if hours_late < 8 else 3

                    results.append(RuleResult(
                        patient_id=timeline.patient_id,
                        anomaly_type='delayed_execution',
                        severity=severity,
                        description=f'医嘱执行延迟：开立时间 {order.order_time.strftime("%Y-%m-%d %H:%M")}，执行时间 {order.exec_time.strftime("%Y-%m-%d %H:%M")}，延迟 {hours_late:.1f} 小时，医嘱项目：{order.item_name}',
                        timestamp=order.exec_time,
                        related_ids=[order.order_id]
                    ))

        return results


class UnbilledExecution(BaseRule):
    """有执行无计费检测

    检测逻辑：
    - 查找所有已执行的医嘱（exec_time 不为空）
    - 检查是否有对应的计费记录（通过 order_id_ref 关联）
    - 特别注意：检查是执行后合理时间内（<48小时）是否已有计费
    """

    def detect(self, timeline: PatientTimeline) -> List[RuleResult]:
        results = []

        for order in timeline.orders:
            if not order.exec_time:
                continue  # 没有执行记录，跳过

            # 查找对应的计费记录
            has_billing = False
            for billing in timeline.billing_records:
                if billing.order_id_ref and billing.order_id_ref == order.order_id:
                    has_billing = True
                    break

            if not has_billing:
                # 有执行但无计费
                severity = 2
                # 如果执行时间超过48小时未计费，提升为高严重性
                if order.exec_time:
                    hours_since_exec = (datetime.now() - order.exec_time).total_seconds() / 3600
                    if hours_since_exec > 48:
                        severity = 3

                results.append(RuleResult(
                    patient_id=timeline.patient_id,
                    anomaly_type='unbilled_execution',
                    severity=severity,
                    description=f'医嘱已执行但无计费记录：执行时间 {order.exec_time.strftime("%Y-%m-%d %H:%M")}，医嘱项目：{order.item_name}（{order.order_type}）',
                    timestamp=order.exec_time,
                    related_ids=[order.order_id]
                ))

        return results


class UnrecordedBilling(BaseRule):
    """有计费无执行检测

    检测逻辑：
    - 查找所有计费记录
    - 如果计费记录关联了医嘱ID（order_id_ref），检查该医嘱是否有执行记录
    - 如果计费记录没有关联医嘱ID，检查是否有护理执行记录支持
    """

    def detect(self, timeline: PatientTimeline) -> List[RuleResult]:
        results = []

        for billing in timeline.billing_records:
            if not billing.order_id_ref:
                continue  # 无关联医嘱，无法判断

            # 查找对应的医嘱
            related_order = None
            for order in timeline.orders:
                if order.order_id == billing.order_id_ref:
                    related_order = order
                    break

            if related_order is None:
                # 计费关联了不存在的医嘱
                results.append(RuleResult(
                    patient_id=timeline.patient_id,
                    anomaly_type='unrecorded_billing',
                    severity=2,
                    description=f'计费记录关联了不存在的医嘱：计费ID {billing.bill_id}，关联医嘱ID {billing.order_id_ref}，计费项目：{billing.item_type}',
                    timestamp=billing.bill_time,
                    related_ids=[billing.bill_id, billing.order_id_ref]
                ))
                continue

            # 检查该医嘱是否有执行记录
            if not related_order.exec_time:
                # 医嘱未被执行，但已计费
                severity = 2

                # 检查是否有过护理记录支持（可能是护理执行后自动计费）
                has_nursing_support = False
                for nursing in timeline.nursing_records:
                    if nursing.record_time:
                        # 护理记录时间与计费时间接近（2小时内）
                        time_diff = abs((billing.bill_time - nursing.record_time).total_seconds())
                        if time_diff < 7200:  # 2小时
                            has_nursing_support = True
                            break

                if has_nursing_support:
                    severity = 1  # 有护理记录支持，降低严重性

                results.append(RuleResult(
                    patient_id=timeline.patient_id,
                    anomaly_type='unrecorded_billing',
                    severity=severity,
                    description=f'医嘱未被执行但已有计费：计费时间 {billing.bill_time.strftime("%Y-%m-%d %H:%M")}，医嘱项目：{related_order.item_name}',
                    timestamp=billing.bill_time,
                    related_ids=[billing.bill_id, related_order.order_id]
                ))

        return results


def get_all_rules() -> List[BaseRule]:
    """获取所有默认规则实例"""
    return [
        BillingBeforeOrder(),
        DelayedExecution(threshold_hours=4.0),
        UnbilledExecution(),
        UnrecordedBilling(),
    ]


def get_rule_by_name(name: str, **kwargs) -> Optional[BaseRule]:
    """根据规则名称获取规则实例

    Args:
        name: 规则名称（不区分大小写）
        **kwargs: 传递给规则的参数

    Returns:
        规则实例，如果名称不合法返回 None
    """
    name_map = {
        'billingbeforeorder': BillingBeforeOrder,
        'delayedexecution': DelayedExecution,
        'unbilledexecution': UnbilledExecution,
        'unrecordedbilling': UnrecordedBilling,
    }

    name_lower = name.lower()
    if name_lower in name_map:
        rule_class = name_map[name_lower]
        return rule_class(**kwargs) if kwargs else rule_class()

    return None