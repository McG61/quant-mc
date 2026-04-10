# 缓存使用指南

## 概述

QuantMC 使用 Redis 缓存来提升数据访问性能，减少对外部 API 的调用频率。

## 配置

### 环境变量

```bash
# Redis 连接
REDIS_URL=redis://localhost:6379/0

# 是否启用缓存
REDIS_CACHE_ENABLED=true
```

### 缓存过期时间

| 数据类型 | 过期时间 | 说明 |
|---------|---------|------|
| K线数据 | 1小时 | 历史数据变化较慢 |
| 实时行情 | 1分钟 | 需要保持较新 |
| 资金流向 | 30分钟 | 日内数据 |
| 龙虎榜 | 1小时 | 每日更新 |
| 股票信息 | 24小时 | 基本不变 |

## 使用方式

### 1. 直接使用缓存

```python
from app.services.cache import cache, CacheKeyBuilder

# 获取缓存
data = cache.get("my_key")

# 设置缓存
cache.set("my_key", {"data": "value"}, ttl=3600)

# 删除缓存
cache.delete("my_key")

# 批量操作
cache.set_many({"key1": "value1", "key2": "value2"}, ttl=3600)
data = cache.get_many(["key1", "key2"])
```

### 2. 使用缓存键构建器

```python
from app.services.cache import CacheKeyBuilder

# K线缓存键
key = CacheKeyBuilder.kline("000001", days=30)

# 行情缓存键
key = CacheKeyBuilder.quote("000001")

# 资金流向缓存键
key = CacheKeyBuilder.money_flow("000001", days=30)
```

### 3. 使用业务缓存方法

```python
from app.services.cache import cache

# K线缓存
df = cache.get_kline("000001", days=30)
cache.set_kline("000001", df, days=30)

# 行情缓存
quote = cache.get_quote("000001")
cache.set_quote("000001", quote)

# 失效股票缓存
cache.invalidate_stock("000001")
```

### 4. 使用装饰器

```python
from app.services.cache import cached, CacheKeyBuilder

@cached(ttl=3600)
def get_expensive_data(code: str):
    # 复杂计算或 API 调用
    return fetch_data(code)

# 自定义缓存键
@cached(ttl=3600, key_builder=lambda code: f"custom:{code}")
def get_custom_data(code: str):
    return fetch_data(code)
```

### 5. 在 DataFetcher 中使用

```python
from app.services.data_fetcher import DataFetcher

# 默认使用缓存
df = DataFetcher.get_daily_kline("000001")

# 禁用缓存（获取最新数据）
df = DataFetcher.get_daily_kline("000001", use_cache=False)

# 实时行情
quote = DataFetcher.get_realtime_quote("000001")

# 批量行情
quotes = DataFetcher.get_batch_quotes(["000001", "600519"])
```

## 监控和调试

### 检查缓存状态

```python
from app.services.cache import cache

# 是否可用
if cache.is_available:
    print("Redis 缓存已连接")

# 获取缓存统计
stats = DataFetcher.get_cache_stats()
print(stats)
```

### 查看缓存剩余时间

```python
from app.services.cache import cache, CacheKeyBuilder

key = CacheKeyBuilder.kline("000001", 30)
ttl = cache.ttl(key)

if ttl > 0:
    print(f"缓存剩余 {ttl} 秒")
elif ttl == -1:
    print("缓存永不过期")
else:
    print("缓存不存在")
```

### 清空缓存

```python
from app.services.cache import cache

# 清空所有 QuantMC 缓存
count = cache.clear_all()
print(f"清空了 {count} 个缓存")
```

## 最佳实践

1. **合理设置 TTL**：根据数据变化频率设置过期时间
2. **缓存穿透**：查询不存在数据时返回空值并缓存短时间
3. **缓存雪崩**：为相同类型数据添加随机 TTL 偏移
4. **缓存预热**：应用启动时预加载热点数据
5. **优雅降级**：Redis 不可用时自动降级到直接查询

## 故障处理

### Redis 连接失败

系统会自动降级，缓存功能禁用但不影响正常业务：

```python
if cache.is_available:
    data = cache.get(key)
else:
    # 直接查询
    data = fetch_from_database()
```

### 缓存数据损坏

系统会自动处理解析失败，返回 None：

```python
data = cache.get(key)
if data is None:
    data = fetch_fresh_data()
    cache.set(key, data)
```
