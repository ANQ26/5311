"""
传感器基类模块

定义所有传感器的基础接口和公共功能
"""

import json
import time
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Any, Optional, List


class BaseSensor(ABC):
    """
    传感器基类
    
    所有具体传感器类型的抽象基类，定义了通用接口
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化传感器
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
        """
        self.config = config
        self.sensor_id = config.get('id')
        self.sensor_type = config.get('type')
        self.location = config.get('location')
        self.ip_address = config.get('ip_address')
        self.port = config.get('port')
        self.protocol = config.get('protocol')
        
        self.is_connected = False
        self.last_reading: Optional[Dict[str, Any]] = None
        self.reading_count = 0
        self.error_count = 0
        
        # 设置日志
        self.logger = logging.getLogger(f"sensor.{self.sensor_id}")
        self.logger.setLevel(logging.INFO)
    
    @abstractmethod
    def connect(self) -> bool:
        """
        连接到传感器
        
        Returns:
            bool: 连接成功返回True，失败返回False
        """
        pass
    
    @abstractmethod
    def disconnect(self) -> bool:
        """
        断开与传感器的连接
        
        Returns:
            bool: 断开成功返回True
        """
        pass
    
    @abstractmethod
    def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取传感器数据
        
        Returns:
            Optional[Dict[str, Any]]: 读取到的数据，失败返回None
        """
        pass
    
    def read_with_retry(self, max_retries: int = 3) -> Optional[Dict[str, Any]]:
        """
        带重试机制的数据读取
        
        Args:
            max_retries (int): 最大重试次数
            
        Returns:
            Optional[Dict[str, Any]]: 读取到的数据，全部失败返回None
        """
        for attempt in range(max_retries):
            try:
                data = self.read_data()
                if data is not None:
                    self.reading_count += 1
                    self.last_reading = data
                    return data
            except Exception as e:
                self.logger.warning(f"读取尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)  # 等待1秒后重试
        
        self.error_count += 1
        self.logger.error(f"传感器 {self.sensor_id} 数据读取失败，已重试 {max_retries} 次")
        return None
    
    def format_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        格式化传感器数据为标准格式
        
        Args:
            raw_data (Dict[str, Any]): 原始传感器数据
            
        Returns:
            Dict[str, Any]: 格式化后的数据
        """
        formatted = {
            'sensor_id': self.sensor_id,
            'sensor_type': self.sensor_type,
            'location': self.location,
            'timestamp': datetime.now().isoformat(),
            'timestamp_unix': time.time(),
            'data': raw_data,
            'metadata': {
                'protocol': self.protocol,
                'ip_address': self.ip_address,
                'port': self.port,
                'reading_count': self.reading_count,
                'error_count': self.error_count
            }
        }
        return formatted
    
    def to_json(self, data: Optional[Dict[str, Any]] = None) -> str:
        """
        将数据转换为JSON格式
        
        Args:
            data (Optional[Dict[str, Any]]): 要转换的数据，默认使用last_reading
            
        Returns:
            str: JSON格式的字符串
        """
        if data is None:
            data = self.last_reading
        
        if data is None:
            return '{}'
        
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取传感器状态信息
        
        Returns:
            Dict[str, Any]: 状态信息字典
        """
        return {
            'sensor_id': self.sensor_id,
            'sensor_type': self.sensor_type,
            'location': self.location,
            'is_connected': self.is_connected,
            'reading_count': self.reading_count,
            'error_count': self.error_count,
            'last_reading': self.last_reading
        }
    
    def __enter__(self):
        """
        上下文管理器入口
        """
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        上下文管理器出口
        """
        self.disconnect()
        if exc_type is not None:
            self.logger.error(f"传感器操作异常: {exc_val}")
        return False
    
    def __str__(self) -> str:
        """
        返回传感器字符串表示
        """
        return f"Sensor(ID: {self.sensor_id}, Type: {self.sensor_type}, Location: {self.location})"
