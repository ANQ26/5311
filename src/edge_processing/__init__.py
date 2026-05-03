"""
边缘计算预处理模块

负责在边缘网关进行数据清洗、异常检测和数据聚合
"""

from .types import (
    ValidityStatus,
    AlertLevel,
    AnomalyType,
    InterpolationMethod,
    Alert,
    ValidityMarker,
    CleaningReport,
    ValidationResult,
    OutlierDetectionResult,
    InterpolationResult
)

from .validation import (
    ValidationRule,
    TypeValidationRule,
    RangeValidationRule,
    TimestampValidationRule,
    LogicalConsistencyRule,
    PowerConsistencyRule,
    NonNegativeRule,
    ValidationEngine
)

from .outlier_detector import OutlierDetector
from .interpolator import SmartInterpolator
from .data_cleaner import EnhancedDataCleaner

__all__ = [
    'ValidityStatus',
    'AlertLevel',
    'AnomalyType',
    'InterpolationMethod',
    'Alert',
    'ValidityMarker',
    'CleaningReport',
    'ValidationResult',
    'OutlierDetectionResult',
    'InterpolationResult',
    'ValidationRule',
    'TypeValidationRule',
    'RangeValidationRule',
    'TimestampValidationRule',
    'LogicalConsistencyRule',
    'PowerConsistencyRule',
    'NonNegativeRule',
    'ValidationEngine',
    'OutlierDetector',
    'SmartInterpolator',
    'EnhancedDataCleaner'
]
