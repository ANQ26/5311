"""
基础使用示例

演示如何使用校园能耗优化系统的核心功能
"""

import sys
import os
import time
from pprint import pprint

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from src.config_loader import ConfigLoader
from src.sensor.sensor_factory import SensorFactory
from src.data_collector import DataCollector
from src.data_storage.database import DatabaseManager
from src.edge_processing.data_cleaner import DataCleaner
from src.edge_processing.anomaly_detector import AnomalyDetector
from src.edge_processing.data_aggregator import DataAggregator


def example_config_loader():
    """
    示例1: 配置加载器使用
    """
    print("\n" + "=" * 60)
    print("示例1: 配置加载器使用")
    print("=" * 60)
    
    config = ConfigLoader()
    
    # 获取全局配置
    print("\n全局配置:")
    pprint(config.get_global_config())
    
    # 获取传感器类型
    print("\n传感器类型:")
    for sensor_type, type_config in config.get_sensor_types().items():
        print(f"  - {sensor_type}: {type_config['name']}")
    
    # 获取建筑列表
    print("\n建筑列表:")
    for building in config.get_buildings():
        print(f"  - {building['id']}: {building['name']} ({building['location']})")
        print(f"    传感器数量: {len(building.get('sensors', []))}")
    
    # 获取特定传感器
    sensor = config.get_sensor_by_id('sensor_001')
    if sensor:
        print(f"\n传感器 sensor_001 配置:")
        pprint(sensor)
    
    # 按类型获取传感器
    electricity_sensors = config.get_sensors_by_type('electricity')
    print(f"\n电力传感器数量: {len(electricity_sensors)}")
    
    return config


def example_sensor_factory():
    """
    示例2: 传感器工厂使用
    """
    print("\n" + "=" * 60)
    print("示例2: 传感器工厂使用")
    print("=" * 60)
    
    # 查看支持的协议
    print(f"\n支持的协议: {SensorFactory.get_supported_protocols()}")
    
    # 创建一个模拟传感器配置
    sensor_config = {
        'id': 'test_sensor_001',
        'type': 'temperature',
        'location': '测试房间A',
        'ip_address': '192.168.1.100',
        'port': 8080,
        'protocol': 'simulated'
    }
    
    print(f"\n创建传感器配置:")
    pprint(sensor_config)
    
    # 使用工厂创建传感器
    sensor = SensorFactory.create_sensor(sensor_config)
    print(f"\n创建的传感器: {sensor}")
    
    # 连接传感器
    print("\n连接传感器...")
    sensor.connect()
    print(f"连接状态: {sensor.is_connected}")
    
    # 读取数据
    print("\n读取数据 (5次):")
    for i in range(5):
        data = sensor.read_data()
        if data:
            print(f"  第{i+1}次: {data['data']}")
        time.sleep(0.1)
    
    # 获取传感器状态
    print(f"\n传感器状态:")
    pprint(sensor.get_status())
    
    # 断开连接
    sensor.disconnect()
    print(f"\n已断开连接")
    
    return sensor


def example_data_collector():
    """
    示例3: 数据采集器使用
    """
    print("\n" + "=" * 60)
    print("示例3: 数据采集器使用")
    print("=" * 60)
    
    # 创建数据采集器（使用模拟模式）
    collector = DataCollector(use_simulation=True)
    
    # 查看传感器数量
    print(f"\n已初始化的传感器数量: {len(collector.get_all_sensors())}")
    
    # 连接所有传感器
    print("\n连接所有传感器...")
    results = collector.connect_all_sensors()
    connected = sum(1 for v in results.values() if v)
    print(f"成功连接: {connected}/{len(results)}")
    
    # 定义数据回调函数
    def on_data_received(data):
        sensor_id = data.get('sensor_id')
        sensor_type = data.get('sensor_type')
        sensor_data = data.get('data')
        print(f"  [回调] {sensor_id} ({sensor_type}): {sensor_data}")
    
    # 注册回调
    collector.register_data_callback(on_data_received)
    
    # 单次采集所有数据
    print("\n执行单次数据采集...")
    all_data = collector.collect_all(parallel=True)
    print(f"采集到 {len(all_data)} 条数据")
    
    # 采集特定传感器的数据
    print(f"\n采集特定传感器 (sensor_001) 的数据:")
    sensor_data = collector.collect_single('sensor_001')
    if sensor_data:
        pprint(sensor_data)
    
    # 查看统计信息
    print(f"\n采集器统计:")
    pprint(collector.get_statistics())
    
    # 断开连接
    collector.disconnect_all_sensors()
    
    return collector


def example_database():
    """
    示例4: 数据库管理使用
    """
    print("\n" + "=" * 60)
    print("示例4: 数据库管理使用")
    print("=" * 60)
    
    # 使用内存数据库进行测试
    db = DatabaseManager(db_path=':memory:')
    
    print(f"\n数据库路径: {db.db_path}")
    
    # 创建一些模拟数据
    sample_data = [
        {
            'sensor_id': 'sensor_001',
            'sensor_type': 'electricity',
            'location': '1层配电室',
            'timestamp': '2024-01-15T10:00:00',
            'timestamp_unix': 1705312800.0,
            'data': {'voltage': 220.5, 'current': 5.2, 'power': 1146.6, 'energy': 100.5},
            'metadata': {'protocol': 'modbus', 'ip_address': '192.168.1.101'}
        },
        {
            'sensor_id': 'sensor_001',
            'sensor_type': 'electricity',
            'location': '1层配电室',
            'timestamp': '2024-01-15T10:01:00',
            'timestamp_unix': 1705312860.0,
            'data': {'voltage': 221.0, 'current': 5.1, 'power': 1127.1, 'energy': 100.7},
            'metadata': {'protocol': 'modbus', 'ip_address': '192.168.1.101'}
        },
        {
            'sensor_id': 'sensor_003',
            'sensor_type': 'temperature',
            'location': '3层教室301',
            'timestamp': '2024-01-15T10:00:00',
            'timestamp_unix': 1705312800.0,
            'data': {'temperature': 24.5},
            'metadata': {'protocol': 'mqtt', 'ip_address': '192.168.1.103'}
        }
    ]
    
    # 批量插入数据
    print(f"\n批量插入 {len(sample_data)} 条数据...")
    count = db.insert_batch_sensor_data(sample_data)
    print(f"成功插入: {count} 条")
    
    # 查询数据
    print(f"\n查询 sensor_001 的数据:")
    results = db.query_sensor_data(sensor_id='sensor_001')
    for row in results:
        print(f"  {row['timestamp']}: {row['data']}")
    
    # 查询未同步的数据
    print(f"\n未同步的数据数量: {len(db.get_unsynced_data())}")
    
    # 标记为已同步
    record_ids = [r['id'] for r in results]
    if record_ids:
        print(f"\n标记 {len(record_ids)} 条记录为已同步...")
        updated = db.mark_as_synced(record_ids)
        print(f"成功标记: {updated} 条")
    
    # 插入聚合数据
    print(f"\n插入聚合数据...")
    aggregated_record = {
        'sensor_id': 'sensor_001',
        'sensor_type': 'electricity',
        'aggregation_type': 'combined',
        'time_window': '5min',
        'window_start': '2024-01-15T10:00:00',
        'window_end': '2024-01-15T10:05:00',
        'window_start_unix': 1705312800.0,
        'window_end_unix': 1705313100.0,
        'data': {
            'voltage': {'mean': 220.75, 'max': 221.0, 'min': 220.5},
            'current': {'mean': 5.15, 'max': 5.2, 'min': 5.1}
        },
        'count': 2
    }
    agg_id = db.insert_aggregated_data(aggregated_record)
    print(f"聚合数据记录ID: {agg_id}")
    
    # 查询聚合数据
    print(f"\n查询聚合数据:")
    agg_results = db.query_aggregated_data(sensor_id='sensor_001')
    for row in agg_results:
        print(f"  {row['time_window']} ({row['window_start']} ~ {row['window_end']}):")
        pprint(row['data'])
    
    # 获取数据库统计
    print(f"\n数据库统计:")
    pprint(db.get_statistics())
    
    return db


def example_edge_processing():
    """
    示例5: 边缘计算预处理
    """
    print("\n" + "=" * 60)
    print("示例5: 边缘计算预处理")
    print("=" * 60)
    
    # 1. 数据清洗示例
    print("\n--- 数据清洗 ---")
    
    cleaner = DataCleaner()
    
    # 创建包含缺失值的数据
    dirty_data = {
        'sensor_id': 'sensor_001',
        'sensor_type': 'electricity',
        'timestamp': '2024-01-15T10:00:00',
        'timestamp_unix': 1705312800.0,
        'data': {
            'voltage': 220.5,
            'current': None,  # 缺失值
            'power': 1146.6,
            'energy': float('nan')  # NaN
        }
    }
    
    print(f"\n原始数据 (包含缺失值):")
    pprint(dirty_data['data'])
    
    cleaned, report = cleaner.clean_single(dirty_data)
    print(f"\n清洗后的数据:")
    pprint(cleaned['data'])
    print(f"\n清洗报告:")
    pprint(report['actions'])
    
    # 2. 异常检测示例
    print("\n--- 异常检测 ---")
    
    detector = AnomalyDetector(method='z_score', z_score_threshold=2.0)
    
    # 首先用正常数据"训练"检测器（填充历史窗口）
    normal_data_list = []
    for i in range(15):
        data = {
            'sensor_id': 'test_temp',
            'sensor_type': 'temperature',
            'timestamp': f'2024-01-15T10:{i:02d}:00',
            'timestamp_unix': 1705312800.0 + i * 60,
            'data': {'temperature': 24.0 + (i - 7) * 0.1}  # 23.3 ~ 24.7
        }
        normal_data_list.append(data)
        detector.detect_single(data)
    
    print(f"\n已用 {len(normal_data_list)} 条正常数据填充历史窗口")
    
    # 检测正常值
    normal_data = {
        'sensor_id': 'test_temp',
        'sensor_type': 'temperature',
        'timestamp': '2024-01-15T10:15:00',
        'timestamp_unix': 1705313700.0,
        'data': {'temperature': 24.5}  # 正常值
    }
    
    is_anomaly, report = detector.detect_single(normal_data)
    print(f"\n正常值检测 (24.5°C):")
    print(f"  是否异常: {is_anomaly}")
    if report['anomalies']:
        pprint(report['anomalies'][0]['details'])
    
    # 检测异常值
    anomaly_data = {
        'sensor_id': 'test_temp',
        'sensor_type': 'temperature',
        'timestamp': '2024-01-15T10:16:00',
        'timestamp_unix': 1705313760.0,
        'data': {'temperature': 50.0}  # 异常值
    }
    
    is_anomaly, report = detector.detect_single(anomaly_data)
    print(f"\n异常值检测 (50.0°C):")
    print(f"  是否异常: {is_anomaly}")
    if report['anomalies']:
        pprint(report['anomalies'][0]['details'])
    
    # 3. 数据聚合示例
    print("\n--- 数据聚合 ---")
    
    aggregator = DataAggregator(
        time_windows=['5min'],
        methods=['mean', 'sum', 'max', 'min']
    )
    
    # 添加5分钟内的数据
    import time as time_module
    base_time = time_module.time()
    
    for i in range(10):
        data = {
            'sensor_id': 'agg_test',
            'sensor_type': 'electricity',
            'timestamp': '2024-01-15T10:00:00',
            'timestamp_unix': base_time + i * 30,  # 每30秒一个数据
            'data': {
                'voltage': 220.0 + i * 0.5,
                'current': 5.0 + i * 0.1
            }
        }
        aggregator.add_data(data)
    
    print(f"\n已添加 10 条数据到聚合缓冲区")
    print(f"缓冲区状态:")
    pprint(aggregator.get_buffer_status())
    
    # 执行聚合
    print(f"\n执行聚合 (force=True)...")
    results = aggregator.aggregate('agg_test', force=True)
    
    for agg in results:
        print(f"\n聚合结果 ({agg['time_window']}):")
        print(f"  时间范围: {agg['window_start']} ~ {agg['window_end']}")
        print(f"  数据点数: {agg['count']}")
        print(f"  聚合数据:")
        pprint(agg['data'])
    
    # 查看统计
    print(f"\n聚合器统计:")
    pprint(aggregator.get_statistics())
    
    return cleaner, detector, aggregator


def main():
    """
    运行所有示例
    """
    print("\n" + "#" * 60)
    print("# 基于边缘计算的数字孪生校园能耗优化系统")
    print("# 基础使用示例")
    print("#" * 60)
    
    # 示例1: 配置加载器
    config = example_config_loader()
    
    # 示例2: 传感器工厂
    sensor = example_sensor_factory()
    
    # 示例3: 数据采集器
    collector = example_data_collector()
    
    # 示例4: 数据库管理
    db = example_database()
    
    # 示例5: 边缘计算预处理
    cleaner, detector, aggregator = example_edge_processing()
    
    print("\n" + "=" * 60)
    print("所有示例执行完成！")
    print("=" * 60)


if __name__ == '__main__':
    main()
