"""
类型定义模块

定义枚举类、数据类和类型别名
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple


class ValidityStatus(Enum):
    """数据有效性状态枚举"""
    VALID = "valid"                    # 有效数据
    INVALID = "invalid"                # 无效数据（应丢弃）
    SUSPICIOUS = "suspicious"          # 可疑数据（需要人工确认）
    CORRECTED = "corrected"            # 已修正的数据（插值等方式）
    PARTIALLY_VALID = "partially_valid" # 部分字段有效


class AlertLevel(Enum):
    """告警级别枚举"""
    INFO = "info"          # 信息级别
    WARNING = "warning"    # 警告级别
    CRITICAL = "critical"  # 严重级别
    EMERGENCY = "emergency" # 紧急级别


class AnomalyType(Enum):
    """异常类型枚举"""
    THRESHOLD_VIOLATION = "threshold_violation"      # 阈值违规
    THREE_SIGMA_OUTLIER = "three_sigma_outlier"      # 3σ异常
    IQR_OUTLIER = "iqr_outlier"                      # 四分位数异常
    NEGATIVE_ENERGY = "negative_energy"              # 负能耗
    LOGICAL_INCONSISTENCY = "logical_inconsistency"  # 逻辑不一致
    TYPE_MISMATCH = "type_mismatch"                  # 类型不匹配
    FORMAT_ERROR = "format_error"                    # 格式错误
    TIMESTAMP_ERROR = "timestamp_error"              # 时间戳错误
    DUPLICATE = "duplicate"                          # 重复数据
    MISSING_VALUE = "missing_value"                  # 缺失值
    OUT_OF_RANGE = "out_of_range"                    # 超出范围


class InterpolationMethod(Enum):
    """插值方法枚举"""
    LINEAR = "linear"                    # 线性插值
    TIME_WEIGHTED = "time_weighted"      # 时间加权插值
    NEAREST = "nearest"                  # 最近邻插值
    SPLINE = "spline"                    # 样条插值
    FORWARD_FILL = "forward_fill"        # 前向填充
    BACKWARD_FILL = "backward_fill"      # 后向填充
    CAMPUS_PATTERN = "campus_pattern"    # 校园时序特征插值


@dataclass
class Alert:
    """告警数据类"""
    timestamp: str
    alert_level: AlertLevel
    anomaly_type: AnomalyType
    sensor_id: str
    field_name: Optional[str]
    value: Any
    expected_range: Optional[Tuple[float, float]]
    message: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp,
            'alert_level': self.alert_level.value,
            'anomaly_type': self.anomaly_type.value,
            'sensor_id': self.sensor_id,
            'field_name': self.field_name,
            'value': self.value,
            'expected_range': self.expected_range,
            'message': self.message,
            'metadata': self.metadata
        }


@dataclass
class ValidityMarker:
    """数据有效性标记"""
    status: ValidityStatus
    confidence: float  # 置信度 0.0 - 1.0
    issues: List[Dict[str, Any]] = field(default_factory=list)
    corrections: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'status': self.status.value,
            'confidence': self.confidence,
            'issues': self.issues,
            'corrections': self.corrections
        }


@dataclass
class CleaningReport:
    """清洗报告数据类"""
    original: Dict[str, Any]
    cleaned: Dict[str, Any]
    timestamp: str
    sensor_id: str
    sensor_type: str
    
    # 验证结果
    validation_passed: bool = True
    validation_issues: List[Dict[str, Any]] = field(default_factory=list)
    validation_alerts: List[Dict[str, Any]] = field(default_factory=list)
    
    # 异常检测结果
    outliers_detected: int = 0
    outlier_details: List[Dict[str, Any]] = field(default_factory=list)
    
    # 缺失值处理结果
    missing_handled: List[Dict[str, Any]] = field(default_factory=list)
    missing_dropped: List[str] = field(default_factory=list)
    missing_filled: List[Dict[str, Any]] = field(default_factory=list)
    
    # 插值结果
    interpolations: List[Dict[str, Any]] = field(default_factory=list)
    
    # 有效性标记
    validity_marker: Optional[ValidityMarker] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'original': self.original,
            'cleaned': self.cleaned,
            'timestamp': self.timestamp,
            'sensor_id': self.sensor_id,
            'sensor_type': self.sensor_type,
            'validation': {
                'passed': self.validation_passed,
                'issues': self.validation_issues,
                'alerts': self.validation_alerts
            },
            'outlier_detection': {
                'detected_count': self.outliers_detected,
                'details': self.outlier_details
            },
            'missing_handling': {
                'handled': self.missing_handled,
                'dropped': self.missing_dropped,
                'filled': self.missing_filled
            },
            'interpolations': self.interpolations,
            'validity_marker': self.validity_marker.to_dict() if self.validity_marker else None
        }


# 类型别名
ValidationResult = Tuple[bool, List[Dict[str, Any]], Optional[Alert]]
OutlierDetectionResult = Tuple[bool, List[Dict[str, Any]], Optional[Alert]]
InterpolationResult = Tuple[float, Dict[str, Any]]
