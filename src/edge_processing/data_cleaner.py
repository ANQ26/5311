"""
数据清洗模块

负责处理缺失值、异常值和重复数据
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import numpy as np


class DataCleaner:
    """
    数据清洗器类
    
    处理数据中的缺失值、异常值和重复数据
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化数据清洗器
        
        Args:
            config (Optional[Dict[str, Any]]): 清洗配置
        """
        self.config = config or {}
        
        # 默认配置
        self.handle_missing = self.config.get('handle_missing', 'interpolate')
        self.fill_value = self.config.get('fill_value', 0.0)
        self.interpolate_method = self.config.get('interpolate_method', 'linear')
        self.remove_duplicates = self.config.get('remove_duplicates', True)
        
        # 日志
        self.logger = logging.getLogger("data_cleaner")
        self.logger.setLevel(logging.INFO)
        
        # 统计信息
        self._total_records = 0
        self._missing_handled = 0
        self._duplicates_removed = 0
    
    def clean_single(self, data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        清洗单条数据
        
        Args:
            data (Dict[str, Any]): 原始数据
            
        Returns:
            Tuple[Dict[str, Any], Dict[str, Any]]: (清洗后的数据, 清洗报告)
        """
        self._total_records += 1
        
        report = {
            'original': data.copy(),
            'actions': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 复制数据以避免修改原始数据
        cleaned_data = data.copy()
        
        # 处理缺失值
        if 'data' in cleaned_data:
            sensor_data = cleaned_data['data']
            cleaned_sensor_data, missing_report = self._handle_missing_values(sensor_data)
            cleaned_data['data'] = cleaned_sensor_data
            
            if missing_report:
                report['actions'].append({
                    'action': 'handle_missing',
                    'details': missing_report
                })
                self._missing_handled += len(missing_report)
        
        return cleaned_data, report
    
    def clean_batch(self, data_list: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        批量清洗数据
        
        Args:
            data_list (List[Dict[str, Any]]): 原始数据列表
            
        Returns:
            Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]: (清洗后的数据列表, 清洗报告列表)
        """
        cleaned_list = []
        reports = []
        
        # 首先去除重复数据
        if self.remove_duplicates:
            data_list, duplicates_removed = self._remove_duplicates(data_list)
            self._duplicates_removed += duplicates_removed
            
            if duplicates_removed > 0:
                self.logger.info(f"去除了 {duplicates_removed} 条重复数据")
        
        # 逐条清洗
        for data in data_list:
            cleaned, report = self.clean_single(data)
            cleaned_list.append(cleaned)
            reports.append(report)
        
        return cleaned_list, reports
    
    def _handle_missing_values(
        self, 
        sensor_data: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        处理数据中的缺失值
        
        Args:
            sensor_data (Dict[str, Any]): 传感器数据
            
        Returns:
            Tuple[Dict[str, Any], List[Dict[str, Any]]]: (处理后的数据, 处理报告)
        """
        cleaned_data = sensor_data.copy()
        report = []
        
        for key, value in sensor_data.items():
            # 检查是否为缺失值
            if self._is_missing(value):
                if self.handle_missing == 'drop':
                    # 直接删除该字段
                    del cleaned_data[key]
                    report.append({
                        'field': key,
                        'action': 'dropped',
                        'reason': 'missing_value'
                    })
                    
                elif self.handle_missing == 'fill':
                    # 使用填充值
                    cleaned_data[key] = self.fill_value
                    report.append({
                        'field': key,
                        'action': 'filled',
                        'fill_value': self.fill_value
                    })
                    
                elif self.handle_missing == 'interpolate':
                    # 线性插值（对于单条数据，暂时使用填充值）
                    # 实际插值需要多条数据
                    cleaned_data[key] = self.fill_value
                    report.append({
                        'field': key,
                        'action': 'interpolated_temporary',
                        'fill_value': self.fill_value
                    })
        
        return cleaned_data, report
    
    def _is_missing(self, value: Any) -> bool:
        """
        检查值是否为缺失值
        
        Args:
            value (Any): 要检查的值
            
        Returns:
            bool: 是缺失值返回True
        """
        import math
        
        if value is None:
            return True
        if isinstance(value, float) and math.isnan(value):
            return True
        if isinstance(value, str) and value.strip() == '':
            return True
        return False
    
    def _remove_duplicates(
        self, 
        data_list: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        去除重复数据
        
        Args:
            data_list (List[Dict[str, Any]]): 数据列表
            
        Returns:
            Tuple[List[Dict[str, Any]], int]: (去重后的数据列表, 去除的重复数量)
        """
        if not data_list:
            return [], 0
        
        seen = set()
        unique_data = []
        
        for data in data_list:
            # 创建唯一标识（使用sensor_id + timestamp_unix）
            identifier = (
                data.get('sensor_id'),
                data.get('timestamp_unix')
            )
            
            if identifier not in seen:
                seen.add(identifier)
                unique_data.append(data)
        
        duplicates_removed = len(data_list) - len(unique_data)
        return unique_data, duplicates_removed
    
    def interpolate_time_series(
        self,
        data_list: List[Dict[str, Any]],
        data_points: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        对时间序列数据进行插值处理
        
        Args:
            data_list (List[Dict[str, Any]]): 按时间排序的数据列表
            data_points (Optional[List[str]]): 需要插值的数据点名称
            
        Returns:
            List[Dict[str, Any]]: 插值后的数据列表
        """
        if len(data_list) < 2:
            return data_list
        
        # 提取时间戳和数值
        timestamps = []
        values = {}
        
        for data in data_list:
            timestamps.append(data.get('timestamp_unix', 0))
            sensor_data = data.get('data', {})
            
            if data_points is None:
                data_points = list(sensor_data.keys())
            
            for point in data_points:
                if point not in values:
                    values[point] = []
                values[point].append(sensor_data.get(point, np.nan))
        
        # 对每个数据点进行插值
        for point in data_points:
            point_values = np.array(values[point])
            timestamps_array = np.array(timestamps)
            
            # 找到非NaN值的位置
            valid_mask = ~np.isnan(point_values)
            
            if np.sum(valid_mask) < 2:
                # 有效值不足，无法插值
                continue
            
            # 线性插值
            interpolated = np.interp(
                timestamps_array,
                timestamps_array[valid_mask],
                point_values[valid_mask]
            )
            
            # 更新值
            values[point] = interpolated.tolist()
        
        # 重建数据列表
        result = []
        for i, data in enumerate(data_list):
            new_data = data.copy()
            new_sensor_data = new_data.get('data', {}).copy()
            
            for point in data_points:
                if point in values and i < len(values[point]):
                    new_sensor_data[point] = values[point][i]
            
            new_data['data'] = new_sensor_data
            result.append(new_data)
        
        self.logger.info(f"完成时间序列插值，共处理 {len(data_list)} 条数据")
        return result
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取清洗统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            'total_records': self._total_records,
            'missing_handled': self._missing_handled,
            'duplicates_removed': self._duplicates_removed,
            'config': {
                'handle_missing': self.handle_missing,
                'fill_value': self.fill_value,
                'remove_duplicates': self.remove_duplicates
            }
        }
    
    def reset_statistics(self) -> None:
        """
        重置统计信息
        """
        self._total_records = 0
        self._missing_handled = 0
        self._duplicates_removed = 0
