"""
测试模块导入
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

print("=" * 60)
print("测试模块导入...")
print("=" * 60)

try:
    print("\n1. 测试 types.py...")
    from src.edge_processing.types import (
        ValidityStatus, AlertLevel, AnomalyType, InterpolationMethod,
        Alert, ValidityMarker, CleaningReport
    )
    print("   ✓ types.py 导入成功")
    print(f"   - ValidityStatus: {list(ValidityStatus)}")
    print(f"   - AlertLevel: {list(AlertLevel)}")
    print(f"   - AnomalyType: {list(AnomalyType)}")
    print(f"   - InterpolationMethod: {list(InterpolationMethod)}")
except Exception as e:
    print(f"   ✗ types.py 导入失败: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\n2. 测试 validation.py...")
    from src.edge_processing.validation import (
        ValidationRule, TypeValidationRule, RangeValidationRule,
        TimestampValidationRule, LogicalConsistencyRule, PowerConsistencyRule,
        NonNegativeRule, ValidationEngine
    )
    print("   ✓ validation.py 导入成功")
    print(f"   - ValidationEngine 可用: {ValidationEngine is not None}")
except Exception as e:
    print(f"   ✗ validation.py 导入失败: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\n3. 测试 outlier_detector.py...")
    from src.edge_processing.outlier_detector import OutlierDetector
    print("   ✓ outlier_detector.py 导入成功")
    detector = OutlierDetector()
    print(f"   - 检测方法: {detector.methods}")
    print(f"   - 组合策略: {detector.combination_strategy}")
except Exception as e:
    print(f"   ✗ outlier_detector.py 导入失败: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\n4. 测试 interpolator.py...")
    from src.edge_processing.interpolator import SmartInterpolator
    print("   ✓ interpolator.py 导入成功")
    interpolator = SmartInterpolator()
    print(f"   - 默认方法: {interpolator.default_method}")
    print(f"   - 使用校园模式: {interpolator.use_campus_pattern}")
except Exception as e:
    print(f"   ✗ interpolator.py 导入失败: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\n5. 测试 data_cleaner.py...")
    from src.edge_processing.data_cleaner import EnhancedDataCleaner
    print("   ✓ data_cleaner.py 导入成功")
    cleaner = EnhancedDataCleaner()
    print(f"   - 配置加载成功")
except Exception as e:
    print(f"   ✗ data_cleaner.py 导入失败: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\n6. 测试 __init__.py 导出...")
    from src.edge_processing import (
        EnhancedDataCleaner, OutlierDetector, SmartInterpolator, ValidationEngine,
        ValidityStatus, AlertLevel, InterpolationMethod
    )
    print("   ✓ __init__.py 导出成功")
except Exception as e:
    print(f"   ✗ __init__.py 导出失败: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("模块导入测试完成！")
print("=" * 60)
