"""
Modbus协议传感器模块

实现Modbus RTU/TCP协议的传感器通信
"""

import time
from typing import Dict, Any, Optional
from .base_sensor import BaseSensor

# 尝试导入Modbus库（可选，用于实际硬件）
try:
    from pymodbus.client import ModbusTcpClient
    from pymodbus.exceptions import ModbusException
    MODBUS_AVAILABLE = True
except ImportError:
    MODBUS_AVAILABLE = False
    ModbusTcpClient = None
    ModbusException = Exception


class ModbusSensor(BaseSensor):
    """
    Modbus协议传感器类
    
    支持Modbus TCP/RTU协议的工业传感器通信
    """
    
    # Modbus寄存器映射配置
    # 根据实际传感器型号，这些映射可能需要调整
    REGISTER_MAPS = {
        'electricity': {
            'voltage': {'register': 0, 'type': 'holding', 'scale': 0.1, 'unit': 'V'},
            'current': {'register': 1, 'type': 'holding', 'scale': 0.1, 'unit': 'A'},
            'power': {'register': 2, 'type': 'holding', 'scale': 0.1, 'unit': 'W'},
            'energy': {'register': 3, 'type': 'holding', 'scale': 0.01, 'unit': 'kWh'}
        },
        'water': {
            'flow_rate': {'register': 0, 'type': 'holding', 'scale': 0.01, 'unit': 'm³/s'},
            'total_volume': {'register': 1, 'type': 'holding', 'scale': 0.01, 'unit': 'm³'},
            'pressure': {'register': 2, 'type': 'holding', 'scale': 0.01, 'unit': 'MPa'}
        },
        'gas': {
            'flow_rate': {'register': 0, 'type': 'holding', 'scale': 0.01, 'unit': 'm³/s'},
            'total_volume': {'register': 1, 'type': 'holding', 'scale': 0.01, 'unit': 'm³'}
        }
    }
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化Modbus传感器
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
        """
        super().__init__(config)
        
        self.sensor_type = config.get('type', 'electricity')
        self.unit_id = config.get('unit_id', 1)  # Modbus从站地址
        self.client: Optional[ModbusTcpClient] = None
        
        # 获取寄存器映射
        self.register_map = self.REGISTER_MAPS.get(self.sensor_type, {})
        
        # 检查Modbus库是否可用
        if not MODBUS_AVAILABLE:
            self.logger.warning("pymodbus库未安装，将使用模拟模式")
            self.use_simulation = True
        else:
            self.use_simulation = False
    
    def connect(self) -> bool:
        """
        连接到Modbus传感器
        
        Returns:
            bool: 连接成功返回True，失败返回False
        """
        if self.use_simulation:
            self.logger.info("使用模拟模式连接Modbus传感器")
            self.is_connected = True
            return True
        
        try:
            # 创建Modbus TCP客户端
            self.client = ModbusTcpClient(
                host=self.ip_address,
                port=self.port,
                timeout=5
            )
            
            # 尝试连接
            if self.client.connect():
                self.logger.info(f"成功连接到Modbus传感器: {self.ip_address}:{self.port}")
                self.is_connected = True
                return True
            else:
                self.logger.error(f"无法连接到Modbus传感器: {self.ip_address}:{self.port}")
                self.is_connected = False
                return False
                
        except Exception as e:
            self.logger.error(f"连接Modbus传感器时发生错误: {e}")
            self.is_connected = False
            return False
    
    def disconnect(self) -> bool:
        """
        断开与Modbus传感器的连接
        
        Returns:
            bool: 总是返回True
        """
        if self.use_simulation:
            self.is_connected = False
            return True
        
        if self.client:
            try:
                self.client.close()
                self.logger.info(f"已断开与Modbus传感器的连接: {self.ip_address}")
            except Exception as e:
                self.logger.error(f"断开连接时发生错误: {e}")
        
        self.is_connected = False
        return True
    
    def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取Modbus传感器数据
        
        Returns:
            Optional[Dict[str, Any]]: 读取到的数据，失败返回None
        """
        if not self.is_connected:
            self.logger.warning(f"传感器 {self.sensor_id} 未连接，无法读取数据")
            return None
        
        if self.use_simulation:
            return self._simulate_read_data()
        
        try:
            sensor_data = {}
            
            # 读取每个数据点
            for data_point, reg_config in self.register_map.items():
                register = reg_config['register']
                reg_type = reg_config['type']
                scale = reg_config['scale']
                
                # 根据寄存器类型选择读取方法
                if reg_type == 'holding':
                    # 读取保持寄存器
                    result = self.client.read_holding_registers(
                        address=register,
                        count=1,
                        slave=self.unit_id
                    )
                elif reg_type == 'input':
                    # 读取输入寄存器
                    result = self.client.read_input_registers(
                        address=register,
                        count=1,
                        slave=self.unit_id
                    )
                else:
                    continue
                
                # 检查是否有错误
                if result.isError():
                    self.logger.warning(f"读取寄存器 {register} 时发生错误")
                    continue
                
                # 解析数据
                raw_value = result.registers[0]
                scaled_value = raw_value * scale
                
                # 四舍五入到合适的小数位
                if scale < 0.01:
                    scaled_value = round(scaled_value, 4)
                elif scale < 0.1:
                    scaled_value = round(scaled_value, 2)
                else:
                    scaled_value = round(scaled_value, 1)
                
                sensor_data[data_point] = scaled_value
            
            # 格式化数据
            if sensor_data:
                formatted_data = self.format_data(sensor_data)
                self.logger.debug(f"读取到Modbus数据: {sensor_data}")
                return formatted_data
            else:
                self.logger.warning(f"未能读取任何数据点")
                return None
                
        except ModbusException as e:
            self.logger.error(f"Modbus通信错误: {e}")
            return None
        except Exception as e:
            self.logger.error(f"读取Modbus数据时发生错误: {e}")
            return None
    
    def _simulate_read_data(self) -> Optional[Dict[str, Any]]:
        """
        模拟读取Modbus数据（当pymodbus库不可用时）
        
        Returns:
            Optional[Dict[str, Any]]: 模拟的传感器数据
        """
        import random
        
        sensor_data = {}
        
        for data_point, reg_config in self.register_map.items():
            # 根据数据类型生成合理的模拟值
            if data_point == 'voltage':
                value = 220.0 + random.uniform(-5.0, 5.0)
            elif data_point == 'current':
                value = 5.0 + random.uniform(-0.5, 0.5)
            elif data_point == 'power':
                value = 1100.0 + random.uniform(-50.0, 50.0)
            elif data_point == 'energy':
                # 累积值，持续增长
                if not hasattr(self, '_simulated_energy'):
                    self._simulated_energy = 100.0
                self._simulated_energy += random.uniform(0.001, 0.01)
                value = self._simulated_energy
            elif data_point == 'flow_rate':
                value = 0.5 + random.uniform(-0.1, 0.1)
            elif data_point == 'total_volume':
                # 累积值
                if not hasattr(self, '_simulated_volume'):
                    self._simulated_volume = 500.0
                self._simulated_volume += random.uniform(0.001, 0.01)
                value = self._simulated_volume
            elif data_point == 'pressure':
                value = 0.3 + random.uniform(-0.02, 0.02)
            else:
                value = reg_config.get('scale', 1.0) * random.uniform(0.9, 1.1)
            
            sensor_data[data_point] = round(value, 2)
        
        # 格式化数据
        formatted_data = self.format_data(sensor_data)
        self.logger.debug(f"读取到模拟Modbus数据: {sensor_data}")
        return formatted_data
    
    def write_register(self, register: int, value: int) -> bool:
        """
        写入Modbus保持寄存器
        
        Args:
            register (int): 寄存器地址
            value (int): 要写入的值
            
        Returns:
            bool: 写入成功返回True
        """
        if self.use_simulation:
            self.logger.info(f"模拟写入寄存器 {register}: {value}")
            return True
        
        if not self.is_connected or not self.client:
            return False
        
        try:
            result = self.client.write_register(
                address=register,
                value=value,
                slave=self.unit_id
            )
            
            if not result.isError():
                self.logger.info(f"成功写入寄存器 {register}: {value}")
                return True
            else:
                self.logger.error(f"写入寄存器 {register} 失败")
                return False
                
        except Exception as e:
            self.logger.error(f"写入寄存器时发生错误: {e}")
            return False
