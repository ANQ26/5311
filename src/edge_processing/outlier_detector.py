"""
异常检测模块

提供多种异常值检测方法：
1. 固定阈值检测
2. 3σ原则检测
3. 四分位数法（IQR）检测
4. 组合检测
"""

import logging
import math
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from collections import deque, defaultdict

import numpy as np

from .types import Alert, AlertLevel, AnomalyType, OutlierDetectionResult


class OutlierDetector:
    """
    异常值检测器
    
    支持多种检测方法，并提供历史数据管理和缓存机制
    """
    
    # 固定异常阈值配置（默认）
    DEFAULT_THRESHOLDS = {
        'electricity.voltage': {'min': 190.0, 'max': 250.0},
        'electricity.current': {'max': 500.0},
        'temperature': {'min': -10.0, 'max': 45.0},
        'humidity': {'min': 10.0, 'max': 95.0}
    }
    
    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化异常检测器
        
        Args:
            config: 配置字典
                - methods: 检测方法列表，默认 ['three_sigma', 'iqr']
                - combination_strategy: 'any' 或 'all'，默认 'any'
                - sigma_threshold: 3σ阈值，默认 3.0
                - iqr_factor: IQR因子，默认 1.5
                - fixed_thresholds: 固定阈值配置
                - window_size: 历史数据窗口大小，默认 100
                - cache_ttl: 统计缓存有效期（秒），默认 60
        """
        self.config = config or {}
        
        # 检测方法配置
        self.methods = self.config.get('methods', ['three_sigma', 'iqr'])
        self.combination_strategy = self.config.get('combination_strategy', 'any')  # 'any' 或 'all'
        
        # 3σ配置
        self.sigma_threshold = self.config.get('sigma_threshold', 3.0)
        
        # IQR配置
        self.iqr_factor = self.config.get('iqr_factor', 1.5)
        
        # 固定阈值
        self.fixed_thresholds = self.config.get('fixed_thresholds', self.DEFAULT_THRESHOLDS.copy())
        
        # 历史数据窗口
        self._window_size = self.config.get('window_size', 100)
        self._history_windows: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=self._window_size)
        )
        
        # 统计缓存
        self._stats_cache: Dict[str, Dict[str, float]] = {}
        self._cache_validity: Dict[str, float] = {}
        self._cache_ttl = self.config.get('cache_ttl', 60)  # 秒
        
        # 统计信息
        self._stats = {
            'total_checks': 0,
            'outliers_detected': 0,
            'by_method': {
                'fixed_threshold': 0,
                'three_sigma': 0,
                'iqr': 0
            }
        }
        
        self.logger = logging.getLogger("outlier_detector")
    
    def update_history(self, key: str, value: float) -> None:
        """
        更新历史数据窗口
        
        Args:
            key: 标识键（如 sensor_id:field_name）
            value: 数值
        """
        if isinstance(value, (int, float)) and not math.isnan(value):
            self._history_windows[key].append(value)
            # 使缓存失效
            if key in self._cache_validity:
                del self._cache_validity[key]
    
    def _get_statistics(self, key: str) -> Optional[Dict[str, float]]:
        """
        获取历史数据的统计量（带缓存）
        
        Args:
            key: 标识键
            
        Returns:
            统计字典或None（历史数据不足时）
        """
        current_time = time.time()
        
        # 检查缓存是否有效
        if key in self._cache_validity:
            if current_time - self._cache_validity[key] < self._cache_ttl:
                return self._stats_cache.get(key)
        
        history = self._history_windows.get(key, [])
        if len(history) < 10:  # 至少需要10个数据点
            return None
        
        values = np.array(list(history))
        
        # 计算统计量
        stats = {
            'mean': float(np.mean(values)),
            'std': float(np.std(values)),
            'min': float(np.min(values)),
            'max': float(np.max(values)),
            'median': float(np.median(values)),
            'q25': float(np.percentile(values, 25)),
            'q75': float(np.percentile(values, 75)),
            'count': len(values)
        }
        
        # 计算IQR
        stats['iqr'] = stats['q75'] - stats['q25']
        
        # 3σ范围
        stats['sigma_lower'] = stats['mean'] - self.sigma_threshold * stats['std']
        stats['sigma_upper'] = stats['mean'] + self.sigma_threshold * stats['std']
        
        # IQR范围
        stats['iqr_lower'] = stats['q25'] - self.iqr_factor * stats['iqr']
        stats['iqr_upper'] = stats['q75'] + self.iqr_factor * stats['iqr']
        
        # 更新缓存
        self._stats_cache[key] = stats
        self._cache_validity[key] = current_time
        
        return stats
    
    def detect_fixed_threshold(
        self, 
        value: float, 
        field_name: str,
        sensor_type: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        固定阈值检测
        
        Args:
            value: 要检测的值
            field_name: 数据点名称
            sensor_type: 传感器类型（可选）
            
        Returns:
            (是否异常, 检测详情)
        """
        # 查找适用的阈值
        threshold_key = f"{sensor_type}.{field_name}" if sensor_type else field_name
        thresholds = self.fixed_thresholds.get(threshold_key)
        
        if not thresholds:
            # 尝试通用阈值
            thresholds = self.fixed_thresholds.get(field_name)
        
        if not thresholds:
            # 没有配置阈值，不检测
            return False, {
                'method': 'fixed_threshold',
                'result': 'no_threshold_configured',
                'is_outlier': False
            }
        
        min_val = thresholds.get('min')
        max_val = thresholds.get('max')
        
        details = {
            'method': 'fixed_threshold',
            'thresholds': thresholds,
            'value': value
        }
        
        issues = []
        is_outlier = False
        
        if min_val is not None and value < min_val:
            issues.append(f"低于阈值下限 {min_val}")
            details['issue'] = 'below_min'
            details['limit'] = min_val
            is_outlier = True
        
        if max_val is not None and value > max_val:
            issues.append(f"高于阈值上限 {max_val}")
            details['issue'] = 'above_max'
            details['limit'] = max_val
            is_outlier = True
        
        details['is_outlier'] = is_outlier
        details['issues'] = issues
        
        if is_outlier:
            self._stats['by_method']['fixed_threshold'] += 1
        
        return is_outlier, details
    
    def detect_three_sigma(
        self, 
        value: float, 
        key: str
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        3σ原则检测
        
        Args:
            value: 要检测的值
            key: 历史数据键（如 sensor_id:field_name）
            
        Returns:
            (是否异常, 检测详情)
        """
        stats = self._get_statistics(key)
        
        details = {
            'method': 'three_sigma',
            'sigma_threshold': self.sigma_threshold
        }
        
        if not stats:
            details['result'] = 'insufficient_history'
            details['is_outlier'] = False
            return False, details
        
        details.update({
            'mean': stats['mean'],
            'std': stats['std'],
            'lower_bound': stats['sigma_lower'],
            'upper_bound': stats['sigma_upper'],
            'sample_count': stats['count'],
            'value': value
        })
        
        # 处理零标准差的情况
        if stats['std'] == 0:
            details['result'] = 'zero_std_dev'
            # 所有值相同，当前值不同则为异常
            is_outlier = not math.isclose(value, stats['mean'], rel_tol=1e-9)
            details['is_outlier'] = is_outlier
            if is_outlier:
                self._stats['by_method']['three_sigma'] += 1
            return is_outlier, details
        
        # 计算Z-score
        z_score = abs((value - stats['mean']) / stats['std'])
        details['z_score'] = z_score
        
        is_outlier = z_score > self.sigma_threshold
        details['is_outlier'] = is_outlier
        
        if is_outlier:
            self._stats['by_method']['three_sigma'] += 1
        
        return is_outlier, details
    
    def detect_iqr(
        self, 
        value: float, 
        key: str
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        四分位数法（IQR）检测
        
        Args:
            value: 要检测的值
            key: 历史数据键
            
        Returns:
            (是否异常, 检测详情)
        """
        stats = self._get_statistics(key)
        
        details = {
            'method': 'iqr',
            'iqr_factor': self.iqr_factor
        }
        
        if not stats:
            details['result'] = 'insufficient_history'
            details['is_outlier'] = False
            return False, details
        
        details.update({
            'median': stats['median'],
            'q25': stats['q25'],
            'q75': stats['q75'],
            'iqr': stats['iqr'],
            'lower_bound': stats['iqr_lower'],
            'upper_bound': stats['iqr_upper'],
            'sample_count': stats['count'],
            'value': value
        })
        
        # IQR为零的情况
        if stats['iqr'] == 0:
            details['result'] = 'zero_iqr'
            # 使用四分位数值作为判断
            is_outlier = value < stats['q25'] or value > stats['q75']
            details['is_outlier'] = is_outlier
            if is_outlier:
                self._stats['by_method']['iqr'] += 1
            return is_outlier, details
        
        is_outlier = value < stats['iqr_lower'] or value > stats['iqr_upper']
        details['is_outlier'] = is_outlier
        
        if is_outlier:
            self._stats['by_method']['iqr'] += 1
        
        return is_outlier, details
    
    def detect(
        self,
        value: float,
        key: str,
        field_name: Optional[str] = None,
        sensor_type: Optional[str] = None,
        methods: Optional[List[str]] = None
    ) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        综合异常检测
        
        Args:
            value: 要检测的值
            key: 历史数据键
            field_name: 数据点名称（用于固定阈值）
            sensor_type: 传感器类型（用于固定阈值）
            methods: 使用的检测方法，默认使用初始化配置
            
        Returns:
            (是否异常, 各方法检测详情列表)
        """
        self._stats['total_checks'] += 1
        
        if methods is None:
            methods = self.methods
        
        results = []
        outlier_flags = []
        
        for method in methods:
            if method == 'fixed_threshold' and field_name:
                is_outlier, details = self.detect_fixed_threshold(value, field_name, sensor_type)
            elif method == 'three_sigma':
                is_outlier, details = self.detect_three_sigma(value, key)
            elif method == 'iqr':
                is_outlier, details = self.detect_iqr(value, key)
            else:
                continue
            
            results.append(details)
            outlier_flags.append(is_outlier)
        
        if not outlier_flags:
            return False, [{'method': 'none', 'result': 'no_methods_applied', 'is_outlier': False}]
        
        # 组合判断
        if self.combination_strategy == 'all':
            is_outlier = all(outlier_flags)
        else:  # 'any'
            is_outlier = any(outlier_flags)
        
        if is_outlier:
            self._stats['outliers_detected'] += 1
        
        return is_outlier, results
    
    def get_outlier_bounds(
        self,
        key: str,
        method: str = 'three_sigma'
    ) -> Optional[Tuple[float, float]]:
        """
        获取异常边界值
        
        Args:
            key: 历史数据键
            method: 检测方法 ('three_sigma', 'iqr', 'min_max')
            
        Returns:
            (下限, 上限) 或 None
        """
        stats = self._get_statistics(key)
        if not stats:
            return None
        
        if method == 'three_sigma':
            return (stats['sigma_lower'], stats['sigma_upper'])
        elif method == 'iqr':
            return (stats['iqr_lower'], stats['iqr_upper'])
        else:  # min_max
            return (stats['min'], stats['max'])
    
    def create_alert(
        self,
        value: float,
        key: str,
        sensor_id: str,
        field_name: str,
        detection_details: List[Dict[str, Any]]
    ) -> Alert:
        """
        创建异常告警
        
        Args:
            value: 异常值
            key: 历史数据键
            sensor_id: 传感器ID
            field_name: 字段名
            detection_details: 检测详情
            
        Returns:
            Alert 实例
        """
        # 获取边界值
        bounds = self.get_outlier_bounds(key)
        
        # 确定主要异常类型
        anomaly_type = AnomalyType.THREE_SIGMA_OUTLIER
        for detail in detection_details:
            method = detail.get('method')
            if method == 'fixed_threshold':
                anomaly_type = AnomalyType.THRESHOLD_VIOLATION
                break
            elif method == 'iqr':
                anomaly_type = AnomalyType.IQR_OUTLIER
        
        return Alert(
            timestamp=datetime.now().isoformat(),
            alert_level=AlertLevel.WARNING,
            anomaly_type=anomaly_type,
            sensor_id=sensor_id,
            field_name=field_name,
            value=value,
            expected_range=bounds,
            message=f"检测到异常值: {value}",
            metadata={'detection_details': detection_details}
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取检测统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'total_checks': self._stats['total_checks'],
            'outliers_detected': self._stats['outliers_detected'],
            'outlier_rate': (
                self._stats['outliers_detected'] / self._stats['total_checks']
                if self._stats['total_checks'] > 0
                else 0.0
            ),
            'by_method': self._stats['by_method'].copy(),
            'config': {
                'methods': self.methods,
                'combination_strategy': self.combination_strategy,
                'sigma_threshold': self.sigma_threshold,
                'iqr_factor': self.iqr_factor,
                'window_size': self._window_size
            },
            'active_windows': len(self._history_windows)
        }
    
    def reset_statistics(self) -> None:
        """重置统计信息"""
        self._stats = {
            'total_checks': 0,
            'outliers_detected': 0,
            'by_method': {
                'fixed_threshold': 0,
                'three_sigma': 0,
                'iqr': 0
            }
        }
    
    def clear_history(self) -> None:
        """清除历史数据"""
        self._history_windows.clear()
        self._stats_cache.clear()
        self._cache_validity.clear()
        self.logger.info("历史数据已清除")
    
    def get_window_status(self) -> Dict[str, int]:
        """
        获取所有历史数据窗口的状态
        
        Returns:
            各窗口的数据点数量
        """
        return {key: len(window) for key, window in self._history_windows.items()}
