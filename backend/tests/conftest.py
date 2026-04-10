"""
Pytest configuration and fixtures
"""
import pytest
import sys
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))


# ==================== 数据库 Fixtures ====================

@pytest.fixture
def mock_db_session():
    """模拟数据库会话"""
    return MagicMock()


@pytest.fixture
def mock_db():
    """模拟数据库（带查询链）"""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    db.query.return_value.filter.return_value.all.return_value = []
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
    db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    return db


# ==================== K线数据 Fixtures ====================

@pytest.fixture
def sample_kline_data():
    """示例K线数据（100天）"""
    dates = [datetime.now() - timedelta(days=i) for i in range(100, 0, -1)]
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


@pytest.fixture
def sample_kline_response():
    """模拟 K线 API 响应"""
    return {
        "data": {
            "klines": [
                ["2024-01-01", "10.00", "10.50", "9.80", "10.20", "1000000"],
                ["2024-01-02", "10.20", "10.80", "10.00", "10.60", "1200000"],
                ["2024-01-03", "10.60", "11.00", "10.40", "10.90", "900000"],
                ["2024-01-04", "10.90", "11.20", "10.70", "11.10", "1100000"],
                ["2024-01-05", "11.10", "11.50", "10.90", "11.30", "1300000"],
            ]
        }
    }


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


# ==================== 股票数据 Fixtures ====================

@pytest.fixture
def sample_stock():
    """示例股票对象"""
    stock = MagicMock()
    stock.code = "000001"
    stock.name = "平安银行"
    stock.exchange = "SZ"
    stock.status = "active"
    stock.created_at = datetime(2024, 1, 1)
    stock.updated_at = datetime(2024, 1, 10)
    return stock


@pytest.fixture
def sample_stock_info():
    """示例股票信息"""
    return {
        "code": "000001",
        "name": "平安银行",
        "exchange": "SZ",
        "industry": "银行",
        "market_cap": 250000000000
    }


@pytest.fixture
def sample_stocks():
    """示例股票列表"""
    stocks = []
    for i, (code, name) in enumerate([("000001", "平安银行"), ("600519", "贵州茅台"), ("000858", "五粮液")]):
        stock = MagicMock()
        stock.code = code
        stock.name = name
        stock.exchange = "SZ" if code.startswith("0") else "SH"
        stock.status = "active"
        stock.created_at = datetime(2024, 1, 1 + i)
        stock.updated_at = datetime(2024, 1, 10)
        stocks.append(stock)
    return stocks


# ==================== 策略数据 Fixtures ====================

@pytest.fixture
def sample_strategy():
    """示例策略对象"""
    strategy = MagicMock()
    strategy.id = 1
    strategy.name = "MA均线金叉(5/20)"
    strategy.type = "ma_cross"
    strategy.params = '{"fast_period": 5, "slow_period": 20}'
    strategy.description = "5日均线上穿20日均线买入"
    strategy.enabled = True
    return strategy


@pytest.fixture
def sample_strategies():
    """示例策略列表"""
    strategies = []
    for i, (name, type_) in enumerate([
        ("MA均线金叉(5/20)", "ma_cross"),
        ("MACD策略", "macd"),
        ("RSI策略", "rsi"),
    ]):
        strategy = MagicMock()
        strategy.id = i + 1
        strategy.name = name
        strategy.type = type_
        strategy.enabled = True
        strategies.append(strategy)
    return strategies


# ==================== 信号数据 Fixtures ====================

@pytest.fixture
def sample_signal():
    """示例信号对象"""
    signal = MagicMock()
    signal.id = 1
    signal.stock_code = "000001"
    signal.strategy_id = 1
    signal.signal_type = "buy"
    signal.price = 10.50
    signal.reason = "MA5上穿MA20形成金叉"
    signal.status = "pending"
    signal.created_at = datetime(2024, 1, 10, 9, 30)
    return signal


@pytest.fixture
def sample_signals():
    """示例信号列表"""
    signals = []
    for i, (code, signal_type) in enumerate([("000001", "buy"), ("600519", "sell"), ("000858", "buy")]):
        signal = MagicMock()
        signal.id = i + 1
        signal.stock_code = code
        signal.strategy_id = 1
        signal.signal_type = signal_type
        signal.price = 10.0 + i
        signal.reason = "测试信号"
        signal.status = "pending"
        signal.created_at = datetime(2024, 1, 10, 9, 30)
        signals.append(signal)
    return signals


# ==================== 增强数据 Fixtures ====================

@pytest.fixture
def sample_money_flow():
    """示例资金流向数据"""
    return {
        "code": "000001",
        "data": [
            {
                "date": "2024-01-10",
                "main_in": 10000000,
                "main_out": 8000000,
                "retail_in": 5000000,
                "retail_out": 7000000,
                "net_main": 2000000,
                "net_retail": -2000000
            }
        ]
    }


@pytest.fixture
def sample_lhb_data():
    """示例龙虎榜数据"""
    return {
        "code": "000001",
        "data": [
            {
                "date": "2024-01-10",
                "reason": "日涨幅偏离值达7%",
                "buy_value": 50000000,
                "sell_value": 30000000,
                "net_value": 20000000,
                "institutions": [
                    {"name": "机构专用", "buy": 20000000, "sell": 10000000}
                ]
            }
        ]
    }


# ==================== 异步 Fixtures ====================

@pytest.fixture
def async_mock():
    """异步模拟函数"""
    return AsyncMock()


# ==================== 测试配置 ====================

def pytest_configure(config):
    """Pytest 配置"""
    config.addinivalue_line(
        "markers", "asyncio: mark test as an asyncio test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )


def pytest_collection_modifyitems(config, items):
    """修改测试项"""
    # 跳过慢速测试（如果指定）
    if config.getoption("--skip-slow"):
        skip_slow = pytest.mark.skip(reason="skipping slow tests")
        for item in items:
            if "slow" in item.keywords:
                item.add_marker(skip_slow)


def pytest_addoption(parser):
    """添加命令行选项"""
    parser.addoption(
        "--skip-slow", action="store_true", default=False, help="skip slow tests"
    )
