"""
Redis 缓存服务测试
"""
import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


class TestCacheConfig:
    """缓存配置测试"""

    def test_default_config(self):
        """测试默认配置"""
        from app.services.cache import CacheConfig
        
        assert CacheConfig.KEY_PREFIX == "quantmc:"
        assert CacheConfig.TTL_KLINE == 3600
        assert CacheConfig.TTL_QUOTE == 60
        assert CacheConfig.TTL_MONEY_FLOW == 1800

    def test_key_prefix(self):
        """测试键前缀"""
        from app.services.cache import CacheConfig
        
        assert CacheConfig.KEY_PREFIX.endswith(":")


class TestCacheKeyBuilder:
    """缓存键构建器测试"""

    def test_kline_key(self):
        """测试 K线缓存键"""
        from app.services.cache import CacheKeyBuilder
        
        key = CacheKeyBuilder.kline("000001", 30)
        assert "kline" in key
        assert "000001" in key
        assert "30" in key

    def test_quote_key(self):
        """测试行情缓存键"""
        from app.services.cache import CacheKeyBuilder
        
        key = CacheKeyBuilder.quote("000001")
        assert "quote" in key
        assert "000001" in key

    def test_money_flow_key(self):
        """测试资金流向缓存键"""
        from app.services.cache import CacheKeyBuilder
        
        key = CacheKeyBuilder.money_flow("000001", 30)
        assert "money_flow" in key
        assert "000001" in key

    def test_lhb_key(self):
        """测试龙虎榜缓存键"""
        from app.services.cache import CacheKeyBuilder
        
        key = CacheKeyBuilder.lhb("000001")
        assert "lhb" in key
        assert "000001" in key

    def test_stock_info_key(self):
        """测试股票信息缓存键"""
        from app.services.cache import CacheKeyBuilder
        
        key = CacheKeyBuilder.stock_info("000001")
        assert "stock_info" in key
        assert "000001" in key


class TestRedisCache:
    """Redis 缓存服务测试"""

    @pytest.fixture
    def mock_redis(self):
        """模拟 Redis 客户端"""
        with patch('app.services.cache.redis.from_url') as mock:
            client = MagicMock()
            client.ping.return_value = True
            mock.return_value = client
            yield client

    def test_cache_disabled_when_redis_unavailable(self):
        """测试 Redis 不可用时缓存禁用"""
        with patch('app.services.cache.redis.from_url', side_effect=Exception("Connection failed")):
            from app.services.cache import RedisCache, CacheConfig
            
            # 重置单例
            RedisCache._instance = None
            RedisCache._client = None
            
            cache = RedisCache()
            
            assert cache.is_available == False

    def test_get_cache_hit(self, mock_redis):
        """测试缓存命中"""
        import json
        
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        mock_redis.get.return_value = json.dumps({"key": "value"})
        
        cache = RedisCache()
        result = cache.get("test_key")
        
        assert result is not None
        assert result["key"] == "value"

    def test_get_cache_miss(self, mock_redis):
        """测试缓存未命中"""
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        mock_redis.get.return_value = None
        
        cache = RedisCache()
        result = cache.get("test_key")
        
        assert result is None

    def test_set_cache(self, mock_redis):
        """测试设置缓存"""
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        cache = RedisCache()
        success = cache.set("test_key", {"data": "value"}, ttl=3600)
        
        assert success == True
        mock_redis.setex.assert_called_once()

    def test_delete_cache(self, mock_redis):
        """测试删除缓存"""
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        cache = RedisCache()
        success = cache.delete("test_key")
        
        assert success == True
        mock_redis.delete.assert_called_once()

    def test_get_many(self, mock_redis):
        """测试批量获取缓存"""
        import json
        
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        mock_redis.mget.return_value = [
            json.dumps({"key": "value1"}),
            None,
            json.dumps({"key": "value3"})
        ]
        
        cache = RedisCache()
        result = cache.get_many(["key1", "key2", "key3"])
        
        assert len(result) == 2  # key2 为 None，不计入
        assert "key1" in result
        assert "key3" in result

    def test_set_many(self, mock_redis):
        """测试批量设置缓存"""
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        mock_pipeline = MagicMock()
        mock_redis.pipeline.return_value = mock_pipeline
        
        cache = RedisCache()
        success = cache.set_many({
            "key1": {"data": "value1"},
            "key2": {"data": "value2"}
        }, ttl=3600)
        
        assert success == True
        mock_pipeline.execute.assert_called_once()

    def test_invalidate_stock_cache(self, mock_redis):
        """测试失效股票缓存"""
        from app.services.cache import RedisCache, CacheConfig
        
        # 重置单例
        RedisCache._instance = None
        RedisCache._client = None
        CacheConfig.ENABLED = True
        
        mock_redis.keys.return_value = ["quantmc:kline:000001:30", "quantmc:quote:000001"]
        mock_redis.delete.return_value = 2
        
        cache = RedisCache()
        count = cache.invalidate_stock("000001")
        
        assert count == 2


class TestCacheWithDataFrame:
    """DataFrame 缓存测试"""

    @pytest.fixture
    def sample_df(self):
        """示例 DataFrame"""
        return pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'open': [10.0, 10.5, 11.0],
            'close': [10.2, 10.8, 11.2],
        })

    def test_set_dataframe(self, sample_df):
        """测试缓存 DataFrame"""
        with patch('app.services.cache.redis.from_url') as mock:
            client = MagicMock()
            client.ping.return_value = True
            mock.return_value = client
            
            from app.services.cache import RedisCache, CacheConfig
            
            # 重置单例
            RedisCache._instance = None
            RedisCache._client = None
            CacheConfig.ENABLED = True
            
            cache = RedisCache()
            success = cache.set("kline:000001", sample_df)
            
            assert success == True

    def test_get_kline(self):
        """测试获取 K线缓存"""
        import json
        
        with patch('app.services.cache.redis.from_url') as mock:
            client = MagicMock()
            client.ping.return_value = True
            mock.return_value = client
            
            from app.services.cache import RedisCache, CacheConfig
            
            # 重置单例
            RedisCache._instance = None
            RedisCache._client = None
            CacheConfig.ENABLED = True
            
            # 模拟缓存数据
            cached_data = [
                {"date": "2024-01-01", "open": 10.0, "close": 10.2},
                {"date": "2024-01-02", "open": 10.5, "close": 10.8},
            ]
            client.get.return_value = json.dumps(cached_data)
            
            cache = RedisCache()
            df = cache.get_kline("000001", 30)
            
            assert df is not None
            assert len(df) == 2
            assert "date" in df.columns
            assert "open" in df.columns


class TestCachedDecorator:
    """缓存装饰器测试"""

    def test_cached_decorator_hit(self):
        """测试装饰器缓存命中"""
        from app.services.cache import cached, cache, CacheConfig
        
        # 模拟缓存命中
        with patch.object(cache, 'get', return_value={"cached": "data"}):
            with patch.object(cache, 'set') as mock_set:
                @cached(ttl=60)
                def get_data(code: str):
                    return {"fresh": "data"}
                
                result = get_data("000001")
                
                # 应该返回缓存数据，不调用 set
                assert result == {"cached": "data"}
                mock_set.assert_not_called()

    def test_cached_decorator_miss(self):
        """测试装饰器缓存未命中"""
        from app.services.cache import cached, cache, CacheConfig
        
        # 模拟缓存未命中
        with patch.object(cache, 'get', return_value=None):
            with patch.object(cache, 'set') as mock_set:
                @cached(ttl=60)
                def get_data(code: str):
                    return {"fresh": "data"}
                
                result = get_data("000001")
                
                # 应该返回新数据并设置缓存
                assert result == {"fresh": "data"}
                mock_set.assert_called_once()
