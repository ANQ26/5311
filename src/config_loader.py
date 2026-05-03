"""
配置加载模块

负责加载和管理系统配置文件
"""

import os
import yaml
from typing import Dict, Any, Optional


class ConfigLoader:
    """
    配置加载器类
    
    负责加载、解析和提供系统配置信息
    """
    
    _instance: Optional['ConfigLoader'] = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls) -> 'ConfigLoader':
        """
        单例模式实现
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """
        初始化配置加载器
        """
        if not self._config:
            self._load_all_configs()
    
    def _load_all_configs(self) -> None:
        """
        加载所有配置文件
        """
        self._load_sensor_config()
        self._load_edge_config()
    
    def _load_sensor_config(self) -> None:
        """
        加载传感器配置文件
        """
        sensor_config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'config',
            'sensor_config.yaml'
        )
        
        if os.path.exists(sensor_config_path):
            with open(sensor_config_path, 'r', encoding='utf-8') as f:
                self._config['sensor'] = yaml.safe_load(f)
        else:
            self._config['sensor'] = {}
            print(f"警告: 传感器配置文件不存在: {sensor_config_path}")
    
    def _load_edge_config(self) -> None:
        """
        加载边缘计算配置文件
        """
        edge_config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'config',
            'edge_config.yaml'
        )
        
        if os.path.exists(edge_config_path):
            with open(edge_config_path, 'r', encoding='utf-8') as f:
                self._config['edge'] = yaml.safe_load(f)
        else:
            self._config['edge'] = {}
            print(f"警告: 边缘计算配置文件不存在: {edge_config_path}")
    
    def get_sensor_config(self) -> Dict[str, Any]:
        """
        获取传感器配置
        
        Returns:
            Dict[str, Any]: 传感器配置字典
        """
        return self._config.get('sensor', {})
    
    def get_edge_config(self) -> Dict[str, Any]:
        """
        获取边缘计算配置
        
        Returns:
            Dict[str, Any]: 边缘计算配置字典
        """
        return self._config.get('edge', {})
    
    def get_global_config(self) -> Dict[str, Any]:
        """
        获取全局配置
        
        Returns:
            Dict[str, Any]: 全局配置字典
        """
        return self._config.get('sensor', {}).get('global', {})
    
    def get_sensor_types(self) -> Dict[str, Any]:
        """
        获取传感器类型配置
        
        Returns:
            Dict[str, Any]: 传感器类型配置字典
        """
        return self._config.get('sensor', {}).get('sensor_types', {})
    
    def get_buildings(self) -> list:
        """
        获取建筑列表
        
        Returns:
            list: 建筑配置列表
        """
        return self._config.get('sensor', {}).get('buildings', [])
    
    def get_sensor_by_id(self, sensor_id: str) -> Optional[Dict[str, Any]]:
        """
        根据传感器ID获取传感器配置
        
        Args:
            sensor_id (str): 传感器ID
            
        Returns:
            Optional[Dict[str, Any]]: 传感器配置字典，未找到返回None
        """
        for building in self.get_buildings():
            for sensor in building.get('sensors', []):
                if sensor.get('id') == sensor_id:
                    return sensor
        return None
    
    def get_sensors_by_type(self, sensor_type: str) -> list:
        """
        根据传感器类型获取传感器列表
        
        Args:
            sensor_type (str): 传感器类型
            
        Returns:
            list: 符合条件的传感器配置列表
        """
        sensors = []
        for building in self.get_buildings():
            for sensor in building.get('sensors', []):
                if sensor.get('type') == sensor_type:
                    sensors.append(sensor)
        return sensors
    
    def get_building_by_id(self, building_id: str) -> Optional[Dict[str, Any]]:
        """
        根据建筑ID获取建筑配置
        
        Args:
            building_id (str): 建筑ID
            
        Returns:
            Optional[Dict[str, Any]]: 建筑配置字典，未找到返回None
        """
        for building in self.get_buildings():
            if building.get('id') == building_id:
                return building
        return None
    
    def get_collection_interval(self) -> int:
        """
        获取数据采集间隔
        
        Returns:
            int: 采集间隔（秒）
        """
        return self.get_global_config().get('collection_interval', 30)
    
    def get_data_preprocessing_config(self) -> Dict[str, Any]:
        """
        获取数据预处理配置
        
        Returns:
            Dict[str, Any]: 数据预处理配置字典
        """
        return self._config.get('edge', {}).get('data_preprocessing', {})
    
    def get_local_storage_config(self) -> Dict[str, Any]:
        """
        获取本地存储配置
        
        Returns:
            Dict[str, Any]: 本地存储配置字典
        """
        return self._config.get('edge', {}).get('local_storage', {})
    
    def get_cloud_sync_config(self) -> Dict[str, Any]:
        """
        获取云端同步配置
        
        Returns:
            Dict[str, Any]: 云端同步配置字典
        """
        return self._config.get('edge', {}).get('cloud_sync', {})
    
    def get_mqtt_config(self) -> Dict[str, Any]:
        """
        获取MQTT配置
        
        Returns:
            Dict[str, Any]: MQTT配置字典
        """
        return self._config.get('edge', {}).get('mqtt', {})
