"""
Redis 缓存服务

提供 K线、行情、资金流向等数据的缓存功能。
支持自动过期、批量操作、缓存预热等。
"""
import os
import json
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Any, Dict, List, Union
import pandas as pd
import redis
from redis import Redis
from redis.exceptions import RedisError
import logging

logger = logging.getLogger(__name__)


class CacheConfig:
    """缓存配置"""
    
    # Redis 连接配置
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # 缓存键前缀
    KEY_PREFIX = "quantmc:"
    
    # 缓存过期时间（秒）
    TTL_KLINE = 3600           # K线数据：1小时
    TTL_QUOTE = 60             # 实时行情：1分钟
    TTL_MONEY_FLOW = 1800      # 资金流向：30分钟
    TTL_LHB = 3600             # 龙虎榜：1小时
    TTL_SECTOR = 3600          # 板块数据：1小时
    TTL_STOCK_INFO = 86400     # 股票信息：24小时
    
    # 是否启用缓存
    ENABLED = os.getenv("REDIS_CACHE_ENABLED", "true").lower() == "true"


class CacheKeyBuilder:
    """缓存键构建器"""
    
    @staticmethod
    def kline(stock_code: str, days: int = 30) -> str:
        """K线缓存键"""
        return f"{CacheConfig.KEY_PREFIX}kline:{stock_code}:{days}"
    
    @staticmethod
    def quote(stock_code: str) -> str:
        """实时行情缓存键"""
        return f"{CacheConfig.KEY_PREFIX}quote:{stock_code}"
    
    @staticmethod
    def money_flow(stock_code: str, days: int = 30) -> str:
        """资金流向缓存键"""
        return f"{CacheConfig.KEY_PREFIX}money_flow:{stock_code}:{days}"
    
    @staticmethod
    def lhb(stock_code: str) -> str:
        """龙虎榜缓存键"""
        return f"{CacheConfig.KEY_PREFIX}lhb:{stock_code}"
    
    @staticmethod
    def sector(sector_code: str) -> str:
        """板块数据缓存键"""
        return f"{CacheConfig.KEY_PREFIX}sector:{sector_code}"
    
    @staticmethod
    def stock_info(stock_code: str) -> str:
        """股票信息缓存键"""
        return f"{CacheConfig.KEY_PREFIX}stock_info:{stock_code}"
    
    @staticmethod
    def signals(strategy_id: int, limit: int = 100) -> str:
        """信号缓存键"""
        return f"{CacheConfig.KEY_PREFIX}signals:{strategy_id}:{limit}"


class RedisCache:
    """Redis 缓存服务"""
    
    _instance: Optional['RedisCache'] = None
    _client: Optional[Redis] = None
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化 Redis 连接"""
        if self._client is None and CacheConfig.ENABLED:
            try:
                self._client = redis.from_url(
                    CacheConfig.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5
                )
                # 测试连接
                self._client.ping()
                logger.info("Redis 缓存连接成功")
            except RedisError as e:
                logger.warning(f"Redis 连接失败，缓存禁用: {e}")
                self._client = None
                CacheConfig.ENABLED = False
    
    @property
    def is_available(self) -> bool:
        """检查缓存是否可用"""
        if not CacheConfig.ENABLED or self._client is None:
            return False
        try:
            self._client.ping()
            return True
        except RedisError:
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if not self.is_available:
            return None
        
        try:
            value = self._client.get(key)
            if value is None:
                return None
            
            # 尝试解析 JSON
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return value
        except RedisError as e:
            logger.error(f"获取缓存失败 {key}: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """设置缓存"""
        if not self.is_available:
            return False
        
        try:
            # 序列化
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False, default=str)
            elif isinstance(value, pd.DataFrame):
                value = value.to_json(orient='records', date_format='iso')
            
            # 设置缓存
            if ttl:
                self._client.setex(key, ttl, value)
            else:
                self._client.set(key, value)
            
            return True
        except RedisError as e:
            logger.error(f"设置缓存失败 {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """删除缓存"""
        if not self.is_available:
            return False
        
        try:
            self._client.delete(key)
            return True
        except RedisError as e:
            logger.error(f"删除缓存失败 {key}: {e}")
            return False
    
    def delete_pattern(self, pattern: str) -> int:
        """批量删除缓存"""
        if not self.is_available:
            return 0
        
        try:
            keys = self._client.keys(pattern)
            if keys:
                return self._client.delete(*keys)
            return 0
        except RedisError as e:
            logger.error(f"批量删除缓存失败 {pattern}: {e}")
            return 0
    
    def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """批量获取缓存"""
        if not self.is_available or not keys:
            return {}
        
        try:
            values = self._client.mget(keys)
            result = {}
            for key, value in zip(keys, values):
                if value is not None:
                    try:
                        result[key] = json.loads(value)
                    except (json.JSONDecodeError, TypeError):
                        result[key] = value
            return result
        except RedisError as e:
            logger.error(f"批量获取缓存失败: {e}")
            return {}
    
    def set_many(self, mapping: Dict[str, Any], ttl: int = None) -> bool:
        """批量设置缓存"""
        if not self.is_available or not mapping:
            return False
        
        try:
            pipe = self._client.pipeline()
            for key, value in mapping.items():
                if isinstance(value, (dict, list)):
                    value = json.dumps(value, ensure_ascii=False, default=str)
                elif isinstance(value, pd.DataFrame):
                    value = value.to_json(orient='records', date_format='iso')
                
                if ttl:
                    pipe.setex(key, ttl, value)
                else:
                    pipe.set(key, value)
            
            pipe.execute()
            return True
        except RedisError as e:
            logger.error(f"批量设置缓存失败: {e}")
            return False
    
    def incr(self, key: str) -> int:
        """计数器增加"""
        if not self.is_available:
            return 0
        
        try:
            return self._client.incr(key)
        except RedisError as e:
            logger.error(f"计数器增加失败 {key}: {e}")
            return 0
    
    def ttl(self, key: str) -> int:
        """获取缓存剩余时间"""
        if not self.is_available:
            return -1
        
        try:
            return self._client.ttl(key)
        except RedisError as e:
            logger.error(f"获取 TTL 失败 {key}: {e}")
            return -1
    
    def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        if not self.is_available:
            return False
        
        try:
            return self._client.exists(key) > 0
        except RedisError as e:
            logger.error(f"检查缓存存在失败 {key}: {e}")
            return False
    
    def clear_all(self) -> int:
        """清空所有缓存"""
        if not self.is_available:
            return 0
        
        return self.delete_pattern(f"{CacheConfig.KEY_PREFIX}*")
    
    # ==================== 业务缓存方法 ====================
    
    def get_kline(self, stock_code: str, days: int = 30) -> Optional[pd.DataFrame]:
        """获取 K线缓存"""
        key = CacheKeyBuilder.kline(stock_code, days)
        data = self.get(key)
        
        if data:
            try:
                df = pd.DataFrame(data)
                df['date'] = pd.to_datetime(df['date'])
                return df
            except Exception as e:
                logger.error(f"解析 K线缓存失败: {e}")
        
        return None
    
    def set_kline(self, stock_code: str, df: pd.DataFrame, days: int = 30) -> bool:
        """设置 K线缓存"""
        key = CacheKeyBuilder.kline(stock_code, days)
        return self.set(key, df, CacheConfig.TTL_KLINE)
    
    def get_quote(self, stock_code: str) -> Optional[Dict]:
        """获取实时行情缓存"""
        key = CacheKeyBuilder.quote(stock_code)
        return self.get(key)
    
    def set_quote(self, stock_code: str, quote: Dict) -> bool:
        """设置实时行情缓存"""
        key = CacheKeyBuilder.quote(stock_code)
        return self.set(key, quote, CacheConfig.TTL_QUOTE)
    
    def get_money_flow(self, stock_code: str, days: int = 30) -> Optional[List[Dict]]:
        """获取资金流向缓存"""
        key = CacheKeyBuilder.money_flow(stock_code, days)
        return self.get(key)
    
    def set_money_flow(self, stock_code: str, flows: List[Dict], days: int = 30) -> bool:
        """设置资金流向缓存"""
        key = CacheKeyBuilder.money_flow(stock_code, days)
        return self.set(key, flows, CacheConfig.TTL_MONEY_FLOW)
    
    def get_lhb(self, stock_code: str) -> Optional[List[Dict]]:
        """获取龙虎榜缓存"""
        key = CacheKeyBuilder.lhb(stock_code)
        return self.get(key)
    
    def set_lhb(self, stock_code: str, data: List[Dict]) -> bool:
        """设置龙虎榜缓存"""
        key = CacheKeyBuilder.lhb(stock_code)
        return self.set(key, data, CacheConfig.TTL_LHB)
    
    def invalidate_stock(self, stock_code: str) -> int:
        """失效股票相关缓存"""
        pattern = f"{CacheConfig.KEY_PREFIX}*:{stock_code}*"
        return self.delete_pattern(pattern)


# 全局缓存实例
cache = RedisCache()


def cached(ttl: int = None, key_builder: callable = None):
    """
    缓存装饰器
    
    用法:
        @cached(ttl=3600, key_builder=lambda code: f"stock:{code}")
        def get_stock(code: str):
            return fetch_stock(code)
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # 构建缓存键
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                # 默认键：函数名 + 参数哈希
                params = f"{args}:{kwargs}"
                params_hash = hashlib.md5(params.encode()).hexdigest()
                cache_key = f"{CacheConfig.KEY_PREFIX}{func.__name__}:{params_hash}"
            
            # 尝试获取缓存
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value
            
            # 执行函数
            result = func(*args, **kwargs)
            
            # 设置缓存
            if result is not None:
                cache.set(cache_key, result, ttl)
            
            return result
        
        return wrapper
    return decorator
