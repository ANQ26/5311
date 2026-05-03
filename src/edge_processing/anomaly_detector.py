"""
异常检测模块

负责检测传感器数据中的异常值
"""

import logging
import math
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from collections import deque

# 尝试导入机器学习库
try:
    from sklearn.ensemble import IsolationForest
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    IsolationForest = None


class AnomalyDetector:
    """
    异常检测器类
    
    支持多种异常检测方法：Z-score、百分位数、孤立森林等
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化异常检测器
        
        Args:
            config (Optional[Dict[str, Any]]): 异常检测配置
        """
        self.config = config or {}
        
        # 默认配置
        self.method = self.config.get('method', 'z_score')
        self.z_score_threshold = self.config.get('z_score_threshold', 3.0)
        self.percentile_threshold = self.config.get('percentile_threshold', 0.99)
        self.contamination = self.config.get('contamination', 0.01)
        
        # 历史数据窗口（用于计算统计量）
        self._history_windows: Dict[str, deque] = {}
        self._window_size = self.config.get('window_size', 100)
        
        # 孤立森林模型（延迟初始化）
        self._isolation_forest: Optional[IsolationForest] = None
        self._is_trained = False
        
        # 日志
        self.logger = logging.getLogger("anomaly_detector")
        self.logger.setLevel(logging.INFO)
        
        # 统计信息
        self._total_checks = 0
        self._anomalies_detected = 0
    
    def detect_single(self, data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        检测单条数据是否为异常
        
        Args:
            data (Dict[str, Any]): 传感器数据
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (是否为异常, 检测报告)
        """
        self._total_checks += 1
        
        sensor_id = data.get('sensor_id', 'unknown')
        sensor_data = data.get('data', {})
        
        report = {
            'sensor_id': sensor_id,
            'timestamp': data.get('timestamp'),
            'method': self.method,
            'anomalies': [],
            'is_anomaly': False
        }
        
        # 检查每个数据点
        for point_name, value in sensor_data.items():
            # 更新历史数据
            self._update_history(sensor_id, point_name, value)
            
            # 检测异常
            is_anomaly, details = self._detect_point(
                sensor_id, point_name, value
            )
            
            if is_anomaly:
                report['anomalies'].append({
                    'point': point_name,
                    'value': value,
                    'details': details
                })
        
        # 判断整条数据是否为异常
        report['is_anomaly'] = len(report['anomalies']) > 0
        
        if report['is_anomaly']:
            self._anomalies_detected += 1
            self.logger.warning(
                f"检测到异常数据: {sensor_id}, "
                f"异常点: {[a['point'] for a in report['anomalies']]}"
            )
        
        return report['is_anomaly'], report
    
    def detect_batch(self, data_list: List[Dict[str, Any]]) -> Tuple[List[bool], List[Dict[str, Any]]]:
        """
        批量检测异常
        
        Args:
            data_list (List[Dict[str, Any]]): 数据列表
            
        Returns:
            Tuple[List[bool], List[Dict[str, Any]]]: (是否为异常的布尔列表, 检测报告列表)
        """
        results = []
        reports = []
        
        for data in data_list:
            is_anomaly, report = self.detect_single(data)
            results.append(is_anomaly)
            reports.append(report)
        
        return results, reports
    
    def _update_history(self, sensor_id: str, point_name: str, value: Any) -> None:
        """
        更新历史数据窗口
        
        Args:
            sensor_id (str): 传感器ID
            point_name (str): 数据点名称
            value (Any): 数据值
        """
        key = f"{sensor_id}_{point_name}"
        
        if key not in self._history_windows:
            self._history_windows[key] = deque(maxlen=self._window_size)
        
        # 只存储数值类型的数据
        if isinstance(value, (int, float)) and not math.isnan(value):
            self._history_windows[key].append(value)
    
    def _detect_point(
        self, 
        sensor_id: str, 
        point_name: str, 
        value: Any
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        检测单个数据点是否为异常
        
        Args:
            sensor_id (str): 传感器ID
            point_name (str): 数据点名称
            value (Any): 数据值
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (是否为异常, 详细信息)
        """
        # 非数值类型不检测
        if not isinstance(value, (int, float)):
            return False, {'reason': 'not_numeric'}
        
        if math.isnan(value):
            return False, {'reason': 'nan_value'}
        
        key = f"{sensor_id}_{point_name}"
        history = self._history_windows.get(key, deque())
        
        # 历史数据不足时，不进行检测
        if len(history) < 10:
            return False, {'reason': 'insufficient_history', 'history_size': len(history)}
        
        # 根据选择的方法进行检测
        if self.method == 'z_score':
            return self._detect_z_score(value, history)
        elif self.method == 'percentile':
            return self._detect_percentile(value, history)
        elif self.method == 'isolation_forest' and SKLEARN_AVAILABLE:
            return self._detect_isolation_forest(value, history)
        else:
            # 默认使用Z-score
            return self._detect_z_score(value, history)
    
    def _detect_z_score(
        self, 
        value: float, 
        history: deque
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        使用Z-score方法检测异常
        
        Args:
            value (float): 当前值
            history (deque): 历史数据
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (是否为异常, 详细信息)
        """
        import statistics
        
        try:
            history_list = list(history)
            mean = statistics.mean(history_list)
            std_dev = statistics.stdev(history_list)
            
            # 标准差为0时无法计算Z-score
            if std_dev == 0:
                return False, {'reason': 'zero_std_dev'}
            
            z_score = abs((value - mean) / std_dev)
            
            details = {
                'method': 'z_score',
                'mean': mean,
                'std_dev': std_dev,
                'z_score': z_score,
                'threshold': self.z_score_threshold
            }
            
            is_anomaly = z_score > self.z_score_threshold
            
            return is_anomaly, details
            
        except Exception as e:
            return False, {'error': str(e)}
    
    def _detect_percentile(
        self, 
        value: float, 
        history: deque
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        使用百分位数方法检测异常
        
        Args:
            value (float): 当前值
            history (deque): 历史数据
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (是否为异常, 详细信息)
        """
        import numpy as np
        
        try:
            history_array = np.array(list(history))
            
            lower_percentile = (1 - self.percentile_threshold) / 2
            upper_percentile = 1 - lower_percentile
            
            lower_bound = np.percentile(history_array, lower_percentile * 100)
            upper_bound = np.percentile(history_array, upper_percentile * 100)
            
            details = {
                'method': 'percentile',
                'lower_bound': lower_bound,
                'upper_bound': upper_bound,
                'percentile_threshold': self.percentile_threshold
            }
            
            is_anomaly = value < lower_bound or value > upper_bound
            
            return is_anomaly, details
            
        except Exception as e:
            return False, {'error': str(e)}
    
    def _detect_isolation_forest(
        self, 
        value: float, 
        history: deque
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        使用孤立森林检测异常
        
        Args:
            value (float): 当前值
            history (deque): 历史数据
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (是否为异常, 详细信息)
        """
        if not SKLEARN_AVAILABLE:
            return False, {'error': 'sklearn_not_available'}
        
        import numpy as np
        
        try:
            history_array = np.array(list(history)).reshape(-1, 1)
            
            # 训练模型（如果需要）
            if not self._is_trained or len(history_array) > self._window_size:
                self._isolation_forest = IsolationForest(
                    contamination=self.contamination,
                    random_state=42
                )
                self._isolation_forest.fit(history_array)
                self._is_trained = True
            
            # 预测
            value_array = np.array([[value]])
            prediction = self._isolation_forest.predict(value_array)
            score = self._isolation_forest.score_samples(value_array)[0]
            
            details = {
                'method': 'isolation_forest',
                'score': score,
                'prediction': int(prediction[0])
            }
            
            # -1 表示异常，1 表示正常
            is_anomaly = prediction[0] == -1
            
            return is_anomaly, details
            
        except Exception as e:
            return False, {'error': str(e)}
    
    def train_isolation_forest(self, data_list: List[Dict[str, Any]], data_point: str) -> bool:
        """
        手动训练孤立森林模型
        
        Args:
            data_list (List[Dict[str, Any]]): 训练数据
            data_point (str): 要训练的数据点名称
            
        Returns:
            bool: 训练成功返回True
        """
        if not SKLEARN_AVAILABLE:
            self.logger.error("sklearn未安装，无法训练孤立森林")
            return False
        
        import numpy as np
        
        try:
            # 提取数据
            values = []
            for data in data_list:
                sensor_data = data.get('data', {})
                if data_point in sensor_data:
                    value = sensor_data[data_point]
                    if isinstance(value, (int, float)) and not math.isnan(value):
                        values.append(value)
            
            if len(values) < 10:
                self.logger.warning("训练数据不足，需要至少10个样本")
                return False
            
            # 训练模型
            values_array = np.array(values).reshape(-1, 1)
            self._isolation_forest = IsolationForest(
                contamination=self.contamination,
                random_state=42
            )
            self._isolation_forest.fit(values_array)
            self._is_trained = True
            
            self.logger.info(f"孤立森林模型训练完成，使用了 {len(values)} 个样本")
            return True
            
        except Exception as e:
            self.logger.error(f"训练孤立森林时发生错误: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取检测统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            'total_checks': self._total_checks,
            'anomalies_detected': self._anomalies_detected,
            'anomaly_rate': (
                self._anomalies_detected / self._total_checks
                if self._total_checks > 0
                else 0.0
            ),
            'method': self.method,
            'window_size': self._window_size,
            'history_windows': len(self._history_windows)
        }
    
    def reset_statistics(self) -> None:
        """
        重置统计信息
        """
        self._total_checks = 0
        self._anomalies_detected = 0
    
    def clear_history(self) -> None:
        """
        清除历史数据
        """
        self._history_windows.clear()
        self._is_trained = False
        self._isolation_forest = None
        self.logger.info("历史数据已清除")
