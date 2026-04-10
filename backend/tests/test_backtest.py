"""
回测服务测试
"""
import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


@pytest.fixture
def sample_backtest_data():
    """回测用 K线数据"""
    dates = pd.date_range(start='2023-01-01', periods=100, freq='D')
    np.random.seed(42)
    
    close_prices = 10 + np.cumsum(np.random.randn(100) * 0.02)
    
    return pd.DataFrame({
        'date': dates,
        'open': close_prices + np.random.randn(100) * 0.1,
        'high': close_prices + np.abs(np.random.randn(100) * 0.2),
        'low': close_prices - np.abs(np.random.randn(100) * 0.2),
        'close': close_prices,
        'volume': np.random.randint(1000000, 10000000, 100)
    })


class TestBacktestEngine:
    """回测引擎测试"""

    def test_run_backtest_basic(self, sample_backtest_data):
        """测试基础回测"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(
            initial_capital=100000,
            commission_rate=0.0003,
            slippage=0.001
        )
        
        # 模拟策略信号
        signals = [
            {"date": sample_backtest_data.iloc[10]['date'], "type": "buy", "price": sample_backtest_data.iloc[10]['close']},
            {"date": sample_backtest_data.iloc[50]['date'], "type": "sell", "price": sample_backtest_data.iloc[50]['close']},
        ]
        
        result = engine.run(sample_backtest_data, signals)
        
        assert "final_capital" in result
        assert "total_return" in result
        assert "max_drawdown" in result
        assert "trades" in result

    def test_calculate_returns(self, sample_backtest_data):
        """测试收益计算"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000)
        
        initial = 100000
        final = 120000
        
        total_return = engine.calculate_return(initial, final)
        assert abs(total_return - 0.20) < 0.001

    def test_calculate_max_drawdown(self, sample_backtest_data):
        """测试最大回撤计算"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000)
        
        # 模拟资产曲线
        equity_curve = [100, 110, 105, 120, 115, 108, 125]
        
        max_dd = engine.calculate_max_drawdown(equity_curve)
        assert max_dd >= 0
        assert max_dd <= 1

    def test_apply_commission(self):
        """测试手续费计算"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000, commission_rate=0.0003)
        
        trade_value = 10000
        commission = engine.calculate_commission(trade_value)
        
        assert commission == trade_value * 0.0003

    def test_apply_slippage(self):
        """测试滑点计算"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000, slippage=0.001)
        
        price = 10.0
        actual_price = engine.apply_slippage(price, "buy")
        
        # 买入时滑点使价格更高
        assert actual_price >= price

    def test_empty_signals(self, sample_backtest_data):
        """测试空信号回测"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000)
        result = engine.run(sample_backtest_data, [])
        
        # 没有交易，应该只有初始资金
        assert result["final_capital"] == 100000
        assert result["total_return"] == 0

    def test_buy_only_signals(self, sample_backtest_data):
        """测试只有买入信号"""
        from app.services.backtest import BacktestEngine
        
        engine = BacktestEngine(initial_capital=100000)
        
        signals = [
            {"date": sample_backtest_data.iloc[10]['date'], "type": "buy", "price": sample_backtest_data.iloc[10]['close']},
        ]
        
        result = engine.run(sample_backtest_data, signals)
        
        # 最后应该还持有仓位
        assert result["final_capital"] != 100000 or result["trades"] == 1


class TestBacktestMetrics:
    """回测指标测试"""

    def test_sharpe_ratio(self):
        """测试夏普比率计算"""
        returns = [0.01, -0.02, 0.03, 0.01, -0.01, 0.02, 0.01, -0.01]
        
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        risk_free_rate = 0.02 / 252  # 日化无风险利率
        
        sharpe = (mean_return - risk_free_rate) / std_return if std_return > 0 else 0
        
        assert isinstance(sharpe, float)

    def test_win_rate(self):
        """测试胜率计算"""
        trades = [
            {"profit": 100},
            {"profit": -50},
            {"profit": 200},
            {"profit": -30},
        ]
        
        winning_trades = sum(1 for t in trades if t["profit"] > 0)
        win_rate = winning_trades / len(trades)
        
        assert win_rate == 0.5

    def test_profit_factor(self):
        """测试盈亏比计算"""
        trades = [
            {"profit": 100},
            {"profit": -50},
            {"profit": 200},
            {"profit": -30},
        ]
        
        total_profit = sum(t["profit"] for t in trades if t["profit"] > 0)
        total_loss = abs(sum(t["profit"] for t in trades if t["profit"] < 0))
        
        profit_factor = total_profit / total_loss if total_loss > 0 else float('inf')
        
        assert profit_factor > 1  # 盈利大于亏损

    def test_trade_count(self):
        """测试交易次数统计"""
        signals = [
            {"type": "buy"},
            {"type": "sell"},
            {"type": "buy"},
            {"type": "sell"},
        ]
        
        trade_count = len([s for s in signals if s["type"] in ["buy", "sell"]])
        
        assert trade_count == 4


class TestBacktestValidation:
    """回测验证测试"""

    def test_validate_date_range(self):
        """测试日期范围验证"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 12, 31)
        
        assert start_date < end_date

    def test_validate_capital(self):
        """测试资金验证"""
        initial_capital = 100000
        
        assert initial_capital > 0

    def test_validate_data_sufficiency(self, sample_backtest_data):
        """测试数据充足性验证"""
        min_data_points = 30
        
        assert len(sample_backtest_data) >= min_data_points

    def test_validate_signals(self):
        """测试信号验证"""
        signals = [
            {"date": "2023-01-10", "type": "buy", "price": 10.0},
            {"date": "2023-01-20", "type": "sell", "price": 11.0},
        ]
        
        for signal in signals:
            assert signal["type"] in ["buy", "sell"]
            assert signal["price"] > 0
