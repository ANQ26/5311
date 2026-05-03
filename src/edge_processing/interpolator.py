"""
智能插值模块

提供多种插值方法，并结合校园能耗时序特征：
1. 线性插值
2. 时间加权插值
3. 最近邻插值
4. 样条插值
5. 校园时序特征插值（工作日/周末模式）
"""

import logging
import math
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from collections import defaultdict

import numpy as np
try:
    from scipy import interpolate
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    interpolate = None

from .types import InterpolationMethod, InterpolationResult


class SmartInterpolator:
    """
    智能插值器
    
    支持多种插值方法，并结合校园能耗时序特征进行优化
    """
    
    # 校园能耗典型模式（每小时的权重系数）
    # 工作日：0-6点低，7-9点上升，10-17点高，18-21点中，22-24点低
    # 周末：整体较低，午间略高
    
    WEEKDAY_PATTERN = [
        0.2, 0.15, 0.1, 0.1, 0.1, 0.15,   # 0-5点
        0.3, 0.6, 0.8, 0.9, 0.95, 1.0,     # 6-11点
        1.0, 0.95, 0.9, 0.85, 0.8, 0.75,   # 12-17点
        0.7, 0.65, 0.5, 0.3, 0.2, 0.2      # 18-23点
    ]
    
    WEEKEND_PATTERN = [
        0.3, 0.25, 0.2, 0.2, 0.2, 0.25,    # 0-5点
        0.3, 0.35, 0.4, 0.45, 0.5, 0.55,   # 6-11点
        0.6, 0.6, 0.55, 0.5, 0.45, 0.4,    # 12-17点
        0.35, 0.3, 0.3, 0.3, 0.3, 0.3       # 18-23点
    ]
    
    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化智能插值器
        
        Args:
            config: 配置字典
                - default_method: 默认插值方法
                - use_campus_pattern: 是否使用校园时序特征
                - pattern_weight: 校园模式权重（0.0-1.0）
        """
        self.config = config or {}
        
        self.default_method = InterpolationMethod(
            self.config.get('default_method', 'time_weighted')
        )
        self.use_campus_pattern = self.config.get('use_campus_pattern', True)
        self.pattern_weight = self.config.get('pattern_weight', 0.15)  # 校园模式的影响权重
        
        self.logger = logging.getLogger("smart_interpolator")
        
        # 统计信息
        self._stats = {
            'total_interpolations': 0,
            'by_method': defaultdict(int)
        }
    
    def interpolate(
        self,
        timestamps: List[float],
        values: List[float],
        target_timestamp: float,
        method: Optional[InterpolationMethod] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> InterpolationResult:
        """
        执行插值
        
        Args:
            timestamps: 已知时间戳列表
            values: 已知值列表
            target_timestamp: 目标时间戳
            method: 插值方法
            context: 上下文信息（用于校园模式插值）
            
        Returns:
            (插值结果, 插值详情)
        """
        if method is None:
            method = self.default_method
        
        # 过滤掉NaN值
        valid_pairs = self._filter_valid_pairs(timestamps, values)
        
        if len(valid_pairs) < 2:
            return self._handle_insufficient_data(valid_pairs, target_timestamp, method)
        
        # 按时间排序
        valid_pairs.sort()
        sorted_ts = [p[0] for p in valid_pairs]
        sorted_vals = [p[1] for p in valid_pairs]
        
        details = {
            'method': method.value,
            'target_timestamp': target_timestamp,
            'valid_points_count': len(valid_pairs)
        }
        
        # 检查目标时间是否在范围外
        if target_timestamp <= sorted_ts[0]:
            result = sorted_vals[0]
            details.update({
                'result': result,
                'position': 'before_range',
                'used_neighbor': (sorted_ts[0], sorted_vals[0])
            })
            self._update_stats(method)
            return result, details
        
        if target_timestamp >= sorted_ts[-1]:
            result = sorted_vals[-1]
            details.update({
                'result': result,
                'position': 'after_range',
                'used_neighbor': (sorted_ts[-1], sorted_vals[-1])
            })
            self._update_stats(method)
            return result, details
        
        # 执行插值
        if method == InterpolationMethod.LINEAR:
            result = self._linear_interpolate(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.TIME_WEIGHTED:
            result = self._time_weighted_interpolate(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.NEAREST:
            result = self._nearest_interpolate(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.SPLINE:
            result = self._spline_interpolate(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.FORWARD_FILL:
            result = self._forward_fill(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.BACKWARD_FILL:
            result = self._backward_fill(sorted_ts, sorted_vals, target_timestamp)
        elif method == InterpolationMethod.CAMPUS_PATTERN:
            result, pattern_details = self._campus_pattern_interpolate(
                sorted_ts, sorted_vals, target_timestamp, context
            )
            details.update(pattern_details)
        else:
            # 默认使用时间加权
            result = self._time_weighted_interpolate(sorted_ts, sorted_vals, target_timestamp)
        
        details['result'] = result
        self._update_stats(method)
        
        return result, details
    
    def _filter_valid_pairs(
        self, 
        timestamps: List[float], 
        values: List[float]
    ) -> List[Tuple[float, float]]:
        """过滤有效的（时间戳，值）对"""
        valid_pairs = []
        for t, v in zip(timestamps, values):
            if isinstance(t, (int, float)) and isinstance(v, (int, float)):
                if not math.isnan(t) and not math.isnan(v):
                    valid_pairs.append((float(t), float(v)))
        return valid_pairs
    
    def _handle_insufficient_data(
        self,
        valid_pairs: List[Tuple[float, float]],
        target_timestamp: float,
        method: InterpolationMethod
    ) -> InterpolationResult:
        """处理数据不足的情况"""
        if len(valid_pairs) == 1:
            result = valid_pairs[0][1]
            details = {
                'method': 'single_value',
                'reason': 'insufficient_valid_points',
                'used_value': result,
                'result': result
            }
            self._update_stats(method)
            return result, details
        
        result = 0.0
        details = {
            'method': 'default',
            'reason': 'no_valid_points',
            'used_value': result,
            'result': result
        }
        self._update_stats(method)
        return result, details
    
    def _update_stats(self, method: InterpolationMethod) -> None:
        """更新统计信息"""
        self._stats['total_interpolations'] += 1
        self._stats['by_method'][method.value] += 1
    
    def _linear_interpolate(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """线性插值"""
        return float(np.interp(target, timestamps, values))
    
    def _time_weighted_interpolate(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """
        时间加权插值
        
        考虑与前后两点的时间距离作为权重
        时间越近，权重越大
        """
        import bisect
        idx = bisect.bisect_left(timestamps, target)
        
        if idx == 0:
            return values[0]
        if idx == len(timestamps):
            return values[-1]
        
        # 前后两点
        t0, v0 = timestamps[idx-1], values[idx-1]
        t1, v1 = timestamps[idx], values[idx]
        
        # 时间差
        total_delta = t1 - t0
        if total_delta == 0:
            return (v0 + v1) / 2
        
        # 时间加权：距离越近权重越大
        weight0 = (t1 - target) / total_delta
        weight1 = (target - t0) / total_delta
        
        # 加权平均
        return v0 * weight0 + v1 * weight1
    
    def _nearest_interpolate(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """最近邻插值"""
        import bisect
        idx = bisect.bisect_left(timestamps, target)
        
        if idx == 0:
            return values[0]
        if idx == len(timestamps):
            return values[-1]
        
        # 比较前后哪个更近
        if target - timestamps[idx-1] <= timestamps[idx] - target:
            return values[idx-1]
        else:
            return values[idx]
    
    def _spline_interpolate(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """样条插值"""
        if not SCIPY_AVAILABLE or len(timestamps) < 3:
            # 点不足或scipy不可用，退回线性插值
            return self._linear_interpolate(timestamps, values, target)
        
        try:
            cs = interpolate.CubicSpline(timestamps, values)
            return float(cs(target))
        except Exception:
            # 样条插值失败，退回线性
            return self._linear_interpolate(timestamps, values, target)
    
    def _forward_fill(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """前向填充（使用前一个值）"""
        import bisect
        idx = bisect.bisect_right(timestamps, target)
        if idx == 0:
            return values[0]
        return values[idx-1]
    
    def _backward_fill(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float
    ) -> float:
        """后向填充（使用后一个值）"""
        import bisect
        idx = bisect.bisect_left(timestamps, target)
        if idx == len(timestamps):
            return values[-1]
        return values[idx]
    
    def _campus_pattern_interpolate(
        self, 
        timestamps: List[float], 
        values: List[float], 
        target: float,
        context: Optional[Dict[str, Any]] = None
    ) -> Tuple[float, Dict[str, Any]]:
        """
        结合校园时序特征的插值
        
        考虑工作日/周末、白天/夜晚等模式进行插值优化
        """
        # 首先进行基础插值（时间加权）
        base_value = self._time_weighted_interpolate(timestamps, values, target)
        
        details = {
            'base_value': base_value,
            'use_campus_pattern': self.use_campus_pattern
        }
        
        if not self.use_campus_pattern:
            return base_value, details
        
        context = context or {}
        
        # 获取目标时间的特征
        target_dt = datetime.fromtimestamp(target)
        hour = target_dt.hour
        is_weekend = target_dt.weekday() >= 5  # 5=周六, 6=周日
        
        # 获取模式
        pattern = self.WEEKEND_PATTERN if is_weekend else self.WEEKDAY_PATTERN
        target_pattern = pattern[hour]
        
        details.update({
            'target_hour': hour,
            'is_weekend': is_weekend,
            'target_pattern': target_pattern
        })
        
        # 查找附近点的模式进行比较
        pattern_adjustment = 1.0
        
        # 如果有上下文信息，可以进行更精细的调整
        if 'sensor_type' in context:
            sensor_type = context['sensor_type']
            
            # 根据传感器类型调整模式影响权重
            if sensor_type == 'electricity':
                type_weight = 0.2  # 电力受模式影响较大
            elif sensor_type == 'temperature':
                type_weight = 0.08  # 温度受模式影响较小
            elif sensor_type == 'humidity':
                type_weight = 0.05  # 湿度受模式影响最小
            else:
                type_weight = 0.12  # 其他类型
            
            # 计算参考点的平均模式值
            ref_patterns = []
            for ts in timestamps[:3] + timestamps[-3:]:  # 取前后参考点
                dt = datetime.fromtimestamp(ts)
                ref_hour = dt.hour
                ref_is_weekend = dt.weekday() >= 5
                ref_pattern = self.WEEKEND_PATTERN[ref_hour] if ref_is_weekend else self.WEEKDAY_PATTERN[ref_hour]
                ref_patterns.append(ref_pattern)
            
            if ref_patterns:
                avg_ref_pattern = sum(ref_patterns) / len(ref_patterns)
                details['avg_ref_pattern'] = avg_ref_pattern
                
                if avg_ref_pattern > 0:
                    # 计算模式调整因子
                    pattern_ratio = target_pattern / avg_ref_pattern
                    
                    # 限制调整范围，避免过度调整
                    pattern_ratio = max(0.8, min(1.2, pattern_ratio))
                    
                    # 应用加权调整
                    # 调整因子 = 1.0 + (模式比率 - 1.0) * 权重
                    pattern_adjustment = 1.0 + (pattern_ratio - 1.0) * type_weight
                    
                    details.update({
                        'pattern_ratio': pattern_ratio,
                        'pattern_adjustment': pattern_adjustment,
                        'type_weight': type_weight
                    })
        
        # 应用调整
        adjusted_value = base_value * pattern_adjustment
        
        # 确保调整后的值不会偏离基础值太远
        # 限制在基础值的 ±50% 范围内
        max_deviation = 0.5
        min_allowed = base_value * (1 - max_deviation)
        max_allowed = base_value * (1 + max_deviation)
        
        # 对于非负值的字段，确保不小于0
        sensor_type = context.get('sensor_type', '')
        non_negative_types = ['electricity', 'water', 'gas', 'occupancy']
        if sensor_type in non_negative_types:
            min_allowed = max(0.0, min_allowed)
        
        adjusted_value = max(min_allowed, min(max_allowed, adjusted_value))
        
        details['adjusted_value'] = adjusted_value
        details['adjustment_applied'] = pattern_adjustment != 1.0
        
        return adjusted_value, details
    
    def interpolate_batch(
        self,
        data_list: List[Dict[str, Any]],
        field_names: Optional[List[str]] = None,
        method: Optional[InterpolationMethod] = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        批量插值处理
        
        Args:
            data_list: 数据列表（按时间排序）
            field_names: 需要插值的字段名列表
            method: 插值方法
            
        Returns:
            (处理后的数据列表, 插值详情列表)
        """
        if len(data_list) < 2:
            return data_list, []
        
        # 提取所有时间戳
        timestamps = [d.get('timestamp_unix', 0) for d in data_list]
        
        # 确定要处理的字段
        if field_names is None:
            # 从第一条数据获取字段
            first_data = data_list[0].get('data', {})
            field_names = list(first_data.keys())
        
        # 按字段收集值
        field_values: Dict[str, List[float]] = defaultdict(list)
        
        for data in data_list:
            sensor_data = data.get('data', {})
            for field in field_names:
                value = sensor_data.get(field, float('nan'))
                if isinstance(value, (int, float)):
                    field_values[field].append(float(value))
                else:
                    field_values[field].append(float('nan'))
        
        # 找出需要插值的位置
        interpolation_details = []
        
        for i, data in enumerate(data_list):
            sensor_data = data.get('data', {})
            corrected_fields = []
            
            for field in field_names:
                if i >= len(field_values[field]):
                    continue
                
                value = field_values[field][i]
                
                if math.isnan(value):
                    # 需要插值
                    result, details = self.interpolate(
                        timestamps,
                        field_values[field],
                        timestamps[i],
                        method=method,
                        context={
                            'sensor_id': data.get('sensor_id'),
                            'sensor_type': data.get('sensor_type'),
                            'field_name': field
                        }
                    )
                    
                    # 更新值
                    sensor_data[field] = result
                    corrected_fields.append({
                        'field': field,
                        'original': value,
                        'interpolated': result,
                        'details': details
                    })
            
            if corrected_fields:
                interpolation_details.append({
                    'index': i,
                    'sensor_id': data.get('sensor_id'),
                    'timestamp': data.get('timestamp'),
                    'corrections': corrected_fields
                })
            
            data['data'] = sensor_data
        
        return data_list, interpolation_details
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取插值统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'total_interpolations': self._stats['total_interpolations'],
            'by_method': dict(self._stats['by_method']),
            'config': {
                'default_method': self.default_method.value,
                'use_campus_pattern': self.use_campus_pattern,
                'pattern_weight': self.pattern_weight
            }
        }
    
    def reset_statistics(self) -> None:
        """重置统计信息"""
        self._stats = {
            'total_interpolations': 0,
            'by_method': defaultdict(int)
        }
