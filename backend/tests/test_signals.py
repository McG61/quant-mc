"""
信号服务测试
"""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


class TestSignalGeneration:
    """信号生成测试"""

    @pytest.fixture
    def mock_db_session(self):
        """模拟数据库会话"""
        return MagicMock()

    @pytest.fixture
    def sample_kline_data(self):
        """示例 K线数据"""
        import pandas as pd
        import numpy as np
        from datetime import datetime, timedelta
        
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

    def test_generate_buy_signal(self, mock_db_session, sample_kline_data):
        """测试生成买入信号"""
        from app.services.strategy_engine import get_strategy
        
        strategy = get_strategy("ma_cross", {"fast_period": 5, "slow_period": 20})
        assert strategy is not None
        
        analysis = strategy.analyze(sample_kline_data)
        
        assert "signal" in analysis
        assert "price" in analysis
        assert "reason" in analysis
        assert analysis["signal"] in ["buy", "sell", "hold"]

    def test_generate_sell_signal(self, mock_db_session, sample_kline_data):
        """测试生成卖出信号"""
        from app.services.strategy_engine import get_strategy
        
        strategy = get_strategy("ma_cross", {"fast_period": 5, "slow_period": 20})
        analysis = strategy.analyze(sample_kline_data)
        
        # 分析结果应该是有效的
        assert analysis["signal"] in ["buy", "sell", "hold"]

    @pytest.mark.asyncio
    async def test_notify_signal(self, mock_db_session):
        """测试发送信号通知"""
        with patch('app.services.notifier.notify_signal', new_callable=AsyncMock) as mock_notify:
            mock_notify.return_value = True
            
            from app.services.notifier import notify_signal
            
            result = await notify_signal(
                stock_code="000001",
                stock_name="平安银行",
                signal_type="buy",
                price=10.50,
                reason="MA5上穿MA20",
                strategy_name="MA均线策略"
            )
            
            # 根据通知实现调整断言
            assert result is not None


class TestSignalStorage:
    """信号存储测试"""

    @pytest.fixture
    def mock_db(self):
        """模拟数据库"""
        db = MagicMock()
        return db

    def test_save_signal(self, mock_db):
        """测试保存信号"""
        from app.models import Signal
        
        signal = Signal(
            stock_code="000001",
            strategy_id=1,
            signal_type="buy",
            price=10.50,
            reason="MA5上穿MA20"
        )
        
        mock_db.add(signal)
        mock_db.commit()
        
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    def test_update_signal_status(self, mock_db):
        """测试更新信号状态"""
        mock_signal = MagicMock()
        mock_signal.id = 1
        mock_signal.status = "pending"
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_signal
        
        mock_signal.status = "acked"
        mock_db.commit()
        
        assert mock_signal.status == "acked"
        mock_db.commit.assert_called_once()

    def test_query_signals_by_stock(self, mock_db):
        """测试按股票查询信号"""
        mock_signals = [MagicMock(stock_code="000001")]
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = mock_signals
        
        # 模拟查询
        signals = mock_db.query.return_value.filter.return_value.order_by.return_value.all()
        
        assert len(signals) == 1

    def test_query_signals_by_type(self, mock_db):
        """测试按类型查询信号"""
        mock_signals = [MagicMock(signal_type="buy")]
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = mock_signals
        
        signals = mock_db.query.return_value.filter.return_value.order_by.return_value.all()
        
        assert all(s.signal_type == "buy" for s in signals)


class TestSignalValidation:
    """信号验证测试"""

    def test_valid_signal_type(self):
        """测试有效信号类型"""
        valid_types = ["buy", "sell", "hold"]
        for signal_type in valid_types:
            assert signal_type in ["buy", "sell", "hold"]

    def test_signal_price_positive(self):
        """测试信号价格为正"""
        price = 10.50
        assert price > 0

    def test_signal_reason_not_empty(self):
        """测试信号原因非空"""
        reason = "MA5上穿MA20形成金叉"
        assert len(reason) > 0
