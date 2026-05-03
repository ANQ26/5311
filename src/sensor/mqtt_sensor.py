"""
MQTT协议传感器模块

实现MQTT协议的传感器数据订阅和接收
"""

import json
import time
import threading
from typing import Dict, Any, Optional, List
from datetime import datetime
from .base_sensor import BaseSensor

# 尝试导入MQTT库（可选）
try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False
    mqtt = None


class MQTTSensor(BaseSensor):
    """
    MQTT协议传感器类
    
    通过MQTT协议订阅传感器发布的数据
    """
    
    def __init__(self, config: Dict[str, Any], mqtt_broker_config: Dict[str, Any] = None):
        """
        初始化MQTT传感器
        
        Args:
            config (Dict[str, Any]): 传感器配置字典
            mqtt_broker_config (Dict[str, Any]): MQTT broker配置（可选）
        """
        super().__init__(config)
        
        self.sensor_type = config.get('type', 'temperature')
        
        # MQTT相关配置
        if mqtt_broker_config is None:
            mqtt_broker_config = {}
        
        self.broker_host = mqtt_broker_config.get('broker', config.get('ip_address', 'localhost'))
        self.broker_port = mqtt_broker_config.get('port', config.get('port', 1883))
        self.keepalive = mqtt_broker_config.get('keepalive', 60)
        self.topic_prefix = mqtt_broker_config.get('topic_prefix', 'campus/sensors')
        self.username = mqtt_broker_config.get('username', '')
        self.password = mqtt_broker_config.get('password', '')
        self.qos = mqtt_broker_config.get('qos', 1)
        
        # 构建订阅主题
        self.topic = f"{self.topic_prefix}/{self.sensor_type}/{self.sensor_id}"
        
        # MQTT客户端
        self.client: Optional[mqtt.Client] = None
        self._client_lock = threading.Lock()
        
        # 消息接收缓冲区
        self._message_buffer: List[Dict[str, Any]] = []
        self._buffer_max_size = 100
        
        # 检查MQTT库是否可用
        if not MQTT_AVAILABLE:
            self.logger.warning("paho-mqtt库未安装，将使用模拟模式")
            self.use_simulation = True
        else:
            self.use_simulation = False
        
        # 模拟数据生成器
        self._simulation_thread: Optional[threading.Thread] = None
        self._simulation_running = False
    
    def connect(self) -> bool:
        """
        连接到MQTT broker并订阅主题
        
        Returns:
            bool: 连接成功返回True，失败返回False
        """
        if self.use_simulation:
            return self._start_simulation()
        
        try:
            # 创建MQTT客户端
            client_id = f"edge_gateway_{self.sensor_id}_{int(time.time())}"
            self.client = mqtt.Client(client_id=client_id)
            
            # 设置用户名密码（如果有）
            if self.username and self.password:
                self.client.username_pw_set(self.username, self.password)
            
            # 设置回调函数
            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message
            self.client.on_disconnect = self._on_disconnect
            
            # 连接到broker
            self.logger.info(f"连接到MQTT broker: {self.broker_host}:{self.broker_port}")
            self.client.connect(
                host=self.broker_host,
                port=self.broker_port,
                keepalive=self.keepalive
            )
            
            # 启动网络循环（非阻塞）
            self.client.loop_start()
            
            # 等待连接完成
            timeout = 10
            start_time = time.time()
            while not self.is_connected and (time.time() - start_time) < timeout:
                time.sleep(0.1)
            
            if self.is_connected:
                self.logger.info(f"成功连接到MQTT broker，订阅主题: {self.topic}")
                return True
            else:
                self.logger.error(f"连接MQTT broker超时")
                return False
                
        except Exception as e:
            self.logger.error(f"连接MQTT broker时发生错误: {e}")
            self.is_connected = False
            return False
    
    def disconnect(self) -> bool:
        """
        断开MQTT连接
        
        Returns:
            bool: 总是返回True
        """
        if self.use_simulation:
            return self._stop_simulation()
        
        if self.client:
            try:
                # 取消订阅
                self.client.unsubscribe(self.topic)
                
                # 停止网络循环并断开连接
                self.client.loop_stop()
                self.client.disconnect()
                
                self.logger.info(f"已断开MQTT连接，主题: {self.topic}")
            except Exception as e:
                self.logger.error(f"断开MQTT连接时发生错误: {e}")
        
        self.is_connected = False
        return True
    
    def read_data(self) -> Optional[Dict[str, Any]]:
        """
        读取最新的传感器数据
        
        Returns:
            Optional[Dict[str, Any]]: 最新的传感器数据，没有则返回None
        """
        if self.use_simulation:
            return self._simulate_read_data()
        
        with self._client_lock:
            if not self._message_buffer:
                return None
            
            # 获取最新的消息
            latest_message = self._message_buffer[-1]
            
            # 格式化数据
            formatted_data = self.format_data(latest_message['data'])
            
            self.logger.debug(f"读取到MQTT数据: {latest_message['data']}")
            return formatted_data
    
    def get_all_messages(self, clear: bool = False) -> List[Dict[str, Any]]:
        """
        获取缓冲区中的所有消息
        
        Args:
            clear (bool): 是否清空缓冲区
            
        Returns:
            List[Dict[str, Any]]: 消息列表
        """
        with self._client_lock:
            messages = list(self._message_buffer)
            if clear:
                self._message_buffer.clear()
            return messages
    
    def _on_connect(self, client, userdata, flags, rc):
        """
        MQTT连接回调函数
        """
        if rc == 0:
            self.logger.info(f"MQTT连接成功，返回码: {rc}")
            self.is_connected = True
            
            # 订阅主题
            client.subscribe(self.topic, qos=self.qos)
            self.logger.info(f"已订阅主题: {self.topic}")
        else:
            self.logger.error(f"MQTT连接失败，返回码: {rc}")
            self.is_connected = False
    
    def _on_message(self, client, userdata, msg):
        """
        MQTT消息接收回调函数
        """
        try:
            # 解析消息
            payload = msg.payload.decode('utf-8')
            data = json.loads(payload)
            
            # 添加到缓冲区
            with self._client_lock:
                self._message_buffer.append({
                    'topic': msg.topic,
                    'data': data,
                    'timestamp': time.time()
                })
                
                # 限制缓冲区大小
                if len(self._message_buffer) > self._buffer_max_size:
                    self._message_buffer = self._message_buffer[-self._buffer_max_size:]
            
            self.logger.debug(f"收到MQTT消息: {data}")
            
        except json.JSONDecodeError as e:
            self.logger.warning(f"解析MQTT消息失败: {e}")
        except Exception as e:
            self.logger.error(f"处理MQTT消息时发生错误: {e}")
    
    def _on_disconnect(self, client, userdata, rc):
        """
        MQTT断开连接回调函数
        """
        self.is_connected = False
        if rc != 0:
            self.logger.warning(f"MQTT连接意外断开，返回码: {rc}")
        else:
            self.logger.info(f"MQTT连接正常断开")
    
    def _start_simulation(self) -> bool:
        """
        启动模拟数据生成器
        
        Returns:
            bool: 总是返回True
        """
        self.logger.info("启动MQTT传感器模拟模式")
        
        # 启动模拟数据生成线程
        self._simulation_running = True
        self._simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
        self._simulation_thread.start()
        
        self.is_connected = True
        return True
    
    def _stop_simulation(self) -> bool:
        """
        停止模拟数据生成器
        
        Returns:
            bool: 总是返回True
        """
        self._simulation_running = False
        if self._simulation_thread and self._simulation_thread.is_alive():
            self._simulation_thread.join(timeout=2)
        
        self.is_connected = False
        return True
    
    def _simulation_loop(self):
        """
        模拟数据生成循环
        """
        import random
        
        while self._simulation_running:
            # 根据传感器类型生成数据
            if self.sensor_type == 'temperature':
                data = {'temperature': round(25.0 + random.uniform(-1.0, 1.0), 2)}
            elif self.sensor_type == 'humidity':
                data = {'humidity': round(50.0 + random.uniform(-5.0, 5.0), 1)}
            elif self.sensor_type == 'occupancy':
                data = {'people_count': int(max(0, round(10 + random.uniform(-2, 2))))}
            else:
                # 默认数据
                data = {'value': round(random.uniform(0, 100), 2)}
            
            # 添加到缓冲区
            with self._client_lock:
                self._message_buffer.append({
                    'topic': self.topic,
                    'data': data,
                    'timestamp': time.time()
                })
                
                # 限制缓冲区大小
                if len(self._message_buffer) > self._buffer_max_size:
                    self._message_buffer = self._message_buffer[-self._buffer_max_size:]
            
            # 等待一段时间（模拟实际传感器的发布频率）
            time.sleep(5)
    
    def _simulate_read_data(self) -> Optional[Dict[str, Any]]:
        """
        模拟读取数据
        
        Returns:
            Optional[Dict[str, Any]]: 最新的模拟数据
        """
        with self._client_lock:
            if not self._message_buffer:
                return None
            
            latest_message = self._message_buffer[-1]
            formatted_data = self.format_data(latest_message['data'])
            
            return formatted_data
    
    def publish_data(self, data: Dict[str, Any]) -> bool:
        """
        发布数据到MQTT主题（用于测试）
        
        Args:
            data (Dict[str, Any]): 要发布的数据
            
        Returns:
            bool: 发布成功返回True
        """
        if self.use_simulation:
            # 模拟模式下直接添加到缓冲区
            with self._client_lock:
                self._message_buffer.append({
                    'topic': self.topic,
                    'data': data,
                    'timestamp': time.time()
                })
            return True
        
        if not self.is_connected or not self.client:
            return False
        
        try:
            payload = json.dumps(data, ensure_ascii=False)
            result = self.client.publish(
                topic=self.topic,
                payload=payload,
                qos=self.qos
            )
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                self.logger.debug(f"成功发布数据到主题 {self.topic}: {data}")
                return True
            else:
                self.logger.error(f"发布数据失败，返回码: {result.rc}")
                return False
                
        except Exception as e:
            self.logger.error(f"发布数据时发生错误: {e}")
            return False
