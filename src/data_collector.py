"""
数据采集模块

负责管理多个传感器并进行数据采集调度
"""

import time
import threading
import logging
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from .config_loader import ConfigLoader
from .sensor.sensor_factory import SensorFactory
from .sensor.base_sensor import BaseSensor


class DataCollector:
    """
    数据采集器类
    
    管理多个传感器，按照配置的间隔进行数据采集
    """
    
    def __init__(
        self,
        config_loader: Optional[ConfigLoader] = None,
        use_simulation: bool = True
    ):
        """
        初始化数据采集器
        
        Args:
            config_loader (Optional[ConfigLoader]): 配置加载器实例
            use_simulation (bool): 是否使用模拟模式
        """
        self.config_loader = config_loader or ConfigLoader()
        self.use_simulation = use_simulation
        
        # 传感器管理
        self.sensors: Dict[str, BaseSensor] = {}
        self._sensors_lock = threading.Lock()
        
        # 数据回调
        self._data_callbacks: List[Callable] = []
        
        # 采集状态
        self._is_collecting = False
        self._collect_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        # 统计信息
        self._total_readings = 0
        self._failed_readings = 0
        
        # 设置日志
        self.logger = logging.getLogger("data_collector")
        self.logger.setLevel(logging.INFO)
        
        # 从配置初始化传感器
        self._initialize_sensors_from_config()
    
    def _initialize_sensors_from_config(self) -> None:
        """
        从配置文件初始化传感器
        """
        buildings = self.config_loader.get_buildings()
        mqtt_config = self.config_loader.get_mqtt_config()
        
        for building in buildings:
            building_name = building.get('name', '未知建筑')
            self.logger.info(f"初始化建筑 {building_name} 的传感器...")
            
            for sensor_config in building.get('sensors', []):
                sensor_id = sensor_config.get('id')
                
                try:
                    # 根据模式决定使用模拟还是真实协议
                    if self.use_simulation:
                        # 强制使用模拟模式
                        sensor = SensorFactory.create_sensor(
                            sensor_config,
                            protocol='simulated'
                        )
                    else:
                        # 使用配置中的协议
                        sensor = SensorFactory.create_sensor(
                            sensor_config,
                            mqtt_broker_config=mqtt_config
                        )
                    
                    self.sensors[sensor_id] = sensor
                    self.logger.info(f"  ✓ 已创建传感器: {sensor}")
                    
                except Exception as e:
                    self.logger.error(f"  ✗ 创建传感器 {sensor_id} 失败: {e}")
        
        self.logger.info(f"共初始化了 {len(self.sensors)} 个传感器")
    
    def add_sensor(self, sensor: BaseSensor) -> bool:
        """
        手动添加传感器
        
        Args:
            sensor (BaseSensor): 传感器实例
            
        Returns:
            bool: 添加成功返回True
        """
        with self._sensors_lock:
            if sensor.sensor_id in self.sensors:
                self.logger.warning(f"传感器 {sensor.sensor_id} 已存在，将被替换")
            
            self.sensors[sensor.sensor_id] = sensor
            self.logger.info(f"已添加传感器: {sensor}")
            return True
    
    def remove_sensor(self, sensor_id: str) -> bool:
        """
        移除传感器
        
        Args:
            sensor_id (str): 传感器ID
            
        Returns:
            bool: 移除成功返回True
        """
        with self._sensors_lock:
            if sensor_id in self.sensors:
                sensor = self.sensors[sensor_id]
                if sensor.is_connected:
                    sensor.disconnect()
                
                del self.sensors[sensor_id]
                self.logger.info(f"已移除传感器: {sensor_id}")
                return True
            else:
                self.logger.warning(f"传感器 {sensor_id} 不存在")
                return False
    
    def get_sensor(self, sensor_id: str) -> Optional[BaseSensor]:
        """
        获取指定ID的传感器
        
        Args:
            sensor_id (str): 传感器ID
            
        Returns:
            Optional[BaseSensor]: 传感器实例，未找到返回None
        """
        with self._sensors_lock:
            return self.sensors.get(sensor_id)
    
    def get_all_sensors(self) -> List[BaseSensor]:
        """
        获取所有传感器列表
        
        Returns:
            List[BaseSensor]: 传感器列表
        """
        with self._sensors_lock:
            return list(self.sensors.values())
    
    def connect_all_sensors(self) -> Dict[str, bool]:
        """
        连接所有传感器
        
        Returns:
            Dict[str, bool]: 每个传感器的连接状态
        """
        self.logger.info("正在连接所有传感器...")
        
        results = {}
        with self._sensors_lock:
            for sensor_id, sensor in self.sensors.items():
                try:
                    results[sensor_id] = sensor.connect()
                    if results[sensor_id]:
                        self.logger.info(f"  ✓ 传感器 {sensor_id} 连接成功")
                    else:
                        self.logger.error(f"  ✗ 传感器 {sensor_id} 连接失败")
                except Exception as e:
                    self.logger.error(f"  ✗ 传感器 {sensor_id} 连接异常: {e}")
                    results[sensor_id] = False
        
        return results
    
    def disconnect_all_sensors(self) -> Dict[str, bool]:
        """
        断开所有传感器连接
        
        Returns:
            Dict[str, bool]: 每个传感器的断开状态
        """
        self.logger.info("正在断开所有传感器连接...")
        
        results = {}
        with self._sensors_lock:
            for sensor_id, sensor in self.sensors.items():
                try:
                    results[sensor_id] = sensor.disconnect()
                    self.logger.info(f"  传感器 {sensor_id} 已断开连接")
                except Exception as e:
                    self.logger.error(f"  传感器 {sensor_id} 断开连接异常: {e}")
                    results[sensor_id] = False
        
        return results
    
    def collect_single(self, sensor_id: str) -> Optional[Dict[str, Any]]:
        """
        采集单个传感器的数据
        
        Args:
            sensor_id (str): 传感器ID
            
        Returns:
            Optional[Dict[str, Any]]: 采集到的数据，失败返回None
        """
        with self._sensors_lock:
            sensor = self.sensors.get(sensor_id)
        
        if sensor is None:
            self.logger.error(f"传感器 {sensor_id} 不存在")
            return None
        
        try:
            # 确保传感器已连接
            if not sensor.is_connected:
                self.logger.warning(f"传感器 {sensor_id} 未连接，尝试连接...")
                if not sensor.connect():
                    self.logger.error(f"无法连接到传感器 {sensor_id}")
                    return None
            
            # 读取数据
            data = sensor.read_with_retry(max_retries=3)
            
            if data is not None:
                self._total_readings += 1
                self.logger.debug(f"成功采集传感器 {sensor_id} 的数据")
                return data
            else:
                self._failed_readings += 1
                self.logger.warning(f"传感器 {sensor_id} 数据采集失败")
                return None
                
        except Exception as e:
            self._failed_readings += 1
            self.logger.error(f"采集传感器 {sensor_id} 数据时发生异常: {e}")
            return None
    
    def collect_all(self, parallel: bool = True) -> List[Dict[str, Any]]:
        """
        采集所有传感器的数据
        
        Args:
            parallel (bool): 是否并行采集
            
        Returns:
            List[Dict[str, Any]]: 所有成功采集的数据
        """
        self.logger.info("开始采集所有传感器数据...")
        
        sensor_ids = list(self.sensors.keys())
        results = []
        
        if parallel and len(sensor_ids) > 1:
            # 并行采集
            with ThreadPoolExecutor(max_workers=min(10, len(sensor_ids))) as executor:
                # 提交所有采集任务
                future_to_sensor = {
                    executor.submit(self.collect_single, sensor_id): sensor_id
                    for sensor_id in sensor_ids
                }
                
                # 收集结果
                for future in as_completed(future_to_sensor):
                    sensor_id = future_to_sensor[future]
                    try:
                        data = future.result()
                        if data is not None:
                            results.append(data)
                    except Exception as e:
                        self.logger.error(f"传感器 {sensor_id} 采集任务异常: {e}")
        else:
            # 串行采集
            for sensor_id in sensor_ids:
                data = self.collect_single(sensor_id)
                if data is not None:
                    results.append(data)
        
        success_count = len(results)
        total_count = len(sensor_ids)
        self.logger.info(f"数据采集完成: 成功 {success_count}/{total_count}")
        
        return results
    
    def register_data_callback(self, callback: Callable) -> None:
        """
        注册数据回调函数
        
        当采集到数据时，会调用所有已注册的回调函数
        
        Args:
            callback (Callable): 回调函数，接收一个参数：数据字典
        """
        if callable(callback):
            self._data_callbacks.append(callback)
            self.logger.info(f"已注册数据回调函数: {callback.__name__}")
        else:
            self.logger.error("回调函数不是可调用对象")
    
    def unregister_data_callback(self, callback: Callable) -> bool:
        """
        注销数据回调函数
        
        Args:
            callback (Callable): 要注销的回调函数
            
        Returns:
            bool: 注销成功返回True
        """
        if callback in self._data_callbacks:
            self._data_callbacks.remove(callback)
            self.logger.info(f"已注销数据回调函数: {callback.__name__}")
            return True
        return False
    
    def _notify_callbacks(self, data: Dict[str, Any]) -> None:
        """
        通知所有回调函数
        
        Args:
            data (Dict[str, Any]): 采集到的数据
        """
        for callback in self._data_callbacks:
            try:
                callback(data)
            except Exception as e:
                self.logger.error(f"数据回调函数执行异常: {e}")
    
    def start_collection(
        self,
        interval: Optional[int] = None,
        parallel: bool = True
    ) -> bool:
        """
        启动周期性数据采集
        
        Args:
            interval (Optional[int]): 采集间隔（秒），默认从配置获取
            parallel (bool): 是否并行采集
            
        Returns:
            bool: 启动成功返回True
        """
        if self._is_collecting:
            self.logger.warning("数据采集已在运行中")
            return False
        
        # 获取采集间隔
        if interval is None:
            interval = self.config_loader.get_collection_interval()
        
        self.logger.info(f"启动周期性数据采集，间隔: {interval} 秒")
        
        # 连接所有传感器
        self.connect_all_sensors()
        
        # 设置运行状态
        self._is_collecting = True
        self._stop_event.clear()
        
        # 定义采集线程函数
        def collection_loop():
            while not self._stop_event.is_set():
                try:
                    # 采集数据
                    all_data = self.collect_all(parallel=parallel)
                    
                    # 通知回调函数
                    for data in all_data:
                        self._notify_callbacks(data)
                    
                except Exception as e:
                    self.logger.error(f"采集循环异常: {e}")
                
                # 等待下一次采集
                self._stop_event.wait(interval)
        
        # 启动采集线程
        self._collect_thread = threading.Thread(
            target=collection_loop,
            daemon=True,
            name="DataCollectorThread"
        )
        self._collect_thread.start()
        
        self.logger.info("数据采集线程已启动")
        return True
    
    def stop_collection(self) -> bool:
        """
        停止周期性数据采集
        
        Returns:
            bool: 停止成功返回True
        """
        if not self._is_collecting:
            self.logger.warning("数据采集未在运行")
            return False
        
        self.logger.info("正在停止数据采集...")
        
        # 设置停止事件
        self._stop_event.set()
        
        # 等待线程结束
        if self._collect_thread and self._collect_thread.is_alive():
            self._collect_thread.join(timeout=5)
        
        # 断开所有传感器连接
        self.disconnect_all_sensors()
        
        self._is_collecting = False
        self.logger.info("数据采集已停止")
        return True
    
    def is_collecting(self) -> bool:
        """
        检查是否正在采集数据
        
        Returns:
            bool: 正在采集返回True
        """
        return self._is_collecting
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取采集统计信息
        
        Returns:
            Dict[str, Any]: 统计信息字典
        """
        with self._sensors_lock:
            sensor_count = len(self.sensors)
            connected_count = sum(
                1 for s in self.sensors.values() if s.is_connected
            )
        
        return {
            'sensor_count': sensor_count,
            'connected_count': connected_count,
            'total_readings': self._total_readings,
            'failed_readings': self._failed_readings,
            'success_rate': (
                self._total_readings / (self._total_readings + self._failed_readings)
                if (self._total_readings + self._failed_readings) > 0
                else 0.0
            ),
            'is_collecting': self._is_collecting,
            'timestamp': datetime.now().isoformat()
        }
    
    def __enter__(self):
        """
        上下文管理器入口
        """
        self.connect_all_sensors()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        上下文管理器出口
        """
        if self._is_collecting:
            self.stop_collection()
        else:
            self.disconnect_all_sensors()
        
        if exc_type is not None:
            self.logger.error(f"数据采集器异常: {exc_val}")
        return False
