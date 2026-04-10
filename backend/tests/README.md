# 测试指南

## 运行测试

```bash
# 激活虚拟环境
source venv/bin/activate

# 运行所有测试
python -m pytest

# 运行特定测试文件
python -m pytest tests/test_api.py -v

# 运行特定测试类
python -m pytest tests/test_api.py::TestStocksAPI -v

# 运行特定测试方法
python -m pytest tests/test_api.py::TestStocksAPI::test_list_stocks_empty -v

# 显示测试覆盖率
python -m pytest --cov=app --cov-report=html

# 跳过慢速测试
python -m pytest --skip-slow

# 只运行集成测试
python -m pytest -m integration

# 并行运行（需要 pytest-xdist）
python -m pytest -n auto
```

## 测试结构

```
tests/
├── conftest.py              # Pytest 配置和 fixtures
├── test_api.py              # API 端点测试
├── test_data_fetcher.py     # 数据获取服务测试
├── test_strategy_engine.py  # 策略引擎测试
├── test_signals.py          # 信号服务测试
├── test_backtest.py         # 回测服务测试
└── test_enhanced_fetcher.py # 增强数据测试
```

## Fixtures

### 数据库
- `mock_db_session`: 基础数据库会话 mock
- `mock_db`: 带完整查询链的数据库 mock

### K线数据
- `sample_kline_data`: 100天示例K线数据（DataFrame）
- `sample_kline_response`: 模拟 API 响应
- `sample_backtest_data`: 回测用K线数据

### 股票
- `sample_stock`: 单只股票 mock
- `sample_stock_info`: 股票信息字典
- `sample_stocks`: 股票列表

### 策略
- `sample_strategy`: 单个策略 mock
- `sample_strategies`: 策略列表

### 信号
- `sample_signal`: 单个信号 mock
- `sample_signals`: 信号列表

### 增强数据
- `sample_money_flow`: 资金流向数据
- `sample_lhb_data`: 龙虎榜数据

## 测试覆盖目标

- API 端点: 90%+
- 数据获取服务: 85%+
- 策略引擎: 90%+
- 信号服务: 85%+
- 回测服务: 85%+

## 持续集成

测试在 GitHub Actions 中自动运行：
- 每次 push 到 main/master 分支
- 每个 Pull Request
- 每天凌晨自动运行

## 注意事项

1. 测试使用内存数据库或 mock，不依赖真实数据库
2. 外部 API 调用应该 mock，避免网络请求
3. 异步测试使用 `pytest-asyncio`
4. 标记慢速测试为 `@pytest.mark.slow`
5. 标记集成测试为 `@pytest.mark.integration`
