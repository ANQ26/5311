"""
数据库管理模块

负责SQLite数据库的连接、表管理和数据操作
"""

import os
import json
import sqlite3
import threading
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager

from ..config_loader import ConfigLoader


class DatabaseManager:
    """
    数据库管理器类
    
    使用SQLite存储传感器数据，支持线程安全
    """
    
    def __init__(
        self,
        db_path: Optional[str] = None,
        config_loader: Optional[ConfigLoader] = None
    ):
        """
        初始化数据库管理器
        
        Args:
            db_path (Optional[str]): 数据库文件路径
            config_loader (Optional[ConfigLoader]): 配置加载器
        """
        self.config_loader = config_loader or ConfigLoader()
        
        # 获取数据库路径
        if db_path is None:
            storage_config = self.config_loader.get_local_storage_config()
            db_path = storage_config.get('sqlite_path', './data/edge_data.db')
        
        self.db_path = db_path
        
        # 确保数据库目录存在
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        
        # 线程锁
        self._lock = threading.Lock()
        
        # 日志
        self.logger = logging.getLogger("database")
        self.logger.setLevel(logging.INFO)
        
        # 初始化数据库
        self._initialize_database()
        
        self.logger.info(f"数据库管理器初始化完成: {self.db_path}")
    
    def _initialize_database(self) -> None:
        """
        初始化数据库表
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # 创建传感器数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensor_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id TEXT NOT NULL,
                    sensor_type TEXT NOT NULL,
                    location TEXT,
                    timestamp TEXT NOT NULL,
                    timestamp_unix REAL NOT NULL,
                    data_json TEXT NOT NULL,
                    metadata_json TEXT,
                    is_processed INTEGER DEFAULT 0,
                    is_synced INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sensor_id ON sensor_data(sensor_id)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sensor_type ON sensor_data(sensor_type)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_timestamp ON sensor_data(timestamp)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_timestamp_unix ON sensor_data(timestamp_unix)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_is_processed ON sensor_data(is_processed)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_is_synced ON sensor_data(is_synced)
            ''')
            
            # 创建传感器元数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensor_metadata (
                    sensor_id TEXT PRIMARY KEY,
                    sensor_type TEXT NOT NULL,
                    location TEXT,
                    building_id TEXT,
                    building_name TEXT,
                    ip_address TEXT,
                    port INTEGER,
                    protocol TEXT,
                    config_json TEXT,
                    first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
                    last_seen TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建数据聚合表（用于存储聚合后的数据）
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS aggregated_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id TEXT NOT NULL,
                    sensor_type TEXT NOT NULL,
                    aggregation_type TEXT NOT NULL,  -- min, max, mean, sum, etc.
                    time_window TEXT NOT NULL,    -- 1min, 5min, 15min, 1hour
                    window_start TEXT NOT NULL,
                    window_end TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_agg_sensor_id ON aggregated_data(sensor_id)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_agg_time_window ON aggregated_data(time_window)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_agg_window_start ON aggregated_data(window_start)
            ''')
            
            conn.commit()
            self.logger.info("数据库表初始化完成")
    
    @contextmanager
    def get_connection(self):
        """
        获取数据库连接的上下文管理器
        
        线程安全的数据库连接
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                yield conn
            finally:
                conn.close()
    
    def insert_sensor_data(self, data: Dict[str, Any]) -> int:
        """
        插入单条传感器数据
        
        Args:
            data (Dict[str, Any]): 传感器数据（包含sensor_id, sensor_type, timestamp等字段）
            
        Returns:
            int: 插入的记录ID
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO sensor_data 
                (sensor_id, sensor_type, location, timestamp, timestamp_unix, data_json, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                data.get('sensor_id'),
                data.get('sensor_type'),
                data.get('location'),
                data.get('timestamp'),
                data.get('timestamp_unix'),
                json.dumps(data.get('data', {}), ensure_ascii=False),
                json.dumps(data.get('metadata', {}), ensure_ascii=False) if data.get('metadata') else None
            ))
            
            record_id = cursor.lastrowid
            conn.commit()
            
            # 更新传感器元数据
            self._update_sensor_metadata(conn, data)
            
            self.logger.debug(f"插入传感器数据: {data.get('sensor_id')}, ID: {record_id}")
            return record_id
    
    def insert_batch_sensor_data(self, data_list: List[Dict[str, Any]]) -> int:
        """
        批量插入传感器数据
        
        Args:
            data_list (List[Dict[str, Any]]): 传感器数据列表
            
        Returns:
            int: 成功插入的记录数
        """
        if not data_list:
            return 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            records = []
            for data in data_list:
                records.append((
                    data.get('sensor_id'),
                    data.get('sensor_type'),
                    data.get('location'),
                    data.get('timestamp'),
                    data.get('timestamp_unix'),
                    json.dumps(data.get('data', {}), ensure_ascii=False),
                    json.dumps(data.get('metadata', {}), ensure_ascii=False) if data.get('metadata') else None
                ))
            
            cursor.executemany('''
                INSERT INTO sensor_data 
                (sensor_id, sensor_type, location, timestamp, timestamp_unix, data_json, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', records)
            
            count = cursor.rowcount
            conn.commit()
            
            # 更新传感器元数据
            for data in data_list:
                self._update_sensor_metadata(conn, data)
            
            self.logger.info(f"批量插入传感器数据: {count} 条")
            return count
    
    def _update_sensor_metadata(self, conn: sqlite3.Connection, data: Dict[str, Any]) -> None:
        """
        更新传感器元数据
        
        Args:
            conn (sqlite3.Connection): 数据库连接
            data (Dict[str, Any]): 传感器数据
        """
        cursor = conn.cursor()
        
        sensor_id = data.get('sensor_id')
        if not sensor_id:
            return
        
        # 检查是否已存在
        cursor.execute('SELECT sensor_id FROM sensor_metadata WHERE sensor_id = ?', (sensor_id,))
        exists = cursor.fetchone()
        
        metadata = data.get('metadata', {})
        
        if exists:
            # 更新
            cursor.execute('''
                UPDATE sensor_metadata 
                SET last_seen = CURRENT_TIMESTAMP
                WHERE sensor_id = ?
            ''', (sensor_id,))
        else:
            # 插入新记录
            cursor.execute('''
                INSERT INTO sensor_metadata 
                (sensor_id, sensor_type, location, ip_address, port, protocol)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                sensor_id,
                data.get('sensor_type'),
                data.get('location'),
                metadata.get('ip_address'),
                metadata.get('port'),
                metadata.get('protocol')
            ))
        
        conn.commit()
    
    def query_sensor_data(
        self,
        sensor_id: Optional[str] = None,
        sensor_type: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        is_processed: Optional[bool] = None,
        is_synced: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        """
        查询传感器数据
        
        Args:
            sensor_id (Optional[str]): 传感器ID过滤
            sensor_type (Optional[str]): 传感器类型过滤
            start_time (Optional[str]): 开始时间（ISO格式）
            end_time (Optional[str]): 结束时间（ISO格式）
            limit (int): 返回记录数限制
            offset (int): 偏移量
            is_processed (Optional[bool]): 是否已处理过滤
            is_synced (Optional[bool]): 是否已同步过滤
            
        Returns:
            List[Dict[str, Any]]: 查询结果列表
        """
        query = '''
            SELECT id, sensor_id, sensor_type, location, timestamp, 
                   timestamp_unix, data_json, metadata_json, 
                   is_processed, is_synced, created_at
            FROM sensor_data
            WHERE 1=1
        '''
        params = []
        
        if sensor_id:
            query += ' AND sensor_id = ?'
            params.append(sensor_id)
        
        if sensor_type:
            query += ' AND sensor_type = ?'
            params.append(sensor_type)
        
        if start_time:
            query += ' AND timestamp >= ?'
            params.append(start_time)
        
        if end_time:
            query += ' AND timestamp <= ?'
            params.append(end_time)
        
        if is_processed is not None:
            query += ' AND is_processed = ?'
            params.append(1 if is_processed else 0)
        
        if is_synced is not None:
            query += ' AND is_synced = ?'
            params.append(1 if is_synced else 0)
        
        query += ' ORDER BY timestamp_unix DESC'
        query += ' LIMIT ? OFFSET ?'
        params.extend([limit, offset])
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                result = dict(row)
                # 解析JSON字段
                if result.get('data_json'):
                    result['data'] = json.loads(result['data_json'])
                    del result['data_json']
                if result.get('metadata_json'):
                    result['metadata'] = json.loads(result['metadata_json'])
                    del result['metadata_json']
                # 转换布尔字段
                result['is_processed'] = bool(result['is_processed'])
                result['is_synced'] = bool(result['is_synced'])
                
                results.append(result)
            
            return results
    
    def get_unsynced_data(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取未同步到云端的数据
        
        Args:
            limit (int): 返回记录数限制
            
        Returns:
            List[Dict[str, Any]]: 未同步的数据列表
        """
        return self.query_sensor_data(is_synced=False, limit=limit)
    
    def get_unprocessed_data(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取未处理的数据
        
        Args:
            limit (int): 返回记录数限制
            
        Returns:
            List[Dict[str, Any]]: 未处理的数据列表
        """
        return self.query_sensor_data(is_processed=False, limit=limit)
    
    def mark_as_synced(self, record_ids: List[int]) -> int:
        """
        标记记录为已同步
        
        Args:
            record_ids (List[int]): 记录ID列表
            
        Returns:
            int: 更新的记录数
        """
        if not record_ids:
            return 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            placeholders = ','.join(['?' for _ in record_ids])
            cursor.execute(f'''
                UPDATE sensor_data 
                SET is_synced = 1 
                WHERE id IN ({placeholders})
            ''', record_ids)
            
            count = cursor.rowcount
            conn.commit()
            
            self.logger.debug(f"标记 {count} 条记录为已同步")
            return count
    
    def mark_as_processed(self, record_ids: List[int]) -> int:
        """
        标记记录为已处理
        
        Args:
            record_ids (List[int]): 记录ID列表
            
        Returns:
            int: 更新的记录数
        """
        if not record_ids:
            return 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            placeholders = ','.join(['?' for _ in record_ids])
            cursor.execute(f'''
                UPDATE sensor_data 
                SET is_processed = 1 
                WHERE id IN ({placeholders})
            ''', record_ids)
            
            count = cursor.rowcount
            conn.commit()
            
            self.logger.debug(f"标记 {count} 条记录为已处理")
            return count
    
    def insert_aggregated_data(self, aggregated_record: Dict[str, Any]) -> int:
        """
        插入聚合数据
        
        Args:
            aggregated_record (Dict[str, Any]): 聚合数据记录
            
        Returns:
            int: 插入的记录ID
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO aggregated_data 
                (sensor_id, sensor_type, aggregation_type, time_window, 
                 window_start, window_end, data_json, count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                aggregated_record.get('sensor_id'),
                aggregated_record.get('sensor_type'),
                aggregated_record.get('aggregation_type'),
                aggregated_record.get('time_window'),
                aggregated_record.get('window_start'),
                aggregated_record.get('window_end'),
                json.dumps(aggregated_record.get('data', {}), ensure_ascii=False),
                aggregated_record.get('count', 0)
            ))
            
            record_id = cursor.lastrowid
            conn.commit()
            
            self.logger.debug(f"插入聚合数据: ID: {record_id}")
            return record_id
    
    def query_aggregated_data(
        self,
        sensor_id: Optional[str] = None,
        sensor_type: Optional[str] = None,
        time_window: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        查询聚合数据
        
        Args:
            sensor_id (Optional[str]): 传感器ID过滤
            sensor_type (Optional[str]): 传感器类型过滤
            time_window (Optional[str]): 时间窗口过滤
            start_time (Optional[str]): 开始时间
            end_time (Optional[str]): 结束时间
            limit (int): 返回记录数限制
            
        Returns:
            List[Dict[str, Any]]: 查询结果列表
        """
        query = '''
            SELECT id, sensor_id, sensor_type, aggregation_type, time_window,
                   window_start, window_end, data_json, count, created_at
            FROM aggregated_data
            WHERE 1=1
        '''
        params = []
        
        if sensor_id:
            query += ' AND sensor_id = ?'
            params.append(sensor_id)
        
        if sensor_type:
            query += ' AND sensor_type = ?'
            params.append(sensor_type)
        
        if time_window:
            query += ' AND time_window = ?'
            params.append(time_window)
        
        if start_time:
            query += ' AND window_start >= ?'
            params.append(start_time)
        
        if end_time:
            query += ' AND window_end <= ?'
            params.append(end_time)
        
        query += ' ORDER BY window_start DESC'
        query += ' LIMIT ?'
        params.append(limit)
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                result = dict(row)
                if result.get('data_json'):
                    result['data'] = json.loads(result['data_json'])
                    del result['data_json']
                results.append(result)
            
            return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取数据库统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # 总记录数
            cursor.execute('SELECT COUNT(*) FROM sensor_data')
            total_records = cursor.fetchone()[0]
            
            # 未同步记录数
            cursor.execute('SELECT COUNT(*) FROM sensor_data WHERE is_synced = 0')
            unsynced_records = cursor.fetchone()[0]
            
            # 未处理记录数
            cursor.execute('SELECT COUNT(*) FROM sensor_data WHERE is_processed = 0')
            unprocessed_records = cursor.fetchone()[0]
            
            # 传感器数量
            cursor.execute('SELECT COUNT(DISTINCT sensor_id) FROM sensor_data')
            sensor_count = cursor.fetchone()[0]
            
            # 最早和最新记录时间
            cursor.execute('''
                SELECT MIN(timestamp), MAX(timestamp) FROM sensor_data
            ''')
            min_max = cursor.fetchone()
            earliest_time = min_max[0]
            latest_time = min_max[1]
            
            return {
                'total_records': total_records,
                'unsynced_records': unsynced_records,
                'unprocessed_records': unprocessed_records,
                'sensor_count': sensor_count,
                'earliest_time': earliest_time,
                'latest_time': latest_time,
                'database_path': self.db_path
            }
    
    def cleanup_old_data(self, retention_days: Optional[int] = None) -> int:
        """
        清理过期数据
        
        Args:
            retention_days (Optional[int]): 保留天数，默认从配置获取
            
        Returns:
            int: 删除的记录数
        """
        if retention_days is None:
            storage_config = self.config_loader.get_local_storage_config()
            retention_days = storage_config.get('retention_days', 7)
        
        cutoff_time = (datetime.now() - timedelta(days=retention_days)).isoformat()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # 删除过期数据
            cursor.execute('''
                DELETE FROM sensor_data 
                WHERE timestamp < ?
            ''', (cutoff_time,))
            
            deleted_count = cursor.rowcount
            conn.commit()
            
            # 执行VACUUM释放空间
            if deleted_count > 0:
                cursor.execute('VACUUM')
                conn.commit()
            
            self.logger.info(f"清理过期数据: 删除 {deleted_count} 条记录（保留 {retention_days} 天")
            return deleted_count
    
    def close(self) -> None:
        """
        关闭数据库连接（SQLite不需要显式关闭，但保留此方法以保持接口一致
        """
        self.logger.info("数据库管理器已关闭")
