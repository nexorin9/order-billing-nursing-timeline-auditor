"""数据模型层 - CSV Schema 定义"""
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class HisOrder:
    """HIS 医嘱记录

    Attributes:
        order_id: 医嘱唯一标识
        patient_id: 患者ID
        order_time: 医嘱开立时间
        exec_time: 医嘱执行时间（计划或实际）
        order_type: 医嘱类型（长期/临时/检查等）
        item_name: 医嘱项目名称
    """
    order_id: str
    patient_id: str
    order_time: datetime
    exec_time: Optional[datetime]
    order_type: str
    item_name: str

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于序列化"""
        return {
            'order_id': self.order_id,
            'patient_id': self.patient_id,
            'order_time': self.order_time.isoformat() if self.order_time else None,
            'exec_time': self.exec_time.isoformat() if self.exec_time else None,
            'order_type': self.order_type,
            'item_name': self.item_name,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'HisOrder':
        """从字典创建对象"""
        order_time = data.get('order_time')
        exec_time = data.get('exec_time')

        if isinstance(order_time, str):
            order_time = datetime.fromisoformat(order_time.replace('Z', '+00:00'))
        if isinstance(exec_time, str):
            exec_time = datetime.fromisoformat(exec_time.replace('Z', '+00:00'))

        return cls(
            order_id=str(data.get('order_id', '')),
            patient_id=str(data.get('patient_id', '')),
            order_time=order_time,
            exec_time=exec_time,
            order_type=str(data.get('order_type', '')),
            item_name=str(data.get('item_name', '')),
        )


@dataclass
class NursingRecord:
    """护理记录

    Attributes:
        record_id: 记录唯一标识
        patient_id: 患者ID
        record_time: 记录时间
        action: 护理操作类型
        nurse_id: 护士ID
        notes: 备注信息
    """
    record_id: str
    patient_id: str
    record_time: datetime
    action: str
    nurse_id: str
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于序列化"""
        return {
            'record_id': self.record_id,
            'patient_id': self.patient_id,
            'record_time': self.record_time.isoformat() if self.record_time else None,
            'action': self.action,
            'nurse_id': self.nurse_id,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NursingRecord':
        """从字典创建对象"""
        record_time = data.get('record_time')
        if isinstance(record_time, str):
            record_time = datetime.fromisoformat(record_time.replace('Z', '+00:00'))

        return cls(
            record_id=str(data.get('record_id', '')),
            patient_id=str(data.get('patient_id', '')),
            record_time=record_time,
            action=str(data.get('action', '')),
            nurse_id=str(data.get('nurse_id', '')),
            notes=data.get('notes'),
        )


@dataclass
class BillingRecord:
    """计费记录

    Attributes:
        bill_id: 账单唯一标识
        patient_id: 患者ID
        bill_time: 计费时间
        amount: 金额
        item_type: 项目类型
        order_id_ref: 关联的医嘱ID（可为null）
    """
    bill_id: str
    patient_id: str
    bill_time: datetime
    amount: float
    item_type: str
    order_id_ref: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于序列化"""
        return {
            'bill_id': self.bill_id,
            'patient_id': self.patient_id,
            'bill_time': self.bill_time.isoformat() if self.bill_time else None,
            'amount': self.amount,
            'item_type': self.item_type,
            'order_id_ref': self.order_id_ref,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BillingRecord':
        """从字典创建对象"""
        bill_time = data.get('bill_time')
        if isinstance(bill_time, str):
            bill_time = datetime.fromisoformat(bill_time.replace('Z', '+00:00'))

        return cls(
            bill_id=str(data.get('bill_id', '')),
            patient_id=str(data.get('patient_id', '')),
            bill_time=bill_time,
            amount=float(data.get('amount', 0)),
            item_type=str(data.get('item_type', '')),
            order_id_ref=data.get('order_id_ref'),
        )