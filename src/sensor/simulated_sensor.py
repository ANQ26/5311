"""
模拟传感器模块

用于开发和测试的模拟传感器实现
"""

import random
import time
from datetime import datetime
from typing import Dict, Any, Optional
from .base_sensor import BaseSensor


class SimulatedSensor(BaseSensor):
    """
    模拟传感器类
    
    用于开发和测试环境，生成模拟的传感器数据
    """
    
    # 各类型传感器的基准值
    SENSOR_BASE_VALUES = {
        'electricity': {
            'voltage': 220.0,
            'current': 5.0,
            'power': 1100.0,
            'energy': 100.0
        },
        'water': {
            'flow_rate': 0.5,
            'total_volume': 500.0,
            'pressure': 0.3
        },
        'gas': {
            'flow_rate': 0.1,
            'total_volume': 200.0
        },
        'temperature': {
            'temperature': 25.0
        },
        'humidity': {
            'humidity': 50.0
        },
        'occupancy': {
            'people_count': 10
        }
    }
    
    # 各类型传感器的噪声范围
    SENSOR_NOISE_RANGES = {
        'electricity': {
            'voltage': 5.0,
            'current': 0.5,
            'power': 50.0,
            'energy': 0.1
        },
        'water': {
            'flow_rate': 0.1,
            'total_volume': 1.0,
            'pressure': 0.02
        },
        'gas': {
            'flow_rate': 0.02,
            'total_volume': 0.5
        },
        'temperature': {
            'temperature': 1.0
        },
        'humidity': {
            'humidity': 5.0
        },
        'occupancy': {
            'people_count': 2
        }
    }
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化模拟传感器
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
        """
        super().__init__(config)
        
        # 获取传感器类型的基准值和噪声范围
        self.sensor_type = config.get('type', 'temperature')
        self.base_values = self.SENSOR_BASE_VALUES.get(self.sensor_type, {})
        self.noise_ranges = self.SENSOR_NOISE_RANGES.get(self.sensor_type, {})
        
        # 累积值（用于需要持续增长的指标，如能耗总量）
        self.cumulative_values = {}
        for key, value in self.base_values.items():
            if key in ['energy', 'total_volume']:
                self.cumulative_values[key] = value
    
    def connect(self) -> bool:
        """
        模拟连接到传感器
        
        Returns:
            bool: 总是返回True
        """
        self.logger.info(f"模拟传感器 {self.sensor_id} 连接成功")
        self.is_connected = True
        return True
    
    def disconnect(self) -> bool:
        """
        模拟断开与传感器的连接
        
        Returns:
            bool: 总是返回True
        """
        self.logger.info(f"模拟传感器 {self.sensor_id} 断开连接")
        self.is_connected = False
        return True
    
    def read_data(self) -> Optional[Dict[str, Any]]:
        """
        模拟读取传感器数据
        
        Returns:
            Optional[Dict[str, Any]]: 模拟的传感器数据
        """
        if not self.is_connected:
            self.logger.warning(f"传感器 {self.sensor_id} 未连接，无法读取数据")
            return None
        
        # 生成模拟数据
        simulated_data = {}
        
        for data_point, base_value in self.base_values.items():
            if data_point in self.cumulative_values:
                # 累积值类型（如能耗总量），持续增长
                increment = random.uniform(0.001, 0.01)
                self.cumulative_values[data_point] += increment
                simulated_data[data_point] = round(self.cumulative_values[data_point], 4)
            else:
                # 实时值类型，添加噪声
                noise_range = self.noise_ranges.get(data_point, 0.1)
                noise = random.uniform(-noise_range, noise_range)
                value = base_value + noise
                
                # 根据数据类型进行特殊处理
                if data_point == 'people_count':
                    # 人员数量需要是整数
                    value = int(max(0, round(value)))
                elif data_point in ['humidity']:
                    # 湿度需要在0-100之间
                    value = max(0.0, min(100.0, value))
                
                # 四舍五入到合适的小数位
                if isinstance(value, float):
                    value = round(value, 2)
                
                simulated_data[data_point] = value
        
        # 格式化数据
        formatted_data = self.format_data(simulated_data)
        
        self.logger.debug(f"读取到模拟数据: {simulated_data}")
        return formatted_data
    
    def set_base_value(self, data_point: str, value: float) -> bool:
        """
        设置传感器的基准值
        
        Args:
            data_point (str): 数据点名称
            value (float): 新的基准值
            
        Returns:
            bool: 设置成功返回True
        """
        if data_point in self.base_values:
            self.base_values[data_point] = value
            if data_point in self.cumulative_values:
                self.cumulative_values[data_point] = value
            return True
        return False
    
    def inject_anomaly(self, data_point: str, anomaly_factor: float = 5.0) -> bool:
        """
        注入异常数据（用于测试异常检测功能）
        
        Args:
            data_point (str): 要注入异常的数据点
            anomaly_factor (float): 异常因子，即异常值相对于正常值的倍数
            
        Returns:
            bool: 注入成功返回True
        """
        if data_point in self.base_values:
            # 临时修改基准值以产生异常
            original_value = self.base_values[data_point]
            self.base_values[data_point] = original_value * anomaly_factor
            return True
        return False
    
    def simulate_failure(self, duration_seconds: float = 5.0) -> None:
        """
        模拟传感器故障（用于测试容错机制）
        
        Args:
            duration_seconds (float): 故障持续时间（秒）
        """
        self.logger.warning(f"传感器 {self.sensor_id} 模拟故障，持续 {duration_seconds} 秒")
        self.is_connected = False
        time.sleep(duration_seconds)
        self.is_connected = True
        self.logger.info(f"传感器 {self.sensor_id} 故障恢复")
