"""
数据校验模块

提供完整的数据校验规则和机制
"""

import logging
import math
import time
from typing import Dict, Any, List, Optional, Tuple, Callable
from datetime import datetime
from abc import ABC, abstractmethod

from .types import Alert, AlertLevel, AnomalyType, ValidationResult


class ValidationRule(ABC):
    """校验规则基类"""
    
    def __init__(self, name: str, severity: AlertLevel = AlertLevel.WARNING):
        self.name = name
        self.severity = severity
        self.logger = logging.getLogger(f"validation.{name}")
    
    @abstractmethod
    def validate(self, value: Any, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        校验值
        
        Args:
            value: 要校验的值
            context: 上下文信息（sensor_id, field_name等）
            
        Returns:
            Tuple[bool, Optional[str]]: (是否有效, 错误消息)
        """
        pass
    
    def create_alert(
        self, 
        value: Any, 
        context: Dict[str, Any], 
        message: str,
        anomaly_type: Optional[AnomalyType] = None,
        expected_range: Optional[Tuple[float, float]] = None
    ) -> Alert:
        """创建告警"""
        return Alert(
            timestamp=datetime.now().isoformat(),
            alert_level=self.severity,
            anomaly_type=anomaly_type or self._get_anomaly_type(),
            sensor_id=context.get('sensor_id', 'unknown'),
            field_name=context.get('field_name'),
            value=value,
            expected_range=expected_range,
            message=message,
            metadata={'rule': self.name}
        )
    
    @abstractmethod
    def _get_anomaly_type(self) -> AnomalyType:
        """获取异常类型"""
        pass


class TypeValidationRule(ValidationRule):
    """类型校验规则"""
    
    def __init__(
        self, 
        expected_types: Tuple[type, ...], 
        allow_conversion: bool = True,
        severity: AlertLevel = AlertLevel.CRITICAL
    ):
        super().__init__("type_validation", severity)
        self.expected_types = expected_types
        self.allow_conversion = allow_conversion
    
    def validate(self, value: Any, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        if isinstance(value, self.expected_types):
            return True, None
        
        # 尝试数值转换
        if self.allow_conversion and isinstance(value, str):
            try:
                # 检查是否应该转换为int或float
                if int in self.expected_types and '.' not in value:
                    converted_value = int(value)
                    context['_converted_value'] = converted_value
                    context['_converted_from'] = 'str'
                    return True, None
                elif float in self.expected_types:
                    converted_value = float(value)
                    context['_converted_value'] = converted_value
                    context['_converted_from'] = 'str'
                    return True, None
            except (ValueError, TypeError):
                pass
        
        return False, f"类型不匹配: 期望 {self.expected_types}, 实际 {type(value)}"
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.TYPE_MISMATCH


class RangeValidationRule(ValidationRule):
    """范围校验规则"""
    
    def __init__(
        self, 
        min_value: Optional[float] = None, 
        max_value: Optional[float] = None,
        allow_negative: bool = True,
        severity: AlertLevel = AlertLevel.WARNING
    ):
        super().__init__("range_validation", severity)
        self.min_value = min_value
        self.max_value = max_value
        self.allow_negative = allow_negative
    
    def validate(self, value: Any, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        try:
            num_value = float(value)
        except (TypeError, ValueError):
            return False, f"无法转换为数值: {value}"
        
        # 检查负值
        if not self.allow_negative and num_value < 0:
            return False, f"负值不允许: {num_value}"
        
        # 检查最小值
        if self.min_value is not None and num_value < self.min_value:
            return False, f"低于最小值 {self.min_value}: {num_value}"
        
        # 检查最大值
        if self.max_value is not None and num_value > self.max_value:
            return False, f"高于最大值 {self.max_value}: {num_value}"
        
        return True, None
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.OUT_OF_RANGE


class TimestampValidationRule(ValidationRule):
    """时间戳校验规则"""
    
    def __init__(
        self, 
        max_future_seconds: float = 300,  # 允许的未来时间（秒）
        max_past_days: float = 365,         # 允许的历史时间（天）
        severity: AlertLevel = AlertLevel.WARNING
    ):
        super().__init__("timestamp_validation", severity)
        self.max_future_seconds = max_future_seconds
        self.max_past_seconds = max_past_days * 86400
    
    def validate(self, value: Any, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        import time
        current_time = time.time()
        
        try:
            timestamp = self._parse_timestamp(value)
        except Exception as e:
            return False, f"时间戳解析异常: {e}"
        
        # 检查未来时间
        if timestamp > current_time + self.max_future_seconds:
            future_seconds = timestamp - current_time
            return False, f"时间戳在未来 {future_seconds:.1f} 秒，超过允许的 {self.max_future_seconds} 秒"
        
        # 检查历史时间
        if timestamp < current_time - self.max_past_seconds:
            past_days = (current_time - timestamp) / 86400
            return False, f"时间戳过于久远，距今 {past_days:.1f} 天"
        
        return True, None
    
    def _parse_timestamp(self, value: Any) -> float:
        """解析时间戳"""
        import time
        
        if isinstance(value, (int, float)):
            return float(value)
        elif isinstance(value, str):
            # 尝试解析ISO格式
            try:
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                return dt.timestamp()
            except ValueError:
                # 尝试直接转换为浮点数
                return float(value)
        else:
            raise ValueError(f"无法解析的时间戳类型: {type(value)}")
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.TIMESTAMP_ERROR


class LogicalConsistencyRule(ValidationRule):
    """逻辑一致性校验规则"""
    
    def __init__(
        self, 
        check_function: Callable[[Any, Dict[str, Any]], bool],
        description: str,
        severity: AlertLevel = AlertLevel.WARNING
    ):
        super().__init__("logical_consistency", severity)
        self.check_function = check_function
        self.description = description
    
    def validate(self, value: Any, context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        try:
            if self.check_function(value, context):
                return True, None
            return False, f"逻辑不一致: {self.description}"
        except Exception as e:
            return False, f"逻辑校验异常: {e}"
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.LOGICAL_INCONSISTENCY


class PowerConsistencyRule(LogicalConsistencyRule):
    """功率一致性校验规则
    
    检查功率 ≈ 电压 × 电流 × 功率因数
    """
    
    def __init__(
        self,
        power_factor_min: float = 0.8,
        power_factor_max: float = 1.0,
        tolerance: float = 0.2,  # 允许20%的误差
        severity: AlertLevel = AlertLevel.WARNING
    ):
        self.power_factor_min = power_factor_min
        self.power_factor_max = power_factor_max
        self.tolerance = tolerance
        
        def check_power(value: Any, context: Dict[str, Any]) -> bool:
            sensor_data = context.get('sensor_data', {})
            voltage = sensor_data.get('voltage')
            current = sensor_data.get('current')
            power = value
            
            if voltage is None or current is None or power is None:
                return True  # 缺少数据，不进行校验
            
            try:
                v = float(voltage)
                i = float(current)
                p = float(power)
                
                # 计算理论功率范围
                expected_min = v * i * self.power_factor_min * (1 - self.tolerance)
                expected_max = v * i * self.power_factor_max * (1 + self.tolerance)
                
                # 存储预期范围用于告警
                context['_expected_power_range'] = (expected_min, expected_max)
                
                return expected_min <= p <= expected_max
            except (TypeError, ValueError):
                return True
        
        super().__init__(
            check_function=check_power,
            description="功率值与电压电流计算值不一致",
            severity=severity
        )
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.LOGICAL_INCONSISTENCY


class NonNegativeRule(RangeValidationRule):
    """非负值校验规则（专门用于能耗等数据）"""
    
    def __init__(self, severity: AlertLevel = AlertLevel.CRITICAL):
        super().__init__(
            min_value=0.0,
            allow_negative=False,
            severity=severity
        )
    
    def _get_anomaly_type(self) -> AnomalyType:
        return AnomalyType.NEGATIVE_ENERGY


class ValidationEngine:
    """校验引擎
    
    管理多个校验规则并执行综合校验
    """
    
    # 校园传感器类型的默认校验规则配置
    DEFAULT_RULES_CONFIG = {
        'electricity': {
            'voltage': {
                'type': (int, float),
                'min': 180.0,
                'max': 260.0,
                'allow_negative': False
            },
            'current': {
                'type': (int, float),
                'min': 0.0,
                'max': 1000.0,
                'allow_negative': False
            },
            'power': {
                'type': (int, float),
                'min': 0.0,
                'max': 100000.0,
                'allow_negative': False
            },
            'energy': {
                'type': (int, float),
                'min': 0.0,
                'allow_negative': False
            }
        },
        'water': {
            'flow_rate': {
                'type': (int, float),
                'min': 0.0,
                'max': 100.0,
                'allow_negative': False
            },
            'total_volume': {
                'type': (int, float),
                'min': 0.0,
                'allow_negative': False
            },
            'pressure': {
                'type': (int, float),
                'min': 0.0,
                'max': 1.0,
                'allow_negative': False
            }
        },
        'gas': {
            'flow_rate': {
                'type': (int, float),
                'min': 0.0,
                'max': 100.0,
                'allow_negative': False
            },
            'total_volume': {
                'type': (int, float),
                'min': 0.0,
                'allow_negative': False
            }
        },
        'temperature': {
            'temperature': {
                'type': (int, float),
                'min': -20.0,
                'max': 60.0
            }
        },
        'humidity': {
            'humidity': {
                'type': (int, float),
                'min': 0.0,
                'max': 100.0
            }
        },
        'occupancy': {
            'people_count': {
                'type': int,
                'min': 0,
                'max': 1000,
                'allow_negative': False
            }
        }
    }
    
    def __init__(
        self,
        rules_config: Optional[Dict[str, Any]] = None,
        enable_type_check: bool = True,
        enable_range_check: bool = True,
        enable_logical_check: bool = True,
        enable_timestamp_check: bool = True
    ):
        """
        初始化校验引擎
        
        Args:
            rules_config: 自定义校验规则配置
            enable_type_check: 是否启用类型校验
            enable_range_check: 是否启用范围校验
            enable_logical_check: 是否启用逻辑校验
            enable_timestamp_check: 是否启用时间戳校验
        """
        self.enable_type_check = enable_type_check
        self.enable_range_check = enable_range_check
        self.enable_logical_check = enable_logical_check
        self.enable_timestamp_check = enable_timestamp_check
        
        # 合并规则配置
        self.rules_config = self.DEFAULT_RULES_CONFIG.copy()
        if rules_config:
            self._deep_update(self.rules_config, rules_config)
        
        # 时间戳校验规则
        self.timestamp_rule = TimestampValidationRule()
        
        # 逻辑校验规则
        self.logical_rules = {
            'electricity': [PowerConsistencyRule()]
        }
        
        self.logger = logging.getLogger("validation_engine")
    
    def _deep_update(self, base: Dict, update: Dict) -> None:
        """深度更新字典"""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_update(base[key], value)
            else:
                base[key] = value
    
    def validate_timestamp(
        self,
        timestamp_value: Any,
        context: Dict[str, Any]
    ) -> Tuple[bool, Optional[Alert]]:
        """
        校验时间戳
        
        Args:
            timestamp_value: 时间戳值
            context: 上下文信息
            
        Returns:
            (是否有效, 告警)
        """
        if not self.enable_timestamp_check:
            return True, None
        
        is_valid, message = self.timestamp_rule.validate(timestamp_value, context)
        
        if not is_valid:
            alert = self.timestamp_rule.create_alert(
                value=timestamp_value,
                context=context,
                message=message or "时间戳校验失败"
            )
            return False, alert
        
        return True, None
    
    def validate_field(
        self,
        value: Any,
        field_name: str,
        sensor_type: str,
        context: Dict[str, Any]
    ) -> ValidationResult:
        """
        校验单个字段
        
        Args:
            value: 字段值
            field_name: 字段名
            sensor_type: 传感器类型
            context: 上下文信息
            
        Returns:
            (是否有效, 问题列表, 告警)
        """
        issues = []
        alert = None
        
        # 获取该字段的规则配置
        type_rules = self.rules_config.get(sensor_type, {})
        field_rules = type_rules.get(field_name, {})
        
        # 类型校验
        if self.enable_type_check and 'type' in field_rules:
            expected_types = field_rules['type']
            type_rule = TypeValidationRule(expected_types)
            
            is_valid, message = type_rule.validate(value, context)
            
            if not is_valid:
                issue = {
                    'type': 'type_mismatch',
                    'field': field_name,
                    'value': value,
                    'expected': str(expected_types),
                    'actual': str(type(value)),
                    'message': message
                }
                issues.append(issue)
                
                alert = type_rule.create_alert(
                    value=value,
                    context=context,
                    message=message
                )
                
                return False, issues, alert
        
        # 使用转换后的值进行后续校验
        check_value = context.get('_converted_value', value)
        
        # 范围校验
        if self.enable_range_check:
            min_val = field_rules.get('min')
            max_val = field_rules.get('max')
            allow_negative = field_rules.get('allow_negative', True)
            
            # 检查是否有非负值要求（特殊处理）
            if not allow_negative:
                try:
                    num_value = float(check_value)
                    if num_value < 0:
                        issue = {
                            'type': 'negative_value',
                            'field': field_name,
                            'value': num_value,
                            'message': f"负值不允许: {num_value}"
                        }
                        issues.append(issue)
                        
                        alert = Alert(
                            timestamp=datetime.now().isoformat(),
                            alert_level=AlertLevel.CRITICAL,
                            anomaly_type=AnomalyType.NEGATIVE_ENERGY,
                            sensor_id=context.get('sensor_id', 'unknown'),
                            field_name=field_name,
                            value=num_value,
                            expected_range=(0.0, None),
                            message=f"字段 {field_name} 为负值: {num_value}",
                            metadata=context
                        )
                        
                        return False, issues, alert
                except (TypeError, ValueError):
                    pass
            
            # 范围检查
            if min_val is not None or max_val is not None:
                range_rule = RangeValidationRule(
                    min_value=min_val,
                    max_value=max_val,
                    allow_negative=allow_negative
                )
                
                is_valid, message = range_rule.validate(check_value, context)
                
                if not is_valid:
                    # 确定是低于最小值还是高于最大值
                    try:
                        num_value = float(check_value)
                        issue_type = 'below_min' if (min_val is not None and num_value < min_val) else 'above_max'
                        
                        issue = {
                            'type': issue_type,
                            'field': field_name,
                            'value': num_value,
                            'min': min_val,
                            'max': max_val,
                            'message': message
                        }
                        issues.append(issue)
                        
                        alert = range_rule.create_alert(
                            value=num_value,
                            context=context,
                            message=message,
                            expected_range=(min_val, max_val)
                        )
                    except (TypeError, ValueError):
                        pass
        
        return len(issues) == 0, issues, alert
    
    def validate_logical(
        self,
        sensor_data: Dict[str, Any],
        sensor_type: str,
        context: Dict[str, Any]
    ) -> Tuple[bool, List[Dict[str, Any]], List[Alert]]:
        """
        逻辑一致性校验
        
        Args:
            sensor_data: 传感器数据
            sensor_type: 传感器类型
            context: 上下文信息
            
        Returns:
            (是否有效, 问题列表, 告警列表)
        """
        if not self.enable_logical_check:
            return True, [], []
        
        issues = []
        alerts = []
        
        # 获取该类型的逻辑规则
        rules = self.logical_rules.get(sensor_type, [])
        
        for rule in rules:
            # 准备上下文
            rule_context = context.copy()
            rule_context['sensor_data'] = sensor_data
            
            # 对于功率校验，需要传递power值
            if isinstance(rule, PowerConsistencyRule):
                power = sensor_data.get('power')
                if power is None:
                    continue
                
                is_valid, message = rule.validate(power, rule_context)
                
                if not is_valid:
                    expected_range = rule_context.get('_expected_power_range')
                    
                    issue = {
                        'type': 'power_inconsistency',
                        'voltage': sensor_data.get('voltage'),
                        'current': sensor_data.get('current'),
                        'power': power,
                        'expected_range': expected_range,
                        'message': message
                    }
                    issues.append(issue)
                    
                    alert = rule.create_alert(
                        value=power,
                        context=context,
                        message=message,
                        expected_range=expected_range
                    )
                    alerts.append(alert)
        
        return len(issues) == 0, issues, alerts
    
    def get_field_rules(self, sensor_type: str, field_name: str) -> Dict[str, Any]:
        """
        获取字段的校验规则配置
        
        Args:
            sensor_type: 传感器类型
            field_name: 字段名
            
        Returns:
            规则配置字典
        """
        return self.rules_config.get(sensor_type, {}).get(field_name, {})
