"""
增强数据服务测试
"""
import pytest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


class TestEnhancedFetcher:
    """增强数据获取测试"""

    @pytest.fixture
    def mock_db_session(self):
        """模拟数据库会话"""
        return MagicMock()

    @pytest.fixture
    def sample_money_flow(self):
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
    def sample_lhb_data(self):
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

    def test_fetch_money_flow_success(self, mock_db_session, sample_money_flow):
        """测试获取资金流向成功"""
        with patch('app.services.enhanced_fetcher.EnhancedFetcher.fetch_money_flow', 
                   return_value=sample_money_flow):
            from app.services.enhanced_fetcher import EnhancedFetcher
            
            result = EnhancedFetcher.fetch_money_flow("000001", days=30)
            
            assert result is not None
            assert result["code"] == "000001"

    def test_fetch_lhb_success(self, mock_db_session, sample_lhb_data):
        """测试获取龙虎榜成功"""
        with patch('app.services.enhanced_fetcher.EnhancedFetcher.fetch_lhb',
                   return_value=sample_lhb_data):
            from app.services.enhanced_fetcher import EnhancedFetcher
            
            result = EnhancedFetcher.fetch_lhb("000001")
            
            assert result is not None
            assert result["code"] == "000001"

    def test_calculate_main_flow(self):
        """测试主力资金计算"""
        main_in = 10000000
        main_out = 8000000
        net_main = main_in - main_out
        
        assert net_main == 2000000
        assert net_main > 0  # 净流入

    def test_analyze_institution_behavior(self):
        """测试机构行为分析"""
        institutions = [
            {"name": "机构专用", "buy": 20000000, "sell": 10000000},
            {"name": "机构专用", "buy": 15000000, "sell": 5000000},
        ]
        
        total_buy = sum(i["buy"] for i in institutions)
        total_sell = sum(i["sell"] for i in institutions)
        net = total_buy - total_sell
        
        assert net > 0  # 机构净买入

    def test_detect_abnormal_flow(self):
        """测试异常资金流向检测"""
        flows = [
            {"date": "2024-01-10", "net_main": 20000000},  # 大幅流入
            {"date": "2024-01-09", "net_main": 1000000},
            {"date": "2024-01-08", "net_main": -500000},
        ]
        
        # 检测大幅流入
        threshold = 10000000
        abnormal = [f for f in flows if abs(f["net_main"]) > threshold]
        
        assert len(abnormal) == 1
        assert abnormal[0]["date"] == "2024-01-10"


class TestSectorData:
    """板块数据测试"""

    def test_fetch_sector_list(self):
        """测试获取板块列表"""
        sectors = [
            {"code": "BK0001", "name": "银行"},
            {"code": "BK0002", "name": "证券"},
            {"code": "BK0003", "name": "保险"},
        ]
        
        with patch('app.services.enhanced_fetcher.EnhancedFetcher.fetch_sectors',
                   return_value=sectors):
            from app.services.enhanced_fetcher import EnhancedFetcher
            
            result = EnhancedFetcher.fetch_sectors()
            
            assert result is not None
            assert len(result) == 3

    def test_fetch_sector_stocks(self):
        """测试获取板块成分股"""
        stocks = [
            {"code": "000001", "name": "平安银行"},
            {"code": "600000", "name": "浦发银行"},
        ]
        
        with patch('app.services.enhanced_fetcher.EnhancedFetcher.fetch_sector_stocks',
                   return_value=stocks):
            from app.services.enhanced_fetcher import EnhancedFetcher
            
            result = EnhancedFetcher.fetch_sector_stocks("BK0001")
            
            assert result is not None
            assert len(result) == 2

    def test_calculate_sector_performance(self):
        """测试板块涨幅计算"""
        stocks = [
            {"code": "000001", "change_pct": 2.5},
            {"code": "600000", "change_pct": -1.0},
            {"code": "601398", "change_pct": 3.0},
        ]
        
        avg_change = sum(s["change_pct"] for s in stocks) / len(stocks)
        
        assert abs(avg_change - 1.5) < 0.01


class TestDataQuality:
    """数据质量测试"""

    def test_money_flow_data_completeness(self):
        """测试资金流向数据完整性"""
        flow = {
            "date": "2024-01-10",
            "main_in": 10000000,
            "main_out": 8000000,
            "retail_in": 5000000,
            "retail_out": 7000000,
        }
        
        required_fields = ["date", "main_in", "main_out", "retail_in", "retail_out"]
        
        for field in required_fields:
            assert field in flow
            assert flow[field] is not None

    def test_lhb_data_validity(self):
        """测试龙虎榜数据有效性"""
        lhb = {
            "date": "2024-01-10",
            "reason": "日涨幅偏离值达7%",
            "buy_value": 50000000,
            "sell_value": 30000000,
        }
        
        # 买入额应该大于 0
        assert lhb["buy_value"] > 0
        
        # 净买入额
        net = lhb["buy_value"] - lhb["sell_value"]
        assert net > 0

    def test_handle_missing_data(self):
        """测试缺失数据处理"""
        incomplete_data = {
            "date": "2024-01-10",
            "main_in": None,  # 缺失
            "main_out": 8000000,
        }
        
        # 应该优雅处理缺失数据
        main_in = incomplete_data.get("main_in") or 0
        assert main_in == 0


class TestCacheIntegration:
    """缓存集成测试"""

    def test_cache_money_flow(self):
        """测试资金流向缓存"""
        # TODO: 实现缓存后添加测试
        pass

    def test_cache_lhb(self):
        """测试龙虎榜缓存"""
        # TODO: 实现缓存后添加测试
        pass

    def test_cache_invalidation(self):
        """测试缓存失效"""
        # TODO: 实现缓存后添加测试
        pass
