"""
增强版数据清洗演示示例

演示增强版数据清洗模块的所有功能：
1. 多方法异常值检测（阈值、3σ原则、四分位数法）
2. 智能插值（线性、时间加权、校园时序特征）
3. 完善的数据校验（类型、范围、逻辑、时间戳）
4. 数据有效性标记和边缘侧告警
5. 扩展统计维度和清洗后验证
"""

import sys
import os
import time
from datetime import datetime, timedelta
from pprint import pprint

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from src.edge_processing import (
    EnhancedDataCleaner,
    OutlierDetector,
    SmartInterpolator,
    ValidationEngine,
    ValidityStatus,
    AlertLevel,
    InterpolationMethod
)


def print_header(title):
    """打印标题"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def demo_1_basic_validation():
    """
    演示1: 数据校验功能
    - 类型校验
    - 范围校验
    - 时间戳校验
    - 逻辑一致性校验（功率 ≈ 电压×电流）
    """
    print_header("演示1: 数据校验功能")
    
    cleaner = EnhancedDataCleaner()
    
    test_cases = [
        {
            'name': '正常数据',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:00:00',
                'timestamp_unix': time.time(),
                'data': {
                    'voltage': 220.5,
                    'current': 5.2,
                    'power': 1146.6,
                    'energy': 100.5
                }
            }
        },
        {
            'name': '类型错误（字符串电压）',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:01:00',
                'timestamp_unix': time.time() + 60,
                'data': {
                    'voltage': '220V',
                    'current': 5.2,
                    'power': 1144.0,
                    'energy': 100.7
                }
            }
        },
        {
            'name': '范围错误（电压过低）',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:02:00',
                'timestamp_unix': time.time() + 120,
                'data': {
                    'voltage': 50.0,
                    'current': 5.2,
                    'power': 260.0,
                    'energy': 100.8
                }
            }
        },
        {
            'name': '负值错误（负电流）',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:03:00',
                'timestamp_unix': time.time() + 180,
                'data': {
                    'voltage': 220.5,
                    'current': -5.2,
                    'power': -1146.6,
                    'energy': 100.9
                }
            }
        },
        {
            'name': '逻辑不一致（功率与电压电流不匹配）',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:04:00',
                'timestamp_unix': time.time() + 240,
                'data': {
                    'voltage': 220.0,
                    'current': 10.0,
                    'power': 100.0,
                    'energy': 101.0
                }
            }
        },
        {
            'name': '未来时间戳',
            'data': {
                'sensor_id': 'sensor_001',
                'sensor_type': 'electricity',
                'timestamp': '2024-01-15T10:05:00',
                'timestamp_unix': time.time() + 86400,
                'data': {
                    'voltage': 220.5,
                    'current': 5.2,
                    'power': 1146.6,
                    'energy': 101.1
                }
            }
        }
    ]
    
    for test in test_cases:
        print(f"\n--- {test['name']} ---")
        print(f"原始数据: {test['data']['data']}")
        
        cleaned, report = cleaner.clean_single(test['data'])
        
        print(f"有效性状态: {report['validity_marker']['status']}")
        print(f"置信度: {report['validity_marker']['confidence']:.2f}")
        
        if report['validation']['issues']:
            print(f"校验问题:")
            for issue in report['validation']['issues']:
                print(f"  - {issue}")
        
        if report['validation']['alerts']:
            print(f"产生的告警:")
            for alert in report['validation']['alerts']:
                print(f"  - [{alert['alert_level']}] {alert['message']}")
    
    print("\n--- 校验统计 ---")
    stats = cleaner.get_statistics()
    print(f"总记录数: {stats['total_records']}")
    print(f"有效记录: {stats['valid_records']}")
    print(f"无效记录: {stats['invalid_records']}")
    print(f"类型错误: {stats['type_errors']}")
    print(f"范围错误: {stats['range_errors']}")
    print(f"逻辑错误: {stats['logical_errors']}")
    print(f"时间戳错误: {stats['timestamp_errors']}")
    
    print("\n--- 产生的告警 ---")
    alerts = cleaner.get_alerts_as_dicts()
    for alert in alerts:
        print(f"  [{alert['alert_level']}] {alert['anomaly_type']}: {alert['message']}")


def demo_2_outlier_detection():
    """
    演示2: 异常值检测功能
    - 固定阈值检测
    - 3σ原则检测
    - 四分位数法（IQR）检测
    - 组合检测策略
    """
    print_header("演示2: 异常值检测功能")
    
    detector = OutlierDetector({
        'methods': ['fixed_threshold', 'three_sigma', 'iqr'],
        'combination_strategy': 'any',
        'sigma_threshold': 3.0,
        'iqr_factor': 1.5,
        'window_size': 100
    })
    
    print("\n--- 配置 ---")
    print(f"检测方法: {detector.methods}")
    print(f"组合策略: {detector.combination_strategy}")
    print(f"3σ阈值: {detector.sigma_threshold}")
    print(f"IQR因子: {detector.iqr_factor}")
    
    print("\n--- 填充历史数据（建立正常模式）---")
    
    base_time = time.time()
    sensor_id = 'temp_sensor_001'
    field_name = 'temperature'
    key = f"{sensor_id}:{field_name}"
    
    for i in range(50):
        normal_temp = 24.0 + (i - 25) * 0.1 + (i % 3) * 0.05
        detector.update_history(key, normal_temp)
        if i % 10 == 0:
            print(f"  添加数据点 #{i}: {normal_temp:.2f}°C")
    
    print(f"\n--- 历史数据统计 ---")
    stats = detector._get_statistics(key)
    if stats:
        print(f"均值: {stats['mean']:.2f}")
        print(f"标准差: {stats['std']:.2f}")
        print(f"中位数: {stats['median']:.2f}")
        print(f"Q25: {stats['q25']:.2f}")
        print(f"Q75: {stats['q75']:.2f}")
        print(f"IQR: {stats['iqr']:.2f}")
        print(f"3σ范围: ({stats['sigma_lower']:.2f}, {stats['sigma_upper']:.2f})")
        print(f"IQR范围: ({stats['iqr_lower']:.2f}, {stats['iqr_upper']:.2f})")
    
    print("\n--- 检测测试 ---")
    
    test_values = [
        ('正常值', 24.5),
        ('略高值', 25.5),
        ('阈值异常（固定阈值）', 5.0),
        ('3σ异常', 27.0),
        ('极端异常', 50.0),
        ('负异常值', -10.0)
    ]
    
    for name, value in test_values:
        is_outlier, details = detector.detect(
            value, key, 
            field_name=field_name, 
            sensor_type='temperature'
        )
        
        print(f"\n{name}: {value}°C")
        print(f"  是否异常: {is_outlier}")
        
        for det in details:
            method = det.get('method')
            if det.get('is_outlier'):
                if method == 'fixed_threshold':
                    print(f"  [固定阈值] 检测到异常: {det.get('issues', [])}")
                elif method == 'three_sigma':
                    print(f"  [3σ原则] Z-score: {det.get('z_score', 'N/A'):.2f}")
                elif method == 'iqr':
                    print(f"  [四分位数法] 超出范围: ({det.get('lower_bound')}, {det.get('upper_bound')})")
    
    print("\n--- 异常检测器统计 ---")
    detector_stats = detector.get_statistics()
    print(f"总检测次数: {detector_stats['total_checks']}")
    print(f"检测到异常: {detector_stats['outliers_detected']}")
    print(f"异常率: {detector_stats['outlier_rate']:.2%}")
    print(f"按方法统计:")
    for method, count in detector_stats['by_method'].items():
        print(f"  {method}: {count}")


def demo_3_interpolation():
    """
    演示3: 智能插值功能
    - 线性插值
    - 时间加权插值
    - 校园时序特征插值（工作日/周末模式）
    """
    print_header("演示3: 智能插值功能")
    
    interpolator = SmartInterpolator({
        'default_method': 'time_weighted',
        'use_campus_pattern': True
    })
    
    print("\n--- 校园能耗模式 ---")
    print("工作日模式（每小时权重）:")
    for hour in range(24):
        if hour % 6 == 0:
            print(f"  {hour:02d}-{hour+5:02d}点: {interpolator.WEEKDAY_PATTERN[hour:hour+6]}")
    
    print("\n周末模式（每小时权重）:")
    for hour in range(24):
        if hour % 6 == 0:
            print(f"  {hour:02d}-{hour+5:02d}点: {interpolator.WEEKEND_PATTERN[hour:hour+6]}")
    
    print("\n--- 创建测试数据 ---")
    
    base_time = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    
    timestamps = []
    values = []
    
    for i in range(5):
        ts = base_time + timedelta(minutes=i * 30)
        timestamps.append(ts.timestamp())
        value = 500.0 + i * 50.0 + (i % 2) * 25.0
        values.append(value)
        print(f"  {ts.strftime('%H:%M')}: {value:.1f} kW")
    
    print("\n--- 插值测试 ---")
    
    test_targets = [
        ('14:15（工作日前半段）', base_time + timedelta(minutes=15)),
        ('15:00（工作日中段）', base_time + timedelta(minutes=60)),
        ('16:30（工作日后半段）', base_time + timedelta(minutes=150)),
    ]
    
    methods = [
        InterpolationMethod.LINEAR,
        InterpolationMethod.TIME_WEIGHTED,
        InterpolationMethod.CAMPUS_PATTERN
    ]
    
    for name, target_time in test_targets:
        print(f"\n{name}: {target_time.strftime('%Y-%m-%d %H:%M')}")
        print(f"  是周末: {target_time.weekday() >= 5}")
        
        for method in methods:
            result, details = interpolator.interpolate(
                timestamps, values,
                target_time.timestamp(),
                method=method,
                context={
                    'sensor_type': 'electricity',
                    'sensor_id': 'test_electricity'
                }
            )
            
            print(f"  [{method.value}] 结果: {result:.1f} kW")
            if 'pattern_adjustment' in details:
                print(f"    模式调整因子: {details.get('pattern_adjustment', 1.0):.4f}")
                print(f"    基础值: {details.get('base_value', result):.1f} kW")
                print(f"    目标时段模式: {details.get('target_pattern', 'N/A'):.2f}")
    
    print("\n--- 批量插值演示 ---")
    
    batch_data = []
    for i in range(10):
        ts = base_time + timedelta(minutes=i * 15)
        data = {
            'sensor_id': 'batch_test_001',
            'sensor_type': 'electricity',
            'timestamp': ts.isoformat(),
            'timestamp_unix': ts.timestamp(),
            'data': {
                'power': 500.0 + i * 30.0 if i not in [3, 6, 8] else float('nan'),
                'voltage': 220.0 + (i % 3) * 0.5 if i != 5 else None,
            }
        }
        batch_data.append(data)
    
    print(f"原始数据（含缺失值）:")
    for d in batch_data:
        ts_str = datetime.fromtimestamp(d['timestamp_unix']).strftime('%H:%M')
        power = d['data']['power']
        voltage = d['data']['voltage']
        print(f"  {ts_str}: power={power:.1f if not isinstance(power, float) or not math.isnan(power) else 'NaN'}, "
              f"voltage={voltage if voltage is not None else 'None'}")
    
    cleaned_data, interpolation_details = interpolator.interpolate_batch(
        batch_data, method=InterpolationMethod.CAMPUS_PATTERN
    )
    
    print(f"\n插值后的数据:")
    for d in cleaned_data:
        ts_str = datetime.fromtimestamp(d['timestamp_unix']).strftime('%H:%M')
        power = d['data']['power']
        voltage = d['data']['voltage']
        print(f"  {ts_str}: power={power:.1f} kW, voltage={voltage:.1f} V")
    
    if interpolation_details:
        print(f"\n插值详情:")
        for detail in interpolation_details:
            ts_str = datetime.fromtimestamp(detail['index'] * 15 * 60 + base_time.timestamp()).strftime('%H:%M')
            print(f"  在索引 {detail['index']} ({ts_str}) 进行了以下修正:")
            for corr in detail['corrections']:
                print(f"    - {corr['field']}: {corr['interpolated']:.1f}")
    
    print("\n--- 插值器统计 ---")
    interp_stats = interpolator.get_statistics()
    print(f"总插值次数: {interp_stats['total_interpolations']}")
    print(f"按方法统计:")
    for method, count in interp_stats['by_method'].items():
        print(f"  {method}: {count}")


def demo_4_enhanced_cleaner_batch():
    """
    演示4: 增强版数据清洗器批量处理
    - 去重
    - 缺失值处理
    - 异常检测
    - 批量插值
    - 数据有效性标记
    - 告警管理
    """
    print_header("演示4: 增强版数据清洗器批量处理")
    
    import math
    
    config = {
        'outlier_detection': {
            'methods': ['fixed_threshold', 'three_sigma', 'iqr'],
            'combination_strategy': 'any',
            'window_size': 100
        },
        'interpolation': {
            'default_method': 'campus_pattern',
            'use_campus_pattern': True
        },
        'data_cleaning': {
            'handle_missing': 'interpolate',
            'fill_value': 0.0,
            'remove_duplicates': True
        },
        'validation': {
            'enable_type_check': True,
            'enable_range_check': True,
            'enable_logical_check': True,
            'enable_timestamp_check': True
        },
        'suppression_window': 60,
        'max_alerts': 1000
    }
    
    cleaner = EnhancedDataCleaner(config=config)
    
    print("\n--- 创建测试数据集（含各种脏数据）---")
    
    base_time = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    
    batch_data = []
    
    for i in range(15):
        ts = base_time + timedelta(minutes=i * 10)
        sensor_id = f"sensor_00{i % 3 + 1}"
        
        base_power = 500.0 + i * 20.0
        
        if i == 0:
            data = {
                'power': base_power,
                'voltage': 220.0,
                'current': base_power / 220.0,
                'energy': 1000.0
            }
        elif i == 2:
            data = {
                'power': float('nan'),
                'voltage': 221.0,
                'current': None,
                'energy': 1002.0
            }
        elif i == 5:
            data = {
                'power': base_power * 3,
                'voltage': 222.0,
                'current': base_power / 220.0,
                'energy': 1005.0
            }
        elif i == 7:
            data = {
                'power': base_power,
                'voltage': 50.0,
                'current': base_power / 50.0,
                'energy': 1007.0
            }
        elif i == 9:
            data = {
                'power': -base_power,
                'voltage': 220.0,
                'current': -base_power / 220.0,
                'energy': 1009.0
            }
        elif i == 11:
            data = {
                'power': base_power,
                'voltage': '220V',
                'current': '2.5A',
                'energy': 1011.0
            }
        elif i in [3, 3]:
            data = {
                'power': 560.0,
                'voltage': 220.0,
                'current': 560.0 / 220.0,
                'energy': 1003.0
            }
        else:
            data = {
                'power': base_power,
                'voltage': 220.0 + (i % 3) * 0.5,
                'current': base_power / (220.0 + (i % 3) * 0.5),
                'energy': 1000.0 + i * 1.0
            }
        
        record = {
            'sensor_id': sensor_id,
            'sensor_type': 'electricity',
            'timestamp': ts.isoformat(),
            'timestamp_unix': ts.timestamp(),
            'data': data,
            'metadata': {'source': 'test'}
        }
        batch_data.append(record)
    
    print(f"创建了 {len(batch_data)} 条测试数据")
    print("\n数据问题预览:")
    print(f"  - 索引 2: 缺失值 (power=NaN, current=None)")
    print(f"  - 索引 5: 异常高功率 (3倍正常值)")
    print(f"  - 索引 7: 异常低电压 (50V)")
    print(f"  - 索引 9: 负值 (负功率、负电流)")
    print(f"  - 索引 11: 类型错误 (字符串)")
    print(f"  - 索引 3: 重复数据")
    
    print("\n--- 执行批量清洗 ---")
    
    for i in range(20):
        normal_data = {
            'sensor_id': 'history_fill',
            'sensor_type': 'electricity',
            'timestamp': (base_time - timedelta(minutes=200 - i * 10)).isoformat(),
            'timestamp_unix': (base_time - timedelta(minutes=200 - i * 10)).timestamp(),
            'data': {
                'power': 500.0 + (i - 10) * 10.0,
                'voltage': 220.0 + (i % 3) * 0.5,
                'current': (500.0 + (i - 10) * 10.0) / 220.0,
                'energy': 800.0 + i * 5.0
            }
        }
        cleaner.clean_single(normal_data)
    
    cleaner.reset_statistics()
    
    cleaned_list, reports, batch_stats = cleaner.clean_batch(
        batch_data, 
        perform_interpolation=True
    )
    
    print(f"\n--- 批量清洗统计 ---")
    print(f"总记录数: {batch_stats['total']}")
    print(f"有效记录: {batch_stats['valid']}")
    print(f"无效记录: {batch_stats['invalid']}")
    print(f"可疑记录: {batch_stats['suspicious']}")
    print(f"已修正记录: {batch_stats['corrected']}")
    print(f"检测到异常: {batch_stats['outliers_detected']}")
    print(f"处理缺失值: {batch_stats['missing_handled']}")
    print(f"产生告警: {batch_stats['alerts_generated']}")
    
    print(f"\n--- 详细清洗报告 ---")
    for i, (original, report) in enumerate(zip(batch_data, reports)):
        orig_data = original['data']
        validity = report['validity_marker']
        
        status = validity['status']
        status_symbol = {
            'valid': '✓',
            'invalid': '✗',
            'suspicious': '?',
            'corrected': '○',
            'partially_valid': '△'
        }.get(status, ' ')
        
        issues_count = len(validity.get('issues', []))
        corrections_count = len(validity.get('corrections', []))
        
        print(f"\n{status_symbol} 记录 #{i} [状态: {status}]")
        print(f"   原始: power={orig_data.get('power')}, voltage={orig_data.get('voltage')}, "
              f"current={orig_data.get('current')}")
        
        if issues_count > 0:
            print(f"   问题 ({issues_count}):")
            for issue in validity['issues']:
                print(f"     - {issue}")
        
        if corrections_count > 0:
            print(f"   修正 ({corrections_count}):")
            for corr in validity['corrections']:
                print(f"     - {corr}")
    
    print(f"\n--- 产生的告警 ---")
    alerts = cleaner.get_alerts_as_dicts()
    if alerts:
        for alert in alerts:
            level = alert['alert_level'].upper()
            anom_type = alert['anomaly_type']
            msg = alert['message']
            print(f"  [{level}] {anom_type}: {msg}")
    else:
        print(f"  无告警")
    
    print(f"\n--- 扩展统计维度 ---")
    stats = cleaner.get_statistics()
    
    print("\n按传感器类型统计:")
    for sensor_type, type_stats in stats.get('by_type', {}).items():
        print(f"  {sensor_type}:")
        print(f"    总计: {type_stats['total']}, 有效: {type_stats['valid']}, 无效: {type_stats['invalid']}")
    
    print("\n按时段统计:")
    for hour, hour_stats in stats.get('by_hour', {}).items():
        if hour_stats['total'] > 0:
            valid_rate = hour_stats['valid'] / hour_stats['total'] if hour_stats['total'] > 0 else 0
            print(f"  {hour:02d}时: 总计={hour_stats['total']}, 有效={hour_stats['valid']}, "
                  f"问题={hour_stats['issues']}, 有效率={valid_rate:.1%}")
    
    print("\n--- 清洗后数据验证 ---")
    for i, cleaned in enumerate(cleaned_list[:5]):
        validation_result = cleaner.validate_cleaned_data(
            cleaned, 
            original_data=batch_data[i]
        )
        
        status = "PASS" if validation_result['passed'] else "FAIL"
        print(f"\n数据 #{i} 验证结果: {status}")
        
        for check in validation_result['checks']:
            check_status = check['status']
            check_name = check['name']
            check_msg = check['message']
            print(f"  [{check_status}] {check_name}: {check_msg}")
        
        if validation_result['issues']:
            print(f"  验证问题:")
            for issue in validation_result['issues']:
                print(f"    - {issue}")


def demo_5_config_flexibility():
    """
    演示5: 配置灵活性
    - 自定义校验规则
    - 自定义异常阈值
    - 多种配置组合
    """
    print_header("演示5: 配置灵活性")
    
    print("\n--- 自定义配置示例 ---")
    
    custom_validation_rules = {
        'electricity': {
            'voltage': {
                'type': (int, float),
                'min': 200.0,
                'max': 240.0,
                'allow_negative': False
            },
            'power': {
                'type': (int, float),
                'min': 0.0,
                'max': 50000.0,
                'allow_negative': False
            }
        },
        'temperature': {
            'temperature': {
                'type': (int, float),
                'min': 15.0,
                'max': 30.0
            }
        }
    }
    
    custom_outlier_thresholds = {
        'electricity.voltage': {'min': 205.0, 'max': 235.0},
        'electricity.power': {'max': 45000.0},
        'temperature': {'min': 18.0, 'max': 28.0}
    }
    
    cleaner = EnhancedDataCleaner(
        config={
            'outlier_detection': {
                'methods': ['fixed_threshold', 'three_sigma'],
                'combination_strategy': 'all',
                'sigma_threshold': 2.5
            },
            'interpolation': {
                'default_method': 'linear',
                'use_campus_pattern': False
            },
            'data_cleaning': {
                'handle_missing': 'fill',
                'fill_value': 0.0,
                'remove_duplicates': False
            }
        },
        validation_rules=custom_validation_rules,
        outlier_thresholds=custom_outlier_thresholds
    )
    
    print("\n当前配置:")
    config_info = cleaner.get_config()
    print(f"  缺失值处理方式: {config_info['handle_missing']}")
    print(f"  填充值: {config_info['fill_value']}")
    print(f"  是否去重: {config_info['remove_duplicates']}")
    print(f"  告警抑制窗口: {config_info['suppression_window']}秒")
    print(f"  最大告警数: {config_info['max_alerts']}")
    
    print("\n自定义校验规则:")
    for sensor_type, rules in config_info['validation_rules'].items():
        if sensor_type in ['electricity', 'temperature']:
            print(f"  {sensor_type}:")
            for field, field_rules in rules.items():
                print(f"    {field}: {field_rules}")
    
    print("\n自定义异常阈值:")
    for key, thresholds in config_info['outlier_thresholds'].items():
        print(f"  {key}: {thresholds}")
    
    print("\n--- 使用自定义配置清洗数据 ---")
    
    test_data = [
        {
            'sensor_id': 'custom_test_001',
            'sensor_type': 'electricity',
            'timestamp': datetime.now().isoformat(),
            'timestamp_unix': time.time(),
            'data': {
                'voltage': 190.0,
                'current': 10.0,
                'power': 60000.0,
                'energy': None
            }
        }
    ]
    
    cleaned, reports, stats = cleaner.clean_batch(test_data, perform_interpolation=False)
    
    print(f"\n清洗结果:")
    for report in reports:
        print(f"  有效性状态: {report['validity_marker']['status']}")
        if report['validation']['issues']:
            print(f"  问题:")
            for issue in report['validation']['issues']:
                print(f"    - {issue}")
    
    print(f"\n--- 配置灵活性说明 ---")
    print("""
    支持的配置选项:
    
    1. 异常检测配置 (outlier_detection):
       - methods: 检测方法列表 ['fixed_threshold', 'three_sigma', 'iqr']
       - combination_strategy: 组合策略 'any' 或 'all'
       - sigma_threshold: 3σ阈值，默认3.0
       - iqr_factor: IQR因子，默认1.5
       - fixed_thresholds: 固定阈值配置
       - window_size: 历史数据窗口大小
    
    2. 插值配置 (interpolation):
       - default_method: 默认插值方法
       - use_campus_pattern: 是否使用校园时序特征
       - pattern_weight: 校园模式权重
    
    3. 数据清洗配置 (data_cleaning):
       - handle_missing: 缺失值处理方式 ('drop', 'fill', 'interpolate')
       - fill_value: 填充值
       - remove_duplicates: 是否去重
       - duplicate_keys: 去重键列表
    
    4. 校验配置 (validation):
       - enable_type_check: 类型校验开关
       - enable_range_check: 范围校验开关
       - enable_logical_check: 逻辑校验开关
       - enable_timestamp_check: 时间戳校验开关
    
    5. 告警配置:
       - suppression_window: 告警抑制窗口（秒）
       - max_alerts: 最大告警队列大小
    """)


def main():
    """运行所有演示"""
    print("\n" + "#" * 70)
    print("# 增强版数据清洗模块演示")
    print("# 基于边缘计算的数字孪生校园能耗优化系统")
    print("#" * 70)
    
    import math
    globals()['math'] = math
    
    demo_1_basic_validation()
    demo_2_outlier_detection()
    demo_3_interpolation()
    demo_4_enhanced_cleaner_batch()
    demo_5_config_flexibility()
    
    print("\n" + "=" * 70)
    print("所有演示执行完成！")
    print("=" * 70)
    print("""
功能总结:

1. 数据校验
   - 类型校验（支持自动转换）
   - 范围校验（最小值、最大值、非负值）
   - 时间戳校验（未来时间、历史时间）
   - 逻辑一致性校验（功率 ≈ 电压×电流×功率因数）

2. 异常检测
   - 固定阈值检测
   - 3σ原则检测（基于正态分布）
   - 四分位数法（IQR）检测
   - 组合检测策略（'any' 或 'all'）
   - 历史数据窗口管理（带缓存）

3. 智能插值
   - 线性插值
   - 时间加权插值（距离越近权重越大）
   - 最近邻插值
   - 样条插值（可选scipy依赖）
   - 前向/后向填充
   - 校园时序特征插值（工作日/周末模式）

4. 数据有效性标记
   - VALID: 有效数据
   - INVALID: 无效数据
   - SUSPICIOUS: 可疑数据
   - CORRECTED: 已修正数据
   - PARTIALLY_VALID: 部分有效

5. 边缘侧告警
   - 四级告警级别（INFO, WARNING, CRITICAL, EMERGENCY）
   - 告警抑制机制（避免告警风暴）
   - 按传感器ID+字段+异常类型进行抑制

6. 扩展统计维度
   - 按传感器类型统计
   - 按时段统计（小时分布）
   - 按检测方法统计
   - 数据质量报告

7. 清洗后验证
   - 有效性状态检查
   - 缺失值复查
   - 负值复查
   - 修正记录追踪

8. 配置灵活性
   - 自定义校验规则
   - 自定义异常阈值
   - 多种插值方法选择
   - 灵活的缺失值处理策略
    """)


if __name__ == '__main__':
    main()
