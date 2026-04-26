"""CSV 数据加载器 - 支持自定义列名映射"""
import csv
from datetime import datetime
from typing import List, Dict, Optional, Any

from .schemas import HisOrder, NursingRecord, BillingRecord


class CSVLoader:
    """CSV 文件加载器，支持列名映射和自动推断"""

    # 默认列名映射（适配常见HIS厂商格式）
    DEFAULT_HIS_COLUMNS = {
        'order_id': ['order_id', 'order_no', 'order_no_', '医嘱编号', 'ord_id'],
        'patient_id': ['patient_id', 'patient_no', 'pat_id', 'patientid', '患者ID', 'pat_no'],
        'order_time': ['order_time', 'order_dt', 'create_time', '开立时间', '医嘱时间'],
        'exec_time': ['exec_time', 'execute_time', 'exec_dt', '执行时间'],
        'order_type': ['order_type', 'type', '医嘱类型', 'ord_type'],
        'item_name': ['item_name', 'item', '医嘱项目', 'item_nm'],
    }

    DEFAULT_NURSING_COLUMNS = {
        'record_id': ['record_id', 'nursing_id', 'rec_id', '护理记录ID'],
        'patient_id': ['patient_id', 'patient_no', 'pat_id', 'patientid', '患者ID'],
        'record_time': ['record_time', 'nursing_time', 'rec_time', '记录时间', 'nurse_time'],
        'action': ['action', 'nursing_action', '操作类型', 'nursing_act'],
        'nurse_id': ['nurse_id', 'nurse_no', '护士ID', 'nurse'],
        'notes': ['notes', 'remark', '备注', 'memo'],
    }

    DEFAULT_BILLING_COLUMNS = {
        'bill_id': ['bill_id', 'billing_id', 'charge_id', '账单ID', 'bill_no'],
        'patient_id': ['patient_id', 'patient_no', 'pat_id', 'patientid', '患者ID'],
        'bill_time': ['bill_time', 'charge_time', 'billing_time', '计费时间', 'charge_dt'],
        'amount': ['amount', 'charge_amount', '金额', 'amt'],
        'item_type': ['item_type', 'charge_type', '项目类型', 'type'],
        'order_id_ref': ['order_id_ref', 'order_ref', 'ref_order_id', '关联医嘱', 'ord_ref'],
    }

    def __init__(self):
        self._his_col_mapping = {}
        self._nursing_col_mapping = {}
        self._billing_col_mapping = {}

    def _find_column(self, headers: List[str], possible_names: List[str]) -> Optional[str]:
        """在 CSV header 中查找匹配的列名，不区分大小写"""
        header_lower = {h.lower().strip(): h for h in headers}
        for name in possible_names:
            if name.lower() in header_lower:
                return header_lower[name.lower()]
        return None

    def _auto_detect_columns(self, headers: List[str], column_definitions: Dict[str, List[str]]) -> Dict[str, str]:
        """自动检测列名映射"""
        mapping = {}
        for field, possible_names in column_definitions.items():
            col = self._find_column(headers, possible_names)
            if col:
                mapping[field] = col
        return mapping

    def _read_csv_with_mapping(self, filepath: str, column_mapping: Optional[Dict[str, str]] = None,
                                column_definitions: Dict[str, List[str]] = None) -> List[Dict[str, Any]]:
        """读取 CSV 并应用列名映射"""
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []

            # 自动检测列名
            if column_mapping is None and column_definitions:
                column_mapping = self._auto_detect_columns(headers, column_definitions)

            if column_mapping:
                # 重新读取并映射列名
                rows = []
                for row in reader:
                    mapped_row = {}
                    for field, col_name in column_mapping.items():
                        mapped_row[field] = row.get(col_name, '')
                    rows.append(mapped_row)
                return rows
            else:
                return list(reader)

    def load_his_orders(self, filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[HisOrder]:
        """加载 HIS 医嘱记录

        Args:
            filepath: CSV 文件路径
            column_mapping: 可选，自定义列名映射

        Returns:
            List[HisOrder]
        """
        rows = self._read_csv_with_mapping(filepath, column_mapping, self.DEFAULT_HIS_COLUMNS)

        orders = []
        for row in rows:
            try:
                # 解析时间
                order_time = row.get('order_time', '')
                exec_time = row.get('exec_time', '')

                order_dt = datetime.strptime(order_time, '%Y-%m-%d %H:%M:%S') if order_time else None
                exec_dt = datetime.strptime(exec_time, '%Y-%m-%d %H:%M:%S') if exec_time and exec_time.strip() else None

                order = HisOrder(
                    order_id=row.get('order_id', ''),
                    patient_id=row.get('patient_id', ''),
                    order_time=order_dt,
                    exec_time=exec_dt,
                    order_type=row.get('order_type', ''),
                    item_name=row.get('item_name', ''),
                )
                orders.append(order)
            except Exception as e:
                # 跳过解析失败的行（保持容错性）
                continue

        return orders

    def load_nursing_records(self, filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[NursingRecord]:
        """加载护理记录

        Args:
            filepath: CSV 文件路径
            column_mapping: 可选，自定义列名映射

        Returns:
            List[NursingRecord]
        """
        rows = self._read_csv_with_mapping(filepath, column_mapping, self.DEFAULT_NURSING_COLUMNS)

        records = []
        for row in rows:
            try:
                record_time = row.get('record_time', '')
                record_dt = datetime.strptime(record_time, '%Y-%m-%d %H:%M:%S') if record_time else None

                record = NursingRecord(
                    record_id=row.get('record_id', ''),
                    patient_id=row.get('patient_id', ''),
                    record_time=record_dt,
                    action=row.get('action', ''),
                    nurse_id=row.get('nurse_id', ''),
                    notes=row.get('notes', ''),
                )
                records.append(record)
            except Exception:
                continue

        return records

    def load_billing_records(self, filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[BillingRecord]:
        """加载计费记录

        Args:
            filepath: CSV 文件路径
            column_mapping: 可选，自定义列名映射

        Returns:
            List[BillingRecord]
        """
        rows = self._read_csv_with_mapping(filepath, column_mapping, self.DEFAULT_BILLING_COLUMNS)

        records = []
        for row in rows:
            try:
                bill_time = row.get('bill_time', '')
                bill_dt = datetime.strptime(bill_time, '%Y-%m-%d %H:%M:%S') if bill_time else None

                # 解析金额
                amount_str = row.get('amount', '0')
                try:
                    amount = float(amount_str)
                except ValueError:
                    amount = 0.0

                record = BillingRecord(
                    bill_id=row.get('bill_id', ''),
                    patient_id=row.get('patient_id', ''),
                    bill_time=bill_dt,
                    amount=amount,
                    item_type=row.get('item_type', ''),
                    order_id_ref=row.get('order_id_ref', '') or None,
                )
                records.append(record)
            except Exception:
                continue

        return records


# 全局加载器实例
_loader = CSVLoader()


def load_his_orders(filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[HisOrder]:
    """便捷函数：加载 HIS 医嘱记录"""
    return _loader.load_his_orders(filepath, column_mapping)


def load_nursing_records(filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[NursingRecord]:
    """便捷函数：加载护理记录"""
    return _loader.load_nursing_records(filepath, column_mapping)


def load_billing_records(filepath: str, column_mapping: Optional[Dict[str, str]] = None) -> List[BillingRecord]:
    """便捷函数：加载计费记录"""
    return _loader.load_billing_records(filepath, column_mapping)


def show_csv_columns(filepath: str) -> List[str]:
    """读取 CSV 文件并返回列名（用于调试和手动映射）"""
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        headers = next(reader, [])
    return headers