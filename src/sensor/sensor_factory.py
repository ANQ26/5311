"""
传感器工厂模块

负责根据配置创建对应的传感器实例
"""

from typing import Dict, Any, Optional
from .base_sensor import BaseSensor
from .simulated_sensor import SimulatedSensor
from .modbus_sensor import ModbusSensor
from .mqtt_sensor import MQTTSensor


class SensorFactory:
    """
    传感器工厂类
    
    根据配置和协议类型创建对应的传感器实例
    """
    
    # 传感器类型映射
    _sensor_classes = {
        'simulated': SimulatedSensor,
        'modbus': ModbusSensor,
        'mqtt': MQTTSensor
    }
    
    @classmethod
    def create_sensor(
        cls,
        config: Dict[str, Any],
        protocol: Optional[str] = None,
        mqtt_broker_config: Optional[Dict[str, Any]] = None
    ) -> BaseSensor:
        """
        创建传感器实例
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
            protocol (Optional[str]): 协议类型，默认从config中获取
            mqtt_broker_config (Optional[Dict[str, Any]]): MQTT broker配置（仅MQTT协议需要）
            
        Returns:
            BaseSensor: 传感器实例
            
        Raises:
            ValueError: 当协议类型不支持时抛出
        """
        # 确定协议类型
        if protocol is None:
            protocol = config.get('protocol', 'simulated')
        
        # 标准化协议名称
        protocol = protocol.lower()
        
        # 根据协议类型创建对应的传感器实例
        if protocol == 'simulated':
            return SimulatedSensor(config)
        elif protocol == 'modbus':
            return ModbusSensor(config)
        elif protocol == 'mqtt':
            return MQTTSensor(config, mqtt_broker_config)
        else:
            raise ValueError(f"不支持的传感器协议类型: {protocol}")
    
    @classmethod
    def create_simulated_sensor(cls, config: Dict[str, Any]) -> SimulatedSensor:
        """
        创建模拟传感器实例（便捷方法）
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
            
        Returns:
            SimulatedSensor: 模拟传感器实例
        """
        return SimulatedSensor(config)
    
    @classmethod
    def create_modbus_sensor(cls, config: Dict[str, Any]) -> ModbusSensor:
        """
        创建Modbus传感器实例（便捷方法）
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
            
        Returns:
            ModbusSensor: Modbus传感器实例
        """
        return ModbusSensor(config)
    
    @classmethod
    def create_mqtt_sensor(
        cls,
        config: Dict[str, Any],
        mqtt_broker_config: Optional[Dict[str, Any]] = None
    ) -> MQTTSensor:
        """
        创建MQTT传感器实例（便捷方法）
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
            mqtt_broker_config (Optional[Dict[str, Any]]): MQTT broker配置
            
        Returns:
            MQTTSensor: MQTT传感器实例
        """
        return MQTTSensor(config, mqtt_broker_config)
    
    @classmethod
    def get_supported_protocols(cls) -> list:
        """
        获取支持的协议类型列表
        
        Returns:
            list: 支持的协议类型列表
        """
        return list(cls._sensor_classes.keys())
    
    @classmethod
    def register_sensor_class(cls, protocol: str, sensor_class: type) -> None:
        """
        注册新的传感器类（用于扩展）
        
        Args:
            protocol (str): 协议类型名称
            sensor_class (type): 传感器类（必须继承自BaseSensor）
        """
        if not issubclass(sensor_class, BaseSensor):
            raise ValueError("传感器类必须继承自BaseSensor")
        
        cls._sensor_classes[protocol.lower()] = sensor_class
