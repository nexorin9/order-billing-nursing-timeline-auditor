"""患者维度时间线合并器"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional, Any, Union

from .schemas import HisOrder, NursingRecord, BillingRecord


@dataclass
class TimelineEvent:
    """时间线事件 - 统一三种数据源的时间表示"""
    event_type: str  # 'order', 'nursing', 'billing'
    event_time: datetime
    data: Any  # 原始数据对象
    event_id: str

    def __lt__(self, other: 'TimelineEvent'):
        return self.event_time < other.event_time


@dataclass
class PatientTimeline:
    """单个患者的时间线

    Attributes:
        patient_id: 患者ID
        orders: 医嘱记录列表
        nursing_records: 护理记录列表
        billing_records: 计费记录列表
        events: 统一排序的时间线事件（合并 orders、nursing、billing）
    """
    patient_id: str
    orders: List[HisOrder] = field(default_factory=list)
    nursing_records: List[NursingRecord] = field(default_factory=list)
    billing_records: List[BillingRecord] = field(default_factory=list)
    events: List[TimelineEvent] = field(default_factory=list)

    def add_order(self, order: HisOrder) -> None:
        """添加医嘱记录并更新事件列表"""
        self.orders.append(order)
        if order.order_time:
            self.events.append(TimelineEvent(
                event_type='order',
                event_time=order.order_time,
                data=order,
                event_id=order.order_id
            ))
        if order.exec_time:
            self.events.append(TimelineEvent(
                event_type='order_exec',
                event_time=order.exec_time,
                data=order,
                event_id=f"{order.order_id}_exec"
            ))

    def add_nursing_record(self, record: NursingRecord) -> None:
        """添加护理记录并更新事件列表"""
        self.nursing_records.append(record)
        if record.record_time:
            self.events.append(TimelineEvent(
                event_type='nursing',
                event_time=record.record_time,
                data=record,
                event_id=record.record_id
            ))

    def add_billing_record(self, record: BillingRecord) -> None:
        """添加计费记录并更新事件列表"""
        self.billing_records.append(record)
        if record.bill_time:
            self.events.append(TimelineEvent(
                event_type='billing',
                event_time=record.bill_time,
                data=record,
                event_id=record.bill_id
            ))

    def sort_events(self) -> None:
        """按时间排序所有事件"""
        self.events.sort(key=lambda e: e.event_time)

    def get_order_count(self) -> int:
        return len(self.orders)

    def get_nursing_count(self) -> int:
        return len(self.nursing_records)

    def get_billing_count(self) -> int:
        return len(self.billing_records)

    def get_event_count(self) -> int:
        return len(self.events)


def merge_by_patient(
    orders: List[HisOrder],
    nursing_records: List[NursingRecord],
    billing_records: List[BillingRecord]
) -> Dict[str, PatientTimeline]:
    """将三个数据源的记录按 patient_id 分组合并

    Args:
        orders: HIS 医嘱记录列表
        nursing_records: 护理记录列表
        billing_records: 计费记录列表

    Returns:
        Dict[str, PatientTimeline]: key 为 patient_id，value 为该患者的时间线
    """
    # 创建患者时间线字典
    timelines: Dict[str, PatientTimeline] = {}

    # 添加医嘱记录
    for order in orders:
        patient_id = order.patient_id
        if patient_id not in timelines:
            timelines[patient_id] = PatientTimeline(patient_id=patient_id)
        timelines[patient_id].add_order(order)

    # 添加护理记录
    for record in nursing_records:
        patient_id = record.patient_id
        if patient_id not in timelines:
            timelines[patient_id] = PatientTimeline(patient_id=patient_id)
        timelines[patient_id].add_nursing_record(record)

    # 添加计费记录
    for record in billing_records:
        patient_id = record.patient_id
        if patient_id not in timelines:
            timelines[patient_id] = PatientTimeline(patient_id=patient_id)
        timelines[patient_id].add_billing_record(record)

    # 对每个患者的时间线按时间排序
    for patient_id, timeline in timelines.items():
        timeline.sort_events()

    return timelines


def get_patient_ids(timelines: Dict[str, PatientTimeline]) -> List[str]:
    """获取所有患者ID列表（已排序）"""
    return sorted(timelines.keys())


def filter_timelines_by_date_range(
    timelines: Dict[str, PatientTimeline],
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None
) -> Dict[str, PatientTimeline]:
    """按日期范围筛选时间线

    Args:
        timelines: 患者时间线字典
        start_date: 开始日期（不含）
        end_date: 结束日期（不含）

    Returns:
        筛选后的时间线字典
    """
    if start_date is None and end_date is None:
        return timelines

    result = {}
    for patient_id, timeline in timelines.items():
        filtered_events = []
        for event in timeline.events:
            if start_date is not None and event.event_time <= start_date:
                continue
            if end_date is not None and event.event_time >= end_date:
                continue
            filtered_events.append(event)

        # 创建新的时间线对象（保留其他字段不过滤）
        new_timeline = PatientTimeline(
            patient_id=patient_id,
            orders=timeline.orders,
            nursing_records=timeline.nursing_records,
            billing_records=timeline.billing_records,
            events=filtered_events
        )
        result[patient_id] = new_timeline

    return result