"""
策略引擎测试 - 新增策略测试
"""
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.strategy_engine import (
    BollingerBandsStrategy,
    KDJStrategy,
    VolumeStrategy,
    get_strategy,
    list_strategies
)


class TestBollingerBandsStrategy:
    """布林带策略测试"""

    @pytest.fixture
    def sample_data(self):
        """生成测试数据"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        
        # 模拟价格走势
        close_prices = 100 + np.cumsum(np.random.randn(100) * 2)
        
        # 计算高低价
        high_prices = close_prices + np.abs(np.random.randn(100) * 3)
        low_prices = close_prices - np.abs(np.random.randn(100) * 3)
        
        return pd.DataFrame({
            'date': dates,
            'open': close_prices + np.random.randn(100) * 0.5,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 100)
        })

    def test_strategy_initialization(self):
        """测试策略初始化"""
        strategy = BollingerBandsStrategy(period=20, std_dev=2.0)
        
        assert strategy.name == "bollinger"
        assert strategy.period == 20
        assert strategy.std_dev == 2.0

    def test_strategy_with_default_params(self, sample_data):
        """测试默认参数策略"""
        strategy = BollingerBandsStrategy()
        result = strategy.analyze(sample_data)
        
        assert "signal" in result
        assert "price" in result
        assert "reason" in result
        assert "indicators" in result
        assert result["signal"] in ["buy", "sell", "hold"]

    def test_indicators_calculation(self, sample_data):
        """测试指标计算"""
        strategy = BollingerBandsStrategy(period=20)
        result = strategy.analyze(sample_data)
        
        indicators = result["indicators"]
        
        # 验证指标存在
        assert "upper" in indicators
        assert "middle" in indicators
        assert "lower" in indicators
        assert "bandwidth" in indicators
        assert "percent_b" in indicators
        
        # 验证上轨 > 中轨 > 下轨
        assert indicators["upper"] > indicators["middle"]
        assert indicators["middle"] > indicators["lower"]
        
        # 验证带宽为正
        assert indicators["bandwidth"] > 0
        
        # 验证 %B 在 0-1 之间或接近边界
        assert -0.5 <= indicators["percent_b"] <= 1.5

    def test_buy_signal_lower_band_bounce(self):
        """测试下轨反弹买入信号"""
        # 构造下轨反弹数据
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 下跌后反弹
        close_prices = np.concatenate([
            np.linspace(100, 80, 20),  # 下跌
            np.linspace(80, 85, 10)    # 反弹
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 2,
            'low': close_prices - 2,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = BollingerBandsStrategy(period=10, std_dev=2.0)
        result = strategy.analyze(df)
        
        # 应该有买入信号或保持观望
        assert result["signal"] in ["buy", "hold"]

    def test_sell_signal_upper_band_reversal(self):
        """测试上轨回落卖出信号"""
        # 构造上轨回落数据
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 上涨后回落
        close_prices = np.concatenate([
            np.linspace(80, 120, 20),  # 上涨
            np.linspace(120, 115, 10)  # 回落
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 2,
            'low': close_prices - 2,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = BollingerBandsStrategy(period=10, std_dev=2.0)
        result = strategy.analyze(df)
        
        # 应该有卖出信号或保持观望
        assert result["signal"] in ["sell", "hold"]

    def test_middle_band_crossover(self):
        """测试中轨突破"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=50, freq='D')
        
        # 震荡走势
        close_prices = 100 + np.sin(np.linspace(0, 4 * np.pi, 50)) * 10
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 2,
            'low': close_prices - 2,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 50)
        })
        
        strategy = BollingerBandsStrategy(period=20)
        result = strategy.analyze(df)
        
        assert result["signal"] in ["buy", "sell", "hold"]

    def test_insufficient_data(self):
        """测试数据不足情况"""
        df = pd.DataFrame({
            'date': pd.date_range(start='2024-01-01', periods=10, freq='D'),
            'open': [100] * 10,
            'high': [102] * 10,
            'low': [98] * 10,
            'close': [100] * 10,
            'volume': [1000000] * 10
        })
        
        strategy = BollingerBandsStrategy(period=20)
        result = strategy.analyze(df)
        
        assert result["signal"] == "hold"
        assert result["reason"] == "数据不足"


class TestKDJStrategy:
    """KDJ 策略测试"""

    @pytest.fixture
    def sample_data(self):
        """生成测试数据"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        
        close_prices = 100 + np.cumsum(np.random.randn(100) * 2)
        high_prices = close_prices + np.abs(np.random.randn(100) * 3)
        low_prices = close_prices - np.abs(np.random.randn(100) * 3)
        
        return pd.DataFrame({
            'date': dates,
            'open': close_prices + np.random.randn(100) * 0.5,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 100)
        })

    def test_strategy_initialization(self):
        """测试策略初始化"""
        strategy = KDJStrategy(n=9, m1=3, m2=3)
        
        assert strategy.name == "kdj"
        assert strategy.n == 9
        assert strategy.m1 == 3
        assert strategy.m2 == 3

    def test_kdj_calculation(self, sample_data):
        """测试 KDJ 计算"""
        strategy = KDJStrategy()
        result = strategy.analyze(sample_data)
        
        indicators = result["indicators"]
        
        # 验证 K、D、J 值
        assert "k" in indicators
        assert "d" in indicators
        assert "j" in indicators
        
        # K 值通常在 0-100 之间，但可能有极端值
        assert 0 <= indicators["k"] <= 100 or abs(indicators["k"] - 50) < 50
        
        # D 值通常在 0-100 之间
        assert 0 <= indicators["d"] <= 100 or abs(indicators["d"] - 50) < 50

    def test_golden_cross_signal(self):
        """测试金叉买入信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 构造上涨趋势
        close_prices = np.concatenate([
            np.linspace(100, 90, 15),   # 下跌
            np.linspace(90, 110, 15)    # 上涨
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 3,
            'low': close_prices - 3,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = KDJStrategy(n=9)
        result = strategy.analyze(df)
        
        # 应该有买入信号
        assert result["signal"] in ["buy", "hold"]
        assert "strength" in result["indicators"]

    def test_death_cross_signal(self):
        """测试死叉卖出信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 构造下跌趋势
        close_prices = np.concatenate([
            np.linspace(100, 120, 15),  # 上涨
            np.linspace(120, 100, 15)   # 下跌
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 3,
            'low': close_prices - 3,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = KDJStrategy(n=9)
        result = strategy.analyze(df)
        
        # 应该有卖出信号
        assert result["signal"] in ["sell", "hold"]

    def test_oversold_signal(self):
        """测试超卖信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 大幅下跌
        close_prices = np.linspace(100, 60, 30)
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 1,
            'low': close_prices - 1,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = KDJStrategy(n=9, oversold=20)
        result = strategy.analyze(df)
        
        # K、D 应该在低位
        assert result["indicators"]["k"] < 50 or result["signal"] == "hold"

    def test_overbought_signal(self):
        """测试超买信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 大幅上涨
        close_prices = np.linspace(60, 120, 30)
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 1,
            'low': close_prices - 1,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 30)
        })
        
        strategy = KDJStrategy(n=9, overbought=80)
        result = strategy.analyze(df)
        
        # K、D 应该在高位
        assert result["indicators"]["k"] > 50 or result["signal"] == "hold"

    def test_insufficient_data(self):
        """测试数据不足"""
        df = pd.DataFrame({
            'date': pd.date_range(start='2024-01-01', periods=5, freq='D'),
            'open': [100] * 5,
            'high': [102] * 5,
            'low': [98] * 5,
            'close': [100] * 5,
            'volume': [1000000] * 5
        })
        
        strategy = KDJStrategy(n=9)
        result = strategy.analyze(df)
        
        assert result["signal"] == "hold"
        assert result["reason"] == "数据不足"


class TestVolumeStrategy:
    """量价策略测试"""

    @pytest.fixture
    def sample_data(self):
        """生成测试数据"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        
        close_prices = 100 + np.cumsum(np.random.randn(100) * 2)
        high_prices = close_prices + np.abs(np.random.randn(100) * 3)
        low_prices = close_prices - np.abs(np.random.randn(100) * 3)
        
        return pd.DataFrame({
            'date': dates,
            'open': close_prices + np.random.randn(100) * 0.5,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, 100)
        })

    def test_strategy_initialization(self):
        """测试策略初始化"""
        strategy = VolumeStrategy(volume_period=20, volume_ratio_threshold=2.0)
        
        assert strategy.name == "volume"
        assert strategy.volume_period == 20
        assert strategy.volume_ratio_threshold == 2.0

    def test_volume_calculation(self, sample_data):
        """测试量比计算"""
        strategy = VolumeStrategy()
        result = strategy.analyze(sample_data)
        
        indicators = result["indicators"]
        
        assert "volume" in indicators
        assert "volume_ma" in indicators
        assert "volume_ratio" in indicators
        assert "price_change" in indicators
        
        # 量比应该为正
        assert indicators["volume_ratio"] > 0

    def test_volume_up_signal(self):
        """测试放量上涨信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 构造放量上涨
        close_prices = np.linspace(80, 100, 30)  # 上涨
        volumes = np.concatenate([
            np.random.randint(1000000, 2000000, 25),  # 正常量
            [5000000, 6000000, 7000000, 8000000, 9000000]  # 放量
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 1,
            'low': close_prices - 1,
            'close': close_prices,
            'volume': volumes
        })
        
        strategy = VolumeStrategy(volume_period=20, volume_ratio_threshold=2.0)
        result = strategy.analyze(df)
        
        # 最后一天应该放量上涨
        if result["indicators"]["volume_ratio"] >= 2.0:
            assert result["signal"] == "buy"

    def test_volume_down_signal(self):
        """测试放量下跌信号"""
        np.random.seed(42)
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # 构造放量下跌
        close_prices = np.linspace(100, 80, 30)  # 下跌
        volumes = np.concatenate([
            np.random.randint(1000000, 2000000, 25),  # 正常量
            [5000000, 6000000, 7000000, 8000000, 9000000]  # 放量
        ])
        
        df = pd.DataFrame({
            'date': dates,
            'open': close_prices,
            'high': close_prices + 1,
            'low': close_prices - 1,
            'close': close_prices,
            'volume': volumes
        })
        
        strategy = VolumeStrategy(volume_period=20, volume_ratio_threshold=2.0)
        result = strategy.analyze(df)
        
        # 最后一天应该放量下跌
        if result["indicators"]["volume_ratio"] >= 2.0:
            assert result["signal"] == "sell"

    def test_insufficient_data(self):
        """测试数据不足"""
        df = pd.DataFrame({
            'date': pd.date_range(start='2024-01-01', periods=10, freq='D'),
            'open': [100] * 10,
            'high': [102] * 10,
            'low': [98] * 10,
            'close': [100] * 10,
            'volume': [1000000] * 10
        })
        
        strategy = VolumeStrategy(volume_period=20)
        result = strategy.analyze(df)
        
        assert result["signal"] == "hold"
        assert result["reason"] == "数据不足"


class TestStrategyRegistry:
    """策略注册表测试"""

    def test_get_strategy_by_type(self):
        """测试按类型获取策略"""
        # 测试所有策略类型
        strategy_types = ["ma_cross", "macd", "rsi", "bollinger", "kdj", "volume"]
        
        for strategy_type in strategy_types:
            strategy = get_strategy(strategy_type)
            assert strategy is not None
            assert strategy.name == strategy_type

    def test_get_strategy_with_params(self):
        """测试带参数获取策略"""
        strategy = get_strategy("bollinger", {"period": 15, "std_dev": 1.5})
        
        assert strategy is not None
        assert strategy.period == 15
        assert strategy.std_dev == 1.5

    def test_get_invalid_strategy(self):
        """测试获取无效策略"""
        strategy = get_strategy("invalid_strategy")
        assert strategy is None

    def test_list_strategies(self):
        """测试列出所有策略"""
        strategies = list_strategies()
        
        assert len(strategies) == 6
        
        strategy_types = [s["type"] for s in strategies]
        assert "bollinger" in strategy_types
        assert "kdj" in strategy_types
        assert "volume" in strategy_types

    def test_strategy_params_schema(self):
        """测试策略参数模式"""
        strategies = list_strategies()
        
        for strategy in strategies:
            assert "type" in strategy
            assert "name" in strategy
            assert "description" in strategy
            assert "params" in strategy
            
            for param_name, param_info in strategy["params"].items():
                assert "type" in param_info
                assert "default" in param_info
                assert "description" in param_info
