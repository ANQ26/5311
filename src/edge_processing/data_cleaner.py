"""
增强版数据清洗模块

提供完整的传感器数据清洗功能：
1. 多方法异常值检测（阈值、3σ原则、四分位数法）
2. 智能插值（线性、时间加权、样条、结合时序特征）
3. 完善的数据校验（格式、类型、范围、逻辑校验）
4. 数据有效性标记和边缘侧告警
5. 扩展统计维度和清洗后验证
6. 灵活的配置系统
"""

import logging
import math
import threading
import time
import hashlib
from typing import Dict, Any, List, Optional, Tuple, Union
from datetime import datetime
from collections import deque, defaultdict
from copy import deepcopy

import numpy as np

from .types import (
    ValidityStatus, AlertLevel, AnomalyType, InterpolationMethod,
    Alert, ValidityMarker, CleaningReport,
    ValidationResult, OutlierDetectionResult, InterpolationResult
)
from .validation import (
    ValidationRule, TypeValidationRule, RangeValidationRule,
    TimestampValidationRule, LogicalConsistencyRule, PowerConsistencyRule,
    NonNegativeRule, ValidationEngine
)
from .outlier_detector import OutlierDetector
from .interpolator import SmartInterpolator


class EnhancedDataCleaner:
    """
    增强版数据清洗器
    
    整合所有数据清洗功能：
    - 数据校验（格式、类型、范围、逻辑）
    - 异常检测（阈值、3σ、四分位数法）
    - 智能插值（多种方法，结合校园特征）
    - 去重和完整性检查
    - 数据有效性标记
    - 边缘侧告警
    - 详细统计和验证
    """
    
    DEFAULT_VALIDATION_RULES = {
        'electricity': {
            'voltage': {'type': (int, float), 'min': 180.0, 'max': 260.0, 'allow_negative': False},
            'current': {'type': (int, float), 'min': 0.0, 'max': 1000.0, 'allow_negative': False},
            'power': {'type': (int, float), 'min': 0.0, 'max': 100000.0, 'allow_negative': False},
            'energy': {'type': (int, float), 'min': 0.0, 'allow_negative': False}
        },
        'water': {
            'flow_rate': {'type': (int, float), 'min': 0.0, 'max': 100.0, 'allow_negative': False},
            'total_volume': {'type': (int, float), 'min': 0.0, 'allow_negative': False},
            'pressure': {'type': (int, float), 'min': 0.0, 'max': 1.0, 'allow_negative': False}
        },
        'gas': {
            'flow_rate': {'type': (int, float), 'min': 0.0, 'max': 100.0, 'allow_negative': False},
            'total_volume': {'type': (int, float), 'min': 0.0, 'allow_negative': False}
        },
        'temperature': {
            'temperature': {'type': (int, float), 'min': -20.0, 'max': 60.0}
        },
        'humidity': {
            'humidity': {'type': (int, float), 'min': 0.0, 'max': 100.0}
        },
        'occupancy': {
            'people_count': {'type': int, 'min': 0, 'max': 1000, 'allow_negative': False}
        }
    }
    
    DEFAULT_OUTLIER_THRESHOLDS = {
        'electricity.voltage': {'min': 190.0, 'max': 250.0},
        'electricity.current': {'max': 500.0},
        'temperature': {'min': -10.0, 'max': 45.0},
        'humidity': {'min': 10.0, 'max': 95.0}
    }
    
    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        validation_rules: Optional[Dict[str, Any]] = None,
        outlier_thresholds: Optional[Dict[str, Any]] = None
    ):
        """
        初始化增强版数据清洗器
        
        Args:
            config: 主配置字典
            validation_rules: 自定义校验规则
            outlier_thresholds: 自定义异常阈值
        """
        self.config = config or {}
        
        self.validation_rules = self.DEFAULT_VALIDATION_RULES.copy()
        if validation_rules:
            self._deep_update(self.validation_rules, validation_rules)
        
        self.outlier_thresholds = self.DEFAULT_OUTLIER_THRESHOLDS.copy()
        if outlier_thresholds:
            self.outlier_thresholds.update(outlier_thresholds)
        
        self._init_components()
        
        self._alerts: List[Alert] = []
        self._alerts_lock = threading.Lock()
        self._max_alerts = self.config.get('max_alerts', 1000)
        
        self._alert_suppression: Dict[str, float] = {}
        self._suppression_window = self.config.get('suppression_window', 60)
        
        self._init_statistics()
        
        self.logger = logging.getLogger("enhanced_data_cleaner")
        self.logger.setLevel(logging.INFO)
    
    def _init_components(self) -> None:
        """初始化各功能组件"""
        outlier_config = self.config.get('outlier_detection', {})
        outlier_config.setdefault('fixed_thresholds', self.outlier_thresholds)
        outlier_config.setdefault('methods', ['fixed_threshold', 'three_sigma', 'iqr'])
        outlier_config.setdefault('combination_strategy', 'any')
        self.outlier_detector = OutlierDetector(outlier_config)
        
        interpolation_config = self.config.get('interpolation', {})
        self.interpolator = SmartInterpolator(interpolation_config)
        
        cleaning_config = self.config.get('data_cleaning', {})
        self.handle_missing = cleaning_config.get('handle_missing', 'interpolate')
        self.fill_value = cleaning_config.get('fill_value', 0.0)
        self.remove_duplicates = cleaning_config.get('remove_duplicates', True)
        self.duplicate_keys = cleaning_config.get('duplicate_keys', ['sensor_id', 'timestamp_unix'])
        
        validation_config = self.config.get('validation', {})
        self.enable_type_check = validation_config.get('enable_type_check', True)
        self.enable_range_check = validation_config.get('enable_range_check', True)
        self.enable_logical_check = validation_config.get('enable_logical_check', True)
        self.enable_timestamp_check = validation_config.get('enable_timestamp_check', True)
        
        self.validation_engine = ValidationEngine(
            rules_config=self.validation_rules,
            enable_type_check=self.enable_type_check,
            enable_range_check=self.enable_range_check,
            enable_logical_check=self.enable_logical_check,
            enable_timestamp_check=self.enable_timestamp_check
        )
    
    def _init_statistics(self) -> None:
        """初始化统计计数器"""
        self._stats = {
            'total_records': 0,
            'valid_records': 0,
            'invalid_records': 0,
            'suspicious_records': 0,
            'corrected_records': 0,
            
            'fields_processed': 0,
            'missing_values': 0,
            'missing_handled': 0,
            'missing_dropped': 0,
            'missing_filled': 0,
            'missing_interpolated': 0,
            
            'outliers_detected': 0,
            'outliers_threshold': 0,
            'outliers_3sigma': 0,
            'outliers_iqr': 0,
            
            'type_errors': 0,
            'range_errors': 0,
            'logical_errors': 0,
            'timestamp_errors': 0,
            
            'duplicates_found': 0,
            'duplicates_removed': 0,
            
            'interpolations_performed': 0,
            
            'alerts_generated': 0,
            'alerts_info': 0,
            'alerts_warning': 0,
            'alerts_critical': 0,
            'alerts_emergency': 0,
            
            'validation_passed': 0,
            'validation_failed': 0
        }
        
        self._stats_by_type: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {'total': 0, 'valid': 0, 'invalid': 0, 'issues': []}
        )
        
        self._stats_by_hour: Dict[int, Dict[str, Any]] = defaultdict(
            lambda: {'total': 0, 'valid': 0, 'issues': 0}
        )
    
    def _deep_update(self, base: Dict, update: Dict) -> None:
        """深度更新字典"""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_update(base[key], value)
            else:
                base[key] = value
    
    def _is_missing(self, value: Any) -> bool:
        """检查值是否为缺失值"""
        if value is None:
            return True
        if isinstance(value, float) and math.isnan(value):
            return True
        if isinstance(value, str) and value.strip() in ['', 'null', 'NaN', 'nan', 'NULL']:
            return True
        return False
    
    def _add_alert(self, alert: Alert) -> None:
        """
        添加告警（带抑制机制）
        
        Args:
            alert: 告警实例
        """
        suppression_key = f"{alert.sensor_id}:{alert.field_name}:{alert.anomaly_type.value}"
        
        current_time = time.time()
        
        with self._alerts_lock:
            if suppression_key in self._alert_suppression:
                if current_time - self._alert_suppression[suppression_key] < self._suppression_window:
                    return
            
            self._alert_suppression[suppression_key] = current_time
            
            self._alerts.append(alert)
            
            if len(self._alerts) > self._max_alerts:
                self._alerts = self._alerts[-self._max_alerts:]
            
            self._stats['alerts_generated'] += 1
            if alert.alert_level == AlertLevel.INFO:
                self._stats['alerts_info'] += 1
            elif alert.alert_level == AlertLevel.WARNING:
                self._stats['alerts_warning'] += 1
            elif alert.alert_level == AlertLevel.CRITICAL:
                self._stats['alerts_critical'] += 1
            elif alert.alert_level == AlertLevel.EMERGENCY:
                self._stats['alerts_emergency'] += 1
    
    def get_alerts(
        self, 
        level: Optional[AlertLevel] = None,
        clear: bool = False
    ) -> List[Alert]:
        """
        获取告警
        
        Args:
            level: 按级别过滤
            clear: 是否清除已获取的告警
            
        Returns:
            告警列表
        """
        with self._alerts_lock:
            if level:
                alerts = [a for a in self._alerts if a.alert_level == level]
            else:
                alerts = list(self._alerts)
            
            if clear:
                if level:
                    self._alerts = [a for a in self._alerts if a.alert_level != level]
                else:
                    self._alerts.clear()
            
            return alerts
    
    def get_alerts_as_dicts(self, **kwargs) -> List[Dict[str, Any]]:
        """获取告警为字典格式"""
        return [a.to_dict() for a in self.get_alerts(**kwargs)]
    
    def _calculate_validity(
        self,
        issues: List[Dict[str, Any]],
        corrections: List[Dict[str, Any]],
        total_fields: int
    ) -> ValidityMarker:
        """
        计算数据有效性标记
        
        Args:
            issues: 问题列表
            corrections: 修正列表
            total_fields: 总字段数
            
        Returns:
            有效性标记
        """
        if not issues:
            if corrections:
                return ValidityMarker(
                    status=ValidityStatus.CORRECTED,
                    confidence=0.9,
                    issues=[],
                    corrections=corrections
                )
            return ValidityMarker(
                status=ValidityStatus.VALID,
                confidence=1.0,
                issues=[],
                corrections=[]
            )
        
        critical_issues = [i for i in issues if i.get('type') in ['type_mismatch', 'negative_value']]
        warning_issues = [i for i in issues if i not in critical_issues]
        
        if critical_issues:
            status = ValidityStatus.INVALID
            confidence = 0.1
        elif len(warning_issues) > total_fields / 2:
            status = ValidityStatus.SUSPICIOUS
            confidence = 0.3
        elif len(warning_issues) > 0:
            status = ValidityStatus.PARTIALLY_VALID
            confidence = 0.6
        else:
            status = ValidityStatus.VALID
            confidence = 0.95
        
        return ValidityMarker(
            status=status,
            confidence=confidence,
            issues=issues,
            corrections=corrections
        )
    
    def clean_single(
        self, 
        data: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        清洗单条数据
        
        Args:
            data: 原始数据
            
        Returns:
            (清洗后的数据, 清洗报告)
        """
        self._stats['total_records'] += 1
        
        sensor_id = data.get('sensor_id', 'unknown')
        sensor_type = data.get('sensor_type', 'unknown')
        
        timestamp_unix = data.get('timestamp_unix', time.time())
        try:
            hour = datetime.fromtimestamp(float(timestamp_unix)).hour
            self._stats_by_hour[hour]['total'] += 1
        except (TypeError, ValueError):
            pass
        
        self._stats_by_type[sensor_type]['total'] += 1
        
        report = {
            'original': data.copy(),
            'timestamp': datetime.now().isoformat(),
            'sensor_id': sensor_id,
            'sensor_type': sensor_type,
            'validation': {
                'passed': True,
                'issues': [],
                'alerts': []
            },
            'outlier_detection': {
                'detected': False,
                'count': 0,
                'details': []
            },
            'missing_handling': {
                'handled': [],
                'dropped': [],
                'filled': []
            },
            'validity_marker': None
        }
        
        cleaned_data = data.copy()
        
        all_issues: List[Dict[str, Any]] = []
        all_corrections: List[Dict[str, Any]] = []
        
        ts_value = data.get('timestamp_unix') or data.get('timestamp')
        if ts_value is not None:
            context = {'sensor_id': sensor_id, 'sensor_type': sensor_type}
            ts_valid, ts_alert = self.validation_engine.validate_timestamp(ts_value, context)
            
            if not ts_valid:
                issue = {
                    'type': 'timestamp_error',
                    'value': ts_value,
                    'severity': 'warning'
                }
                all_issues.append(issue)
                report['validation']['issues'].append(issue)
                report['validation']['passed'] = False
                
                if ts_alert:
                    self._add_alert(ts_alert)
                    report['validation']['alerts'].append(ts_alert.to_dict())
                    self._stats['timestamp_errors'] += 1
        
        if 'data' in cleaned_data:
            sensor_data = cleaned_data['data'].copy()
            total_fields = len(sensor_data)
            
            for field_name, value in list(sensor_data.items()):
                self._stats['fields_processed'] += 1
                
                context = {
                    'sensor_id': sensor_id,
                    'sensor_type': sensor_type,
                    'field_name': field_name,
                    'sensor_data': sensor_data
                }
                
                if self._is_missing(value):
                    handle_result = self.fill_value
                    handle_details = {
                        'field': field_name,
                        'action': self.handle_missing,
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    self._stats['missing_values'] += 1
                    self._stats['missing_handled'] += 1
                    
                    if self.handle_missing == 'drop':
                        self._stats['missing_dropped'] += 1
                        handle_details['result'] = 'dropped'
                        del sensor_data[field_name]
                        report['missing_handling']['dropped'].append(field_name)
                    else:
                        self._stats['missing_filled'] += 1
                        handle_details['fill_value'] = handle_result
                        handle_details['result'] = 'filled'
                        sensor_data[field_name] = handle_result
                        report['missing_handling']['filled'].append({
                            'field': field_name,
                            'value': handle_result
                        })
                    
                    report['missing_handling']['handled'].append(handle_details)
                    all_corrections.append(handle_details)
                    
                    issue = {
                        'type': 'missing_value',
                        'field': field_name,
                        'action': handle_details['action']
                    }
                    all_issues.append(issue)
                    continue
                
                is_valid, field_issues, field_alert = self.validation_engine.validate_field(
                    value, field_name, sensor_type, context
                )
                
                if not is_valid:
                    all_issues.extend(field_issues)
                    report['validation']['issues'].extend(field_issues)
                    report['validation']['passed'] = False
                    
                    if field_alert:
                        self._add_alert(field_alert)
                        report['validation']['alerts'].append(field_alert.to_dict())
                
                check_value = context.get('_converted_value', value)
                
                if isinstance(check_value, (int, float)) and not math.isnan(float(check_value)):
                    key = f"{sensor_id}:{field_name}"
                    self.outlier_detector.update_history(key, float(check_value))
                    
                    is_outlier, outlier_details = self.outlier_detector.detect(
                        float(check_value), key, field_name=field_name, sensor_type=sensor_type
                    )
                    
                    if is_outlier:
                        report['outlier_detection']['detected'] = True
                        report['outlier_detection']['count'] += 1
                        report['outlier_detection']['details'].extend(outlier_details)
                        
                        self._stats['outliers_detected'] += 1
                        for d in outlier_details:
                            method = d.get('method')
                            if method == 'fixed_threshold':
                                self._stats['outliers_threshold'] += 1
                            elif method == 'three_sigma':
                                self._stats['outliers_3sigma'] += 1
                            elif method == 'iqr':
                                self._stats['outliers_iqr'] += 1
                        
                        outlier_alert = self.outlier_detector.create_alert(
                            float(check_value), key, sensor_id, field_name, outlier_details
                        )
                        self._add_alert(outlier_alert)
                        
                        issue = {
                            'type': 'outlier',
                            'field': field_name,
                            'value': float(check_value),
                            'details': outlier_details
                        }
                        all_issues.append(issue)
            
            logical_valid, logical_issues, logical_alerts = self.validation_engine.validate_logical(
                sensor_data, sensor_type, {'sensor_id': sensor_id}
            )
            
            if not logical_valid:
                all_issues.extend(logical_issues)
                report['validation']['issues'].extend(logical_issues)
                report['validation']['passed'] = False
                
                for alert in logical_alerts:
                    self._add_alert(alert)
                    report['validation']['alerts'].append(alert.to_dict())
                    self._stats['logical_errors'] += 1
            
            cleaned_data['data'] = sensor_data
            
            validity_marker = self._calculate_validity(all_issues, all_corrections, total_fields)
            report['validity_marker'] = validity_marker.to_dict()
            
            if validity_marker.status == ValidityStatus.VALID:
                self._stats['valid_records'] += 1
                self._stats_by_type[sensor_type]['valid'] += 1
                self._stats['validation_passed'] += 1
            elif validity_marker.status == ValidityStatus.CORRECTED:
                self._stats['corrected_records'] += 1
                self._stats['valid_records'] += 1
            elif validity_marker.status == ValidityStatus.INVALID:
                self._stats['invalid_records'] += 1
                self._stats_by_type[sensor_type]['invalid'] += 1
                self._stats['validation_failed'] += 1
            elif validity_marker.status == ValidityStatus.SUSPICIOUS:
                self._stats['suspicious_records'] += 1
                self._stats['validation_failed'] += 1
            
            if all_issues:
                self._stats_by_hour[hour]['issues'] += len(all_issues)
            else:
                self._stats_by_hour[hour]['valid'] += 1
        
        cleaned_data['_validity'] = report['validity_marker']
        
        return cleaned_data, report
    
    def clean_batch(
        self,
        data_list: List[Dict[str, Any]],
        perform_interpolation: bool = True
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """
        批量清洗数据
        
        Args:
            data_list: 数据列表
            perform_interpolation: 是否执行批量插值
            
        Returns:
            (清洗后的数据列表, 清洗报告列表, 批量统计)
        """
        if self.remove_duplicates:
            data_list, duplicates = self._remove_duplicates_batch(data_list)
        
        cleaned_list = []
        reports = []
        
        for data in data_list:
            cleaned, report = self.clean_single(data)
            cleaned_list.append(cleaned)
            reports.append(report)
        
        if perform_interpolation:
            cleaned_list, interpolation_details = self._interpolate_batch(cleaned_list)
            for det in interpolation_details:
                self._stats['interpolations_performed'] += len(det.get('corrections', []))
        
        batch_stats = {
            'total': len(data_list),
            'valid': self._stats['valid_records'],
            'invalid': self._stats['invalid_records'],
            'suspicious': self._stats['suspicious_records'],
            'corrected': self._stats['corrected_records'],
            'outliers_detected': self._stats['outliers_detected'],
            'missing_handled': self._stats['missing_handled'],
            'alerts_generated': self._stats['alerts_generated']
        }
        
        return cleaned_list, reports, batch_stats
    
    def _remove_duplicates_batch(
        self,
        data_list: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        批量去重
        
        Args:
            data_list: 数据列表
            
        Returns:
            (去重后的数据列表, 被去除的重复数据列表)
        """
        if not self.remove_duplicates:
            return data_list, []
        
        seen = set()
        unique_data = []
        duplicates = []
        
        for data in data_list:
            key_parts = []
            for key_field in self.duplicate_keys:
                key_value = data.get(key_field)
                if key_value is not None:
                    key_parts.append(str(key_value))
                else:
                    key_parts.append('')
            
            identifier = '|'.join(key_parts)
            
            if identifier not in seen:
                seen.add(identifier)
                unique_data.append(data)
            else:
                duplicates.append(data)
                self._stats['duplicates_found'] += 1
                self._stats['duplicates_removed'] += 1
                
                alert = Alert(
                    timestamp=datetime.now().isoformat(),
                    alert_level=AlertLevel.INFO,
                    anomaly_type=AnomalyType.DUPLICATE,
                    sensor_id=data.get('sensor_id', 'unknown'),
                    field_name=None,
                    value=None,
                    expected_range=None,
                    message=f"检测到重复数据，已去除",
                    metadata={'duplicate_key': identifier}
                )
                self._add_alert(alert)
        
        return unique_data, duplicates
    
    def _interpolate_batch(
        self,
        data_list: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        批量插值处理
        
        Args:
            data_list: 数据列表
            
        Returns:
            (处理后的数据列表, 插值详情列表)
        """
        if len(data_list) < 2:
            return data_list, []
        
        method = InterpolationMethod(self.config.get('interpolation', {}).get('default_method', 'time_weighted'))
        
        return self.interpolator.interpolate_batch(data_list, method=method)
    
    def validate_cleaned_data(
        self,
        cleaned_data: Dict[str, Any],
        original_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        验证清洗后的数据质量
        
        Args:
            cleaned_data: 清洗后的数据
            original_data: 原始数据（可选）
            
        Returns:
            验证结果
        """
        validation = {
            'passed': True,
            'checks': [],
            'issues': []
        }
        
        sensor_data = cleaned_data.get('data', {})
        validity = cleaned_data.get('_validity', {})
        
        check = {
            'name': 'validity_status_check',
            'status': 'PASS',
            'message': f"数据有效性状态: {validity.get('status', 'unknown')}"
        }
        
        if validity.get('status') in ['invalid', 'suspicious']:
            check['status'] = 'FAIL'
            check['message'] = f"数据有效性异常: {validity.get('status')}"
            validation['issues'].append({
                'type': 'validity_issue',
                'status': validity.get('status'),
                'issues': validity.get('issues', [])
            })
            validation['passed'] = False
        
        validation['checks'].append(check)
        
        for field_name, value in sensor_data.items():
            if self._is_missing(value):
                check = {
                    'name': f'missing_value_{field_name}',
                    'status': 'FAIL',
                    'message': f"字段 {field_name} 仍存在缺失值"
                }
                validation['checks'].append(check)
                validation['issues'].append({'type': 'missing_after_clean', 'field': field_name})
                validation['passed'] = False
                continue
            
            if isinstance(value, (int, float)) and not math.isnan(float(value)):
                if float(value) < 0:
                    field_rules = self.validation_rules.get(
                        cleaned_data.get('sensor_type', ''), {}
                    ).get(field_name, {})
                    
                    if not field_rules.get('allow_negative', True):
                        check = {
                            'name': f'negative_value_{field_name}',
                            'status': 'FAIL',
                            'message': f"字段 {field_name} 为负值: {value}"
                        }
                        validation['checks'].append(check)
                        validation['issues'].append({
                            'type': 'negative_after_clean',
                            'field': field_name,
                            'value': value
                        })
                        validation['passed'] = False
        
        if original_data:
            orig_data = original_data.get('data', {})
            for field_name in set(list(sensor_data.keys()) + list(orig_data.keys())):
                orig_val = orig_data.get(field_name)
                cleaned_val = sensor_data.get(field_name)
                
                if self._is_missing(orig_val) and not self._is_missing(cleaned_val):
                    check = {
                        'name': f'correction_{field_name}',
                        'status': 'INFO',
                        'message': f"字段 {field_name} 已修正: {orig_val} -> {cleaned_val}"
                    }
                    validation['checks'].append(check)
        
        return validation
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取清洗统计信息
        
        Returns:
            统计信息字典
        """
        stats_copy = self._stats.copy()
        
        stats_copy['by_type'] = {k: dict(v) for k, v in self._stats_by_type.items()}
        stats_copy['by_hour'] = {k: dict(v) for k, v in self._stats_by_hour.items()}
        
        if stats_copy['total_records'] > 0:
            stats_copy['valid_rate'] = stats_copy['valid_records'] / stats_copy['total_records']
            stats_copy['invalid_rate'] = stats_copy['invalid_records'] / stats_copy['total_records']
        else:
            stats_copy['valid_rate'] = 0.0
            stats_copy['invalid_rate'] = 0.0
        
        stats_copy['outlier_detector_stats'] = self.outlier_detector.get_statistics()
        stats_copy['interpolator_stats'] = self.interpolator.get_statistics()
        
        return stats_copy
    
    def reset_statistics(self) -> None:
        """重置统计信息"""
        self._init_statistics()
        self.outlier_detector.reset_statistics()
        self.interpolator.reset_statistics()
    
    def clear_history(self) -> None:
        """清除历史数据"""
        self.outlier_detector.clear_history()
    
    def get_config(self) -> Dict[str, Any]:
        """
        获取当前配置
        
        Returns:
            配置字典
        """
        return {
            'config': self.config,
            'validation_rules': self.validation_rules,
            'outlier_thresholds': self.outlier_thresholds,
            'handle_missing': self.handle_missing,
            'fill_value': self.fill_value,
            'remove_duplicates': self.remove_duplicates,
            'duplicate_keys': self.duplicate_keys,
            'enable_type_check': self.enable_type_check,
            'enable_range_check': self.enable_range_check,
            'enable_logical_check': self.enable_logical_check,
            'enable_timestamp_check': self.enable_timestamp_check,
            'suppression_window': self._suppression_window,
            'max_alerts': self._max_alerts
        }
