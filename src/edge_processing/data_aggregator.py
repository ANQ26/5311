"""
数据聚合模块

负责将高频传感器数据聚合为不同时间窗口的统计数据
"""

import logging
import math
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict


class DataAggregator:
    """
    数据聚合器类
    
    支持多种时间窗口和聚合方法
    """
    
    # 时间窗口映射（秒）
    TIME_WINDOWS = {
        '1min': 60,
        '5min': 300,
        '15min': 900,
        '1hour': 3600,
        '4hour': 14400,
        '1day': 86400
    }
    
    # 支持的聚合方法
    AGGREGATION_METHODS = ['mean', 'sum', 'max', 'min', 'count', 'std']
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化数据聚合器
        
        Args:
            config (Optional[Dict[str, Any]]): 聚合配置
        """
        self.config = config or {}
        
        # 默认配置
        self.time_windows = self.config.get('time_windows', ['5min'])
        self.methods = self.config.get('methods', ['mean', 'sum', 'max', 'min'])
        self.default_window = self.config.get('default_window', '5min')
        
        # 数据缓冲区：按传感器ID和时间窗口存储数据
        self._buffers: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        
        # 日志
        self.logger = logging.getLogger("data_aggregator")
        self.logger.setLevel(logging.INFO)
        
        # 统计信息
        self._total_data_points = 0
        self._aggregations_created = 0
    
    def add_data(self, data: Dict[str, Any]) -> None:
        """
        添加数据到聚合缓冲区
        
        Args:
            data (Dict[str, Any]): 传感器数据
        """
        sensor_id = data.get('sensor_id')
        if not sensor_id:
            self.logger.warning("数据缺少sensor_id，无法聚合")
            return
        
        timestamp_unix = data.get('timestamp_unix')
        if timestamp_unix is None:
            self.logger.warning("数据缺少timestamp_unix，无法聚合")
            return
        
        self._total_data_points += 1
        
        # 将数据添加到每个时间窗口的缓冲区
        for window in self.time_windows:
            self._buffers[sensor_id][window].append(data)
        
        self.logger.debug(f"添加数据到聚合缓冲区: {sensor_id}")
    
    def add_batch(self, data_list: List[Dict[str, Any]]) -> None:
        """
        批量添加数据
        
        Args:
            data_list (List[Dict[str, Any]]): 数据列表
        """
        for data in data_list:
            self.add_data(data)
    
    def aggregate(
        self,
        sensor_id: str,
        time_window: Optional[str] = None,
        force: bool = False
    ) -> List[Dict[str, Any]]:
        """
        执行聚合操作
        
        Args:
            sensor_id (str): 传感器ID
            time_window (Optional[str]): 时间窗口，默认使用default_window
            force (bool): 是否强制聚合（即使时间窗口未满）
            
        Returns:
            List[Dict[str, Any]]: 聚合结果列表
        """
        if time_window is None:
            time_window = self.default_window
        
        if time_window not in self.TIME_WINDOWS:
            self.logger.error(f"不支持的时间窗口: {time_window}")
            return []
        
        window_seconds = self.TIME_WINDOWS[time_window]
        
        # 获取缓冲区数据
        buffer = self._buffers.get(sensor_id, {}).get(time_window, [])
        if not buffer:
            return []
        
        # 按时间窗口分组
        window_groups = self._group_by_time_window(buffer, window_seconds)
        
        results = []
        for window_start, window_data in window_groups.items():
            # 检查窗口是否完整（只有force=True时才聚合不完整的窗口）
            if not force and len(window_groups) > 1:
                # 跳过最后一个不完整的窗口（如果有多个窗口）
                if window_start == list(window_groups.keys())[-1]:
                    continue
            
            # 执行聚合
            aggregated = self._aggregate_window(
                window_data, 
                sensor_id, 
                time_window,
                window_start,
                window_seconds
            )
            
            if aggregated:
                results.append(aggregated)
                self._aggregations_created += 1
        
        # 清除已聚合的数据（保留未处理的）
        if results:
            # 找到已处理的最早时间戳
            earliest_aggregated = min(r['window_start_unix'] for r in results)
            # 保留之后的数据
            self._buffers[sensor_id][time_window] = [
                d for d in buffer 
                if d.get('timestamp_unix', 0) > earliest_aggregated
            ]
        
        return results
    
    def aggregate_all(
        self,
        time_window: Optional[str] = None,
        force: bool = False
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        聚合所有传感器的数据
        
        Args:
            time_window (Optional[str]): 时间窗口
            force (bool): 是否强制聚合
            
        Returns:
            Dict[str, List[Dict[str, Any]]]: 按传感器ID分组的聚合结果
        """
        results = {}
        
        for sensor_id in list(self._buffers.keys()):
            aggregated = self.aggregate(sensor_id, time_window, force)
            if aggregated:
                results[sensor_id] = aggregated
        
        return results
    
    def _group_by_time_window(
        self, 
        data_list: List[Dict[str, Any]], 
        window_seconds: int
    ) -> Dict[float, List[Dict[str, Any]]]:
        """
        按时间窗口分组数据
        
        Args:
            data_list (List[Dict[str, Any]]): 数据列表
            window_seconds (int): 窗口大小（秒）
            
        Returns:
            Dict[float, List[Dict[str, Any]]]: 按窗口起始时间分组的数据
        """
        groups = defaultdict(list)
        
        for data in data_list:
            timestamp = data.get('timestamp_unix', 0)
            # 计算窗口起始时间
            window_start = math.floor(timestamp / window_seconds) * window_seconds
            groups[window_start].append(data)
        
        # 按时间排序
        sorted_groups = dict(sorted(groups.items()))
        return sorted_groups
    
    def _aggregate_window(
        self,
        window_data: List[Dict[str, Any]],
        sensor_id: str,
        time_window: str,
        window_start: float,
        window_seconds: int
    ) -> Optional[Dict[str, Any]]:
        """
        聚合单个时间窗口的数据
        
        Args:
            window_data (List[Dict[str, Any]]): 窗口内的数据
            sensor_id (str): 传感器ID
            time_window (str): 时间窗口名称
            window_start (float): 窗口起始时间戳
            window_seconds (int): 窗口大小（秒）
            
        Returns:
            Optional[Dict[str, Any]]: 聚合结果，无有效数据时返回None
        """
        if not window_data:
            return None
        
        # 提取所有数据点
        all_data_points: Dict[str, List[float]] = defaultdict(list)
        sensor_type = None
        
        for data in window_data:
            if sensor_type is None:
                sensor_type = data.get('sensor_type')
            
            sensor_data = data.get('data', {})
            for key, value in sensor_data.items():
                if isinstance(value, (int, float)) and not math.isnan(value):
                    all_data_points[key].append(value)
        
        if not all_data_points:
            return None
        
        # 执行聚合
        aggregation_results = {}
        
        for point_name, values in all_data_points.items():
            if not values:
                continue
            
            point_agg = {}
            
            if 'mean' in self.methods:
                point_agg['mean'] = sum(values) / len(values)
            
            if 'sum' in self.methods:
                point_agg['sum'] = sum(values)
            
            if 'max' in self.methods:
                point_agg['max'] = max(values)
            
            if 'min' in self.methods:
                point_agg['min'] = min(values)
            
            if 'count' in self.methods:
                point_agg['count'] = len(values)
            
            if 'std' in self.methods and len(values) > 1:
                import statistics
                point_agg['std'] = statistics.stdev(values)
            
            aggregation_results[point_name] = point_agg
        
        # 构建聚合记录
        window_end = window_start + window_seconds
        
        aggregated_record = {
            'sensor_id': sensor_id,
            'sensor_type': sensor_type,
            'aggregation_type': 'combined',
            'time_window': time_window,
            'window_start': datetime.fromtimestamp(window_start).isoformat(),
            'window_end': datetime.fromtimestamp(window_end).isoformat(),
            'window_start_unix': window_start,
            'window_end_unix': window_end,
            'data': aggregation_results,
            'count': len(window_data),
            'created_at': datetime.now().isoformat()
        }
        
        self.logger.debug(
            f"完成聚合: {sensor_id} - {time_window}, "
            f"数据点: {len(window_data)}"
        )
        
        return aggregated_record
    
    def get_buffer_status(self) -> Dict[str, Any]:
        """
        获取缓冲区状态
        
        Returns:
            Dict[str, Any]: 缓冲区状态信息
        """
        status = {
            'total_sensors': len(self._buffers),
            'total_data_points': self._total_data_points,
            'aggregations_created': self._aggregations_created,
            'sensors': {}
        }
        
        for sensor_id, windows in self._buffers.items():
            status['sensors'][sensor_id] = {
                window: len(data_list)
                for window, data_list in windows.items()
            }
        
        return status
    
    def clear_buffer(self, sensor_id: Optional[str] = None) -> None:
        """
        清除缓冲区
        
        Args:
            sensor_id (Optional[str]): 指定传感器ID，None表示清除所有
        """
        if sensor_id:
            if sensor_id in self._buffers:
                del self._buffers[sensor_id]
                self.logger.info(f"已清除传感器 {sensor_id} 的聚合缓冲区")
        else:
            self._buffers.clear()
            self.logger.info("已清除所有聚合缓冲区")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取聚合统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            'total_data_points': self._total_data_points,
            'aggregations_created': self._aggregations_created,
            'time_windows': self.time_windows,
            'aggregation_methods': self.methods,
            'default_window': self.default_window,
            'buffer_status': self.get_buffer_status()
        }
