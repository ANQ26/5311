# 基于边缘计算的数字孪生校园能耗优化系统

## 项目概述

本项目旨在构建一个融合物联网、边缘计算与数字孪生技术的校园能源管理闭环系统。通过在校园关键节点部署低功耗传感器采集水电气实时数据，利用边缘网关进行本地清洗与异常检测，并在云端构建高保真3D可视化数字孪生体。

### 核心功能

- **传感器数据采集**: 支持Modbus、MQTT等多种工业协议，兼容真实硬件和模拟模式
- **边缘计算预处理**: 本地数据清洗、异常检测、时间序列聚合
- **数据持久化存储**: SQLite数据库，支持原始数据和聚合数据存储
- **云端同步机制**: 本地缓存 + 增量同步，支持离线运行

## 项目结构

```
5311/
├── config/                     # 配置文件目录
│   ├── sensor_config.yaml      # 传感器和建筑配置
│   └── edge_config.yaml        # 边缘网关配置
├── data/                       # 数据存储目录（运行时创建）
├── examples/                   # 示例代码
│   └── basic_usage.py          # 基础使用示例
├── src/                        # 源代码目录
│   ├── sensor/                 # 传感器模块
│   │   ├── __init__.py
│   │   ├── base_sensor.py      # 传感器基类
│   │   ├── simulated_sensor.py # 模拟传感器
│   │   ├── modbus_sensor.py    # Modbus协议传感器
│   │   ├── mqtt_sensor.py      # MQTT协议传感器
│   │   └── sensor_factory.py   # 传感器工厂
│   ├── data_storage/           # 数据存储模块
│   │   ├── __init__.py
│   │   └── database.py         # SQLite数据库管理
│   ├── edge_processing/        # 边缘计算模块
│   │   ├── __init__.py
│   │   ├── data_cleaner.py     # 数据清洗
│   │   ├── anomaly_detector.py # 异常检测
│   │   └── data_aggregator.py  # 数据聚合
│   ├── __init__.py
│   ├── config_loader.py        # 配置加载器
│   └── data_collector.py       # 数据采集管理器
├── main.py                      # 主程序入口
├── requirements.txt             # Python依赖包
├── LICENSE
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行演示模式

```bash
# 单次运行模式
python main.py --mode run_once

# 演示模式（3轮采集）
python main.py --mode demo

# 持续运行模式
python main.py --mode continuous --interval 30
```

### 3. 运行基础示例

```bash
python examples/basic_usage.py
```

## 核心模块说明

### 传感器模块 (`src/sensor/`)

- **BaseSensor**: 抽象基类，定义统一接口
- **SimulatedSensor**: 模拟传感器，用于开发测试
- **ModbusSensor**: 支持Modbus TCP/RTU协议
- **MQTTSensor**: 支持MQTT发布订阅模式
- **SensorFactory**: 工厂模式创建传感器实例

### 数据采集器 (`src/data_collector.py`)

- 管理多个传感器
- 支持并行采集
- 周期性调度采集任务
- 数据回调机制

### 边缘计算预处理 (`src/edge_processing/`)

- **DataCleaner**: 处理缺失值、重复数据、时间序列插值
- **AnomalyDetector**: Z-score、百分位数、孤立森林三种检测方法
- **DataAggregator**: 多种时间窗口（1min、5min、15min、1hour），支持mean/sum/max/min/std聚合

### 数据库管理 (`src/data_storage/database.py`)

- 线程安全的SQLite操作
- 原始数据表、聚合数据表、传感器元数据表
- 数据同步标记机制
- 过期数据自动清理

## 配置说明

### 传感器配置 (`config/sensor_config.yaml`)

配置校园内的建筑和传感器信息：

```yaml
global:
  collection_interval: 30  # 采集间隔（秒）

sensor_types:
  electricity:
    name: "电力传感器"
    data_points: ["voltage", "current", "power", "energy"]
  # ... 更多传感器类型

buildings:
  - id: "bldg_001"
    name: "教学楼A座"
    sensors:
      - id: "sensor_001"
        type: "electricity"
        protocol: "modbus"
        ip_address: "192.168.1.101"
      # ... 更多传感器
```

### 边缘网关配置 (`config/edge_config.yaml`)

配置边缘计算参数：

```yaml
data_preprocessing:
  anomaly_detection:
    enabled: true
    method: "isolation_forest"  # z_score, percentile, isolation_forest
    z_score_threshold: 3.0
    
  data_cleaning:
    handle_missing: "interpolate"  # drop, interpolate, fill
    remove_duplicates: true
    
  data_aggregation:
    methods: ["mean", "sum", "max", "min"]
    time_windows: ["1min", "5min", "15min", "1hour"]

local_storage:
  retention_days: 7  # 本地数据保留天数
```

## 数据格式

### 原始传感器数据

```python
{
    'sensor_id': 'sensor_001',
    'sensor_type': 'electricity',
    'location': '1层配电室',
    'timestamp': '2024-01-15T10:00:00',
    'timestamp_unix': 1705312800.0,
    'data': {
        'voltage': 220.5,
        'current': 5.2,
        'power': 1146.6,
        'energy': 100.5
    },
    'metadata': {
        'protocol': 'modbus',
        'ip_address': '192.168.1.101',
        'reading_count': 1
    }
}
```

### 聚合数据格式

```python
{
    'sensor_id': 'sensor_001',
    'sensor_type': 'electricity',
    'aggregation_type': 'combined',
    'time_window': '5min',
    'window_start': '2024-01-15T10:00:00',
    'window_end': '2024-01-15T10:05:00',
    'data': {
        'voltage': {'mean': 220.75, 'max': 221.0, 'min': 220.5},
        'current': {'mean': 5.15, 'max': 5.2, 'min': 5.1}
    },
    'count': 10
}
```

## 扩展开发

### 添加新的传感器协议

1. 继承 `BaseSensor` 抽象类
2. 实现 `connect()`, `disconnect()`, `read_data()` 方法
3. 注册到 `SensorFactory`：

```python
from src.sensor.base_sensor import BaseSensor
from src.sensor.sensor_factory import SensorFactory

class MyCustomSensor(BaseSensor):
    def connect(self):
        # 实现连接逻辑
        pass
    
    # ... 其他方法

# 注册
SensorFactory.register_sensor_class('custom_protocol', MyCustomSensor)
```

### 添加新的异常检测方法

扩展 `AnomalyDetector` 类，添加新的检测方法。

## 技术栈

- **Python 3.8+**
- **数据处理**: NumPy, Pandas, SciPy
- **通信协议**: paho-mqtt, pymodbus
- **数据存储**: SQLite (SQLAlchemy 可选)
- **机器学习**: scikit-learn (可选，用于孤立森林)
- **配置管理**: PyYAML

## 下一步开发建议

1. **数字孪生可视化模块**: 3D校园模型和实时数据展示
2. **能耗优化引擎**: 时序预测算法（Prophet、LSTM等）
3. **云端API**: RESTful API数据同步
4. **Web管理界面**: 系统配置和数据监控
5. **告警系统**: 异常实时通知

## License

MIT License
