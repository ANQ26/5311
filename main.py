"""
基于边缘计算的数字孪生校园能耗优化系统

主程序入口
"""

import sys
import os
import time
import logging
from datetime import datetime
from typing import Dict, Any

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.config_loader import ConfigLoader
from src.data_collector import DataCollector
from src.data_storage.database import DatabaseManager
from src.edge_processing.data_cleaner import DataCleaner
from src.edge_processing.anomaly_detector import AnomalyDetector
from src.edge_processing.data_aggregator import DataAggregator


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CampusEnergySystem:
    """
    校园能耗优化系统主类
    
    整合数据采集、边缘计算预处理、数据存储等功能
    """
    
    def __init__(self, use_simulation: bool = True):
        """
        初始化系统
        
        Args:
            use_simulation (bool): 是否使用模拟模式
        """
        self.use_simulation = use_simulation
        
        logger.info("=" * 60)
        logger.info("基于边缘计算的数字孪生校园能耗优化系统")
        logger.info("=" * 60)
        
        # 加载配置
        logger.info("\n[1/5] 加载系统配置...")
        self.config_loader = ConfigLoader()
        
        # 初始化数据采集器
        logger.info("\n[2/5] 初始化数据采集器...")
        self.data_collector = DataCollector(
            config_loader=self.config_loader,
            use_simulation=use_simulation
        )
        
        # 初始化数据库管理器
        logger.info("\n[3/5] 初始化数据库管理器...")
        self.db_manager = DatabaseManager(config_loader=self.config_loader)
        
        # 初始化边缘计算处理器
        logger.info("\n[4/5] 初始化边缘计算处理器...")
        self._init_edge_processors()
        
        # 系统状态
        self.is_running = False
        
        logger.info("\n[5/5] 系统初始化完成！")
        logger.info("-" * 60)
    
    def _init_edge_processors(self) -> None:
        """
        初始化边缘计算处理器
        """
        # 获取预处理配置
        preprocessing_config = self.config_loader.get_data_preprocessing_config()
        
        # 数据清洗器
        cleaner_config = preprocessing_config.get('data_cleaning', {})
        self.data_cleaner = DataCleaner(cleaner_config)
        logger.info("  ✓ 数据清洗器已初始化")
        
        # 异常检测器
        anomaly_config = preprocessing_config.get('anomaly_detection', {})
        self.anomaly_detector = AnomalyDetector(anomaly_config)
        logger.info("  ✓ 异常检测器已初始化")
        
        # 数据聚合器
        aggregation_config = preprocessing_config.get('data_aggregation', {})
        self.data_aggregator = DataAggregator(aggregation_config)
        logger.info("  ✓ 数据聚合器已初始化")
    
    def start(self, collection_interval: int = None) -> bool:
        """
        启动系统
        
        Args:
            collection_interval (int): 数据采集间隔（秒）
            
        Returns:
            bool: 启动成功返回True
        """
        if self.is_running:
            logger.warning("系统已在运行中")
            return False
        
        logger.info("\n启动校园能耗优化系统...")
        
        # 连接传感器
        logger.info("连接传感器...")
        connection_results = self.data_collector.connect_all_sensors()
        
        connected_count = sum(1 for v in connection_results.values() if v)
        total_count = len(connection_results)
        logger.info(f"传感器连接状态: {connected_count}/{total_count}")
        
        # 注册数据处理回调
        self.data_collector.register_data_callback(self._process_data)
        
        # 启动周期性采集
        if collection_interval is None:
            collection_interval = self.config_loader.get_collection_interval()
        
        self.data_collector.start_collection(interval=collection_interval)
        self.is_running = True
        
        logger.info(f"系统已启动，采集间隔: {collection_interval} 秒")
        logger.info("按 Ctrl+C 停止系统")
        
        return True
    
    def stop(self) -> bool:
        """
        停止系统
        
        Returns:
            bool: 停止成功返回True
        """
        if not self.is_running:
            logger.warning("系统未在运行")
            return False
        
        logger.info("\n停止校园能耗优化系统...")
        
        # 停止数据采集
        self.data_collector.stop_collection()
        
        self.is_running = False
        
        # 输出统计信息
        self._print_statistics()
        
        logger.info("系统已停止")
        return True
    
    def _process_data(self, data: Dict[str, Any]) -> None:
        """
        处理采集到的数据（回调函数）
        
        Args:
            data (Dict[str, Any]): 传感器数据
        """
        sensor_id = data.get('sensor_id', 'unknown')
        
        # 1. 数据清洗
        cleaned_data, clean_report = self.data_cleaner.clean_single(data)
        
        # 2. 异常检测
        is_anomaly, anomaly_report = self.anomaly_detector.detect_single(cleaned_data)
        
        if is_anomaly:
            logger.warning(f"检测到异常数据: {sensor_id} - {anomaly_report['anomalies']}")
        
        # 3. 添加到聚合缓冲区
        self.data_aggregator.add_data(cleaned_data)
        
        # 4. 存储到数据库
        try:
            record_id = self.db_manager.insert_sensor_data(cleaned_data)
            logger.debug(f"数据已存储: {sensor_id}, 记录ID: {record_id}")
        except Exception as e:
            logger.error(f"数据存储失败: {e}")
    
    def run_once(self) -> Dict[str, Any]:
        """
        运行一次数据采集和处理
        
        Returns:
            Dict[str, Any]: 处理结果统计
        """
        logger.info("\n执行一次数据采集和处理...")
        
        # 连接传感器
        self.data_collector.connect_all_sensors()
        
        # 采集数据
        raw_data = self.data_collector.collect_all()
        logger.info(f"采集到 {len(raw_data)} 条原始数据")
        
        # 处理数据
        processed_count = 0
        anomaly_count = 0
        
        for data in raw_data:
            # 清洗
            cleaned_data, _ = self.data_cleaner.clean_single(data)
            
            # 异常检测
            is_anomaly, _ = self.anomaly_detector.detect_single(cleaned_data)
            if is_anomaly:
                anomaly_count += 1
            
            # 聚合
            self.data_aggregator.add_data(cleaned_data)
            
            # 存储
            self.db_manager.insert_sensor_data(cleaned_data)
            processed_count += 1
        
        # 执行聚合
        aggregated_results = self.data_aggregator.aggregate_all(force=True)
        aggregated_count = sum(len(v) for v in aggregated_results.values())
        
        # 存储聚合结果
        for sensor_id, agg_list in aggregated_results.items():
            for agg_data in agg_list:
                self.db_manager.insert_aggregated_data(agg_data)
        
        logger.info(f"处理完成: 处理 {processed_count} 条, 异常 {anomaly_count} 条, 聚合 {aggregated_count} 条")
        
        return {
            'raw_count': len(raw_data),
            'processed_count': processed_count,
            'anomaly_count': anomaly_count,
            'aggregated_count': aggregated_count
        }
    
    def _print_statistics(self) -> None:
        """
        打印统计信息
        """
        logger.info("\n" + "=" * 60)
        logger.info("系统运行统计")
        logger.info("=" * 60)
        
        # 数据采集统计
        collector_stats = self.data_collector.get_statistics()
        logger.info(f"\n数据采集:")
        logger.info(f"  传感器数量: {collector_stats['sensor_count']}")
        logger.info(f"  连接数量: {collector_stats['connected_count']}")
        logger.info(f"  总读取次数: {collector_stats['total_readings']}")
        logger.info(f"  失败次数: {collector_stats['failed_readings']}")
        logger.info(f"  成功率: {collector_stats['success_rate']:.2%}")
        
        # 数据清洗统计
        cleaner_stats = self.data_cleaner.get_statistics()
        logger.info(f"\n数据清洗:")
        logger.info(f"  总记录数: {cleaner_stats['total_records']}")
        logger.info(f"  处理缺失值: {cleaner_stats['missing_handled']}")
        logger.info(f"  去除重复: {cleaner_stats['duplicates_removed']}")
        
        # 异常检测统计
        anomaly_stats = self.anomaly_detector.get_statistics()
        logger.info(f"\n异常检测:")
        logger.info(f"  总检测次数: {anomaly_stats['total_checks']}")
        logger.info(f"  检测到异常: {anomaly_stats['anomalies_detected']}")
        logger.info(f"  异常率: {anomaly_stats['anomaly_rate']:.2%}")
        
        # 数据聚合统计
        aggregator_stats = self.data_aggregator.get_statistics()
        logger.info(f"\n数据聚合:")
        logger.info(f"  总数据点: {aggregator_stats['total_data_points']}")
        logger.info(f"  聚合次数: {aggregator_stats['aggregations_created']}")
        
        # 数据库统计
        db_stats = self.db_manager.get_statistics()
        logger.info(f"\n数据存储:")
        logger.info(f"  总记录数: {db_stats['total_records']}")
        logger.info(f"  未同步: {db_stats['unsynced_records']}")
        logger.info(f"  传感器数: {db_stats['sensor_count']}")
        if db_stats['earliest_time']:
            logger.info(f"  时间范围: {db_stats['earliest_time']} ~ {db_stats['latest_time']}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """
        获取系统状态
        
        Returns:
            Dict[str, Any]: 系统状态信息
        """
        return {
            'is_running': self.is_running,
            'use_simulation': self.use_simulation,
            'timestamp': datetime.now().isoformat(),
            'collector': self.data_collector.get_statistics(),
            'cleaner': self.data_cleaner.get_statistics(),
            'anomaly_detector': self.anomaly_detector.get_statistics(),
            'aggregator': self.data_aggregator.get_statistics(),
            'database': self.db_manager.get_statistics()
        }


def main():
    """
    主函数
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description='基于边缘计算的数字孪生校园能耗优化系统'
    )
    parser.add_argument(
        '--mode',
        choices=['run_once', 'continuous', 'demo'],
        default='run_once',
        help='运行模式: run_once(单次运行), continuous(持续运行), demo(演示模式)'
    )
    parser.add_argument(
        '--interval',
        type=int,
        default=None,
        help='数据采集间隔（秒），默认从配置文件读取'
    )
    parser.add_argument(
        '--no-simulation',
        action='store_true',
        help='禁用模拟模式，使用真实传感器连接'
    )
    
    args = parser.parse_args()
    
    # 创建系统实例
    use_simulation = not args.no_simulation
    system = CampusEnergySystem(use_simulation=use_simulation)
    
    try:
        if args.mode == 'run_once':
            # 单次运行
            system.run_once()
            
        elif args.mode == 'continuous':
            # 持续运行
            system.start(collection_interval=args.interval)
            
            # 保持运行
            while system.is_running:
                time.sleep(1)
                
        elif args.mode == 'demo':
            # 演示模式
            logger.info("\n" + "=" * 60)
            logger.info("演示模式")
            logger.info("=" * 60)
            
            # 连接传感器
            system.data_collector.connect_all_sensors()
            
            # 采集3轮数据
            for i in range(3):
                logger.info(f"\n--- 第 {i+1} 轮采集 ---")
                system.run_once()
                
                # 打印当前状态
                status = system.get_system_status()
                logger.info(f"\n当前状态:")
                logger.info(f"  数据库记录数: {status['database']['total_records']}")
                logger.info(f"  检测到异常: {status['anomaly_detector']['anomalies_detected']}")
                
                if i < 2:
                    logger.info("\n等待5秒后进行下一轮采集...")
                    time.sleep(5)
            
            # 打印最终统计
            system._print_statistics()
            
    except KeyboardInterrupt:
        logger.info("\n检测到用户中断，正在停止系统...")
        if system.is_running:
            system.stop()
    except Exception as e:
        logger.error(f"系统运行时发生错误: {e}", exc_info=True)
        if system.is_running:
            system.stop()
        sys.exit(1)
    
    logger.info("\n系统已退出")


if __name__ == '__main__':
    main()
