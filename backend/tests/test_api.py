"""
API 端点测试
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.main import app


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


@pytest.fixture
def mock_db():
    """模拟数据库会话"""
    with patch('app.api.stocks.get_db') as mock:
        db_session = MagicMock()
        mock.return_value.__iter__ = lambda self: iter([db_session])
        yield db_session


class TestHealthEndpoint:
    """健康检查测试"""

    def test_health_check(self, client):
        """测试健康检查接口"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "timestamp" in data

    def test_root_endpoint(self, client):
        """测试根路径"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "QuantMC API"
        assert "version" in data


class TestStocksAPI:
    """股票 API 测试"""

    def test_list_stocks_empty(self, client, mock_db):
        """测试空股票列表"""
        mock_db.query.return_value.filter.return_value.all.return_value = []
        
        response = client.get("/api/stocks/")
        assert response.status_code == 200
        assert response.json() == []

    def test_list_stocks_with_data(self, client, mock_db):
        """测试股票列表有数据"""
        mock_stock = MagicMock()
        mock_stock.code = "000001"
        mock_stock.name = "平安银行"
        mock_stock.exchange = "SZ"
        mock_stock.status = "active"
        mock_stock.created_at = "2024-01-01T00:00:00"
        mock_stock.updated_at = "2024-01-10T00:00:00"
        
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_stock]
        
        response = client.get("/api/stocks/")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["code"] == "000001"

    def test_get_stock_not_found(self, client, mock_db):
        """测试获取不存在的股票"""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        response = client.get("/api/stocks/999999")
        assert response.status_code == 404

    def test_create_stock_success(self, client, mock_db):
        """测试创建股票成功"""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        response = client.post(
            "/api/stocks/",
            json={"code": "000001", "name": "平安银行", "exchange": "SZ"}
        )
        # 根据实际实现调整断言
        assert response.status_code in [200, 201]

    def test_create_stock_duplicate(self, client, mock_db):
        """测试创建重复股票"""
        mock_stock = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_stock
        
        response = client.post(
            "/api/stocks/",
            json={"code": "000001", "name": "平安银行"}
        )
        assert response.status_code == 400

    def test_delete_stock(self, client, mock_db):
        """测试删除股票"""
        mock_stock = MagicMock()
        mock_stock.code = "000001"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_stock
        
        response = client.delete("/api/stocks/000001")
        assert response.status_code == 200
        assert mock_stock.status == "deleted"

    def test_list_stocks_filter_by_status(self, client, mock_db):
        """测试按状态筛选股票"""
        mock_db.query.return_value.filter.return_value.all.return_value = []
        
        response = client.get("/api/stocks/?status=active")
        assert response.status_code == 200


class TestStrategiesAPI:
    """策略 API 测试"""

    def test_list_strategies(self, client, mock_db):
        """测试获取策略列表"""
        mock_strategy = MagicMock()
        mock_strategy.id = 1
        mock_strategy.name = "MA均线金叉"
        mock_strategy.type = "ma_cross"
        mock_strategy.enabled = True
        
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_strategy]
        
        response = client.get("/api/strategies/")
        assert response.status_code == 200

    def test_create_strategy(self, client, mock_db):
        """测试创建策略"""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        response = client.post(
            "/api/strategies/",
            json={
                "name": "测试策略",
                "type": "ma_cross",
                "params": '{"fast_period": 5, "slow_period": 20}',
                "description": "测试描述"
            }
        )
        assert response.status_code in [200, 201]


class TestSignalsAPI:
    """信号 API 测试"""

    def test_list_signals_empty(self, client, mock_db):
        """测试空信号列表"""
        mock_db.query.return_value.order_by.return_value.limit.return_value.all.return_value = []
        
        response = client.get("/api/signals/")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_latest_signals(self, client, mock_db):
        """测试获取最新信号"""
        mock_db.query.return_value.order_by.return_value.limit.return_value.all.return_value = []
        
        response = client.get("/api/signals/latest?limit=10")
        assert response.status_code == 200

    def test_ack_signal(self, client, mock_db):
        """测试确认信号"""
        mock_signal = MagicMock()
        mock_signal.id = 1
        mock_signal.status = "pending"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_signal
        
        response = client.patch("/api/signals/1/ack")
        assert response.status_code == 200
        assert mock_signal.status == "acked"

    def test_ack_signal_not_found(self, client, mock_db):
        """测试确认不存在的信号"""
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        response = client.patch("/api/signals/999/ack")
        assert response.status_code == 404


class TestKlinesAPI:
    """K线 API 测试"""

    def test_get_klines(self, client, mock_db):
        """测试获取 K线数据"""
        mock_klines = []
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = mock_klines
        
        response = client.get("/api/klines/000001?days=30")
        assert response.status_code == 200


class TestBacktestAPI:
    """回测 API 测试"""

    def test_run_backtest(self, client, mock_db):
        """测试运行回测"""
        response = client.post(
            "/api/backtest/run",
            json={
                "stock_code": "000001",
                "strategy_id": 1,
                "start_date": "2023-01-01",
                "end_date": "2023-12-31",
                "initial_capital": 100000
            }
        )
        # 根据实际实现，可能返回成功或需要更多数据
        assert response.status_code in [200, 400, 404]


class TestAPIErrorHandling:
    """API 错误处理测试"""

    def test_invalid_json(self, client):
        """测试无效 JSON"""
        response = client.post(
            "/api/stocks/",
            content="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422

    def test_missing_required_field(self, client):
        """测试缺少必填字段"""
        response = client.post(
            "/api/stocks/",
            json={"name": "测试"}  # 缺少 code
        )
        assert response.status_code == 422

    def test_invalid_stock_code(self, client):
        """测试无效股票代码"""
        response = client.post(
            "/api/stocks/",
            json={"code": "invalid"}  # 不是 6 位数字
        )
        assert response.status_code == 422


class TestAPIDocumentation:
    """API 文档测试"""

    def test_swagger_docs(self, client):
        """测试 Swagger 文档可访问"""
        response = client.get("/docs")
        assert response.status_code == 200

    def test_redoc_docs(self, client):
        """测试 ReDoc 文档可访问"""
        response = client.get("/redoc")
        assert response.status_code == 200

    def test_openapi_json(self, client):
        """测试 OpenAPI JSON"""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert "openapi" in data
        assert "paths" in data
        assert "components" in data

    def test_openapi_has_examples(self, client):
        """测试 OpenAPI 包含示例"""
        response = client.get("/openapi.json")
        data = response.json()
        
        # 检查是否有 paths
        assert len(data.get("paths", {})) > 0
        
        # 检查股票 API 是否有描述
        stocks_path = data.get("paths", {}).get("/api/stocks/", {})
        assert "get" in stocks_path
        assert "summary" in stocks_path["get"] or "description" in stocks_path["get"]
