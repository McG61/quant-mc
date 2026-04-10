"""
数据获取服务测试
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

from app.services.data_fetcher import DataFetcher


class TestDataFetcher:
    """DataFetcher 服务测试"""

    @pytest.fixture
    def sample_kline_response(self):
        """模拟 K线 API 响应"""
        return {
            "data": {
                "klines": [
                    ["2024-01-01", "10.00", "10.50", "9.80", "10.20", "1000000"],
                    ["2024-01-02", "10.20", "10.80", "10.00", "10.60", "1200000"],
                    ["2024-01-03", "10.60", "11.00", "10.40", "10.90", "900000"],
                ]
            }
        }

    @pytest.fixture
    def sample_stock_info(self):
        """模拟股票信息"""
        return {
            "code": "000001",
            "name": "平安银行",
            "exchange": "SZ",
            "industry": "银行",
            "market_cap": 250000000000
        }

    def test_parse_kline_data(self, sample_kline_response):
        """测试 K线数据解析"""
        with patch.object(DataFetcher, 'fetch_klines', return_value=sample_kline_response):
            df = DataFetcher.get_klines("000001", days=30)
            
            assert df is not None
            assert len(df) == 3
            assert 'date' in df.columns
            assert 'open' in df.columns
            assert 'high' in df.columns
            assert 'low' in df.columns
            assert 'close' in df.columns
            assert 'volume' in df.columns

    def test_get_stock_info_success(self, sample_stock_info):
        """测试获取股票信息成功"""
        with patch.object(DataFetcher, 'fetch_stock_info', return_value=sample_stock_info):
            info = DataFetcher.get_stock_info("000001")
            
            assert info is not None
            assert info['code'] == "000001"
            assert info['name'] == "平安银行"
            assert info['exchange'] == "SZ"

    def test_get_stock_info_not_found(self):
        """测试获取不存在的股票"""
        with patch.object(DataFetcher, 'fetch_stock_info', return_value=None):
            info = DataFetcher.get_stock_info("999999")
            assert info is None

    def test_get_klines_with_insufficient_data(self):
        """测试数据不足时返回空"""
        with patch.object(DataFetcher, 'fetch_klines', return_value={"data": {"klines": []}}):
            df = DataFetcher.get_klines("000001", days=30)
            assert df is None or len(df) == 0

    def test_sync_stock_data_success(self, mock_db_session, sample_kline_response):
        """测试同步股票数据成功"""
        mock_stock = MagicMock()
        mock_stock.code = "000001"
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_stock

        with patch.object(DataFetcher, 'fetch_klines', return_value=sample_kline_response):
            result = DataFetcher.sync_stock_data(mock_db_session, "000001")
            
            assert 'klines' in result
            assert result['klines'] == 3

    def test_sync_stock_data_with_money_flow(self, mock_db_session):
        """测试同步包含资金流向"""
        mock_stock = MagicMock()
        mock_stock.code = "000001"
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_stock

        kline_response = {
            "data": {"klines": [["2024-01-01", "10.00", "10.50", "9.80", "10.20", "1000000"]]}
        }
        money_flow_response = {
            "data": {
                "flows": [
                    {"date": "2024-01-01", "main_in": 1000000, "main_out": 800000}
                ]
            }
        }

        with patch.object(DataFetcher, 'fetch_klines', return_value=kline_response), \
             patch.object(DataFetcher, 'fetch_money_flow', return_value=money_flow_response):
            result = DataFetcher.sync_stock_data(mock_db_session, "000001")
            
            assert 'klines' in result

    def test_handle_api_error_gracefully(self):
        """测试 API 错误优雅处理"""
        with patch.object(DataFetcher, 'fetch_klines', side_effect=Exception("API Error")):
            result = DataFetcher.get_klines("000001", days=30)
            # 应该返回空数据或抛出特定异常，不应该崩溃
            assert result is None or isinstance(result, pd.DataFrame)


class TestKlineDataValidation:
    """K线数据验证测试"""

    def test_validate_kline_dataframe(self, sample_kline_data):
        """测试 K线数据格式验证"""
        assert len(sample_kline_data) == 100
        assert all(col in sample_kline_data.columns for col in ['date', 'open', 'high', 'low', 'close', 'volume'])

    def test_kline_price_relationship(self, sample_kline_data):
        """测试 K线价格关系：high >= max(open, close), low <= min(open, close)"""
        df = sample_kline_data
        
        # high 应该 >= max(open, close)
        assert all(df['high'] >= df[['open', 'close']].max(axis=1))
        
        # low 应该 <= min(open, close)
        assert all(df['low'] <= df[['open', 'close']].min(axis=1))

    def test_kline_volume_positive(self, sample_kline_data):
        """测试成交量非负"""
        assert all(sample_kline_data['volume'] > 0)

    def test_kline_dates_sorted(self, sample_kline_data):
        """测试日期按升序排列"""
        dates = sample_kline_data['date'].tolist()
        assert dates == sorted(dates)


class TestDataCache:
    """数据缓存测试"""

    def test_cache_hit(self):
        """测试缓存命中"""
        # TODO: 实现缓存逻辑后添加测试
        pass

    def test_cache_expire(self):
        """测试缓存过期"""
        # TODO: 实现缓存逻辑后添加测试
        pass

    def test_cache_invalidation(self):
        """测试缓存失效"""
        # TODO: 实现缓存逻辑后添加测试
        pass
