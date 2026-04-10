"""
数据抓取服务 - 使用 akshare 获取A股数据
集成 Redis 缓存，支持多数据源重试
"""
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from app.models import Stock, DailyKline
from app.services.cache import cache, CacheConfig, CacheKeyBuilder
import logging
import time

logger = logging.getLogger(__name__)


def get_exchange_by_code(code: str) -> str:
    """
    根据股票代码判断交易所
    
    规则：
    - 6开头: 上海交易所 (sh)
    - 0/3开头: 深圳交易所 (sz)
    - 8/4开头: 北交所 (bj)
    """
    if code.startswith('6'):
        return 'sh'
    elif code.startswith('0') or code.startswith('3'):
        return 'sz'
    elif code.startswith('8') or code.startswith('4'):
        return 'bj'
    else:
        return 'sz'  # 默认深圳


class DataFetcher:
    """A股数据抓取器（带缓存和多数据源重试）"""
    
    @staticmethod
    def get_stock_info(code: str, use_cache: bool = True, retries: int = 3) -> dict:
        """
        获取股票基本信息
        akshare 接口: stock_individual_info_em
        """
        # 尝试从缓存获取
        if use_cache and cache.is_available:
            cache_key = CacheKeyBuilder.stock_info(code)
            cached = cache.get(cache_key)
            if cached:
                logger.debug(f"缓存命中: {cache_key}")
                return cached
        
        # 根据代码判断交易所
        exchange = get_exchange_by_code(code)
        
        for attempt in range(retries):
            try:
                df = ak.stock_individual_info_em(symbol=code)
                info = dict(zip(df['item'], df['value']))
                
                result = {
                    "code": code,
                    "name": info.get("股票简称", ""),
                    "exchange": exchange,
                    "industry": info.get("行业", ""),
                    "list_date": info.get("上市时间", "")
                }
                
                # 设置缓存
                if cache.is_available:
                    cache.set(cache_key, result, CacheConfig.TTL_STOCK_INFO)
                
                logger.info(f"✅ 获取股票信息成功: {code} - {result['name']}")
                return result
                
            except Exception as e:
                logger.warning(f"获取股票信息失败 {code} (尝试 {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(1)  # 等待1秒后重试
        
        # 所有尝试都失败，返回基本信息
        logger.error(f"❌ 获取股票信息失败 {code}，使用默认值")
        return {
            "code": code,
            "name": "",
            "exchange": exchange,
            "industry": "",
            "list_date": ""
        }
    
    @staticmethod
    def get_daily_kline(code: str, start_date: Optional[str] = None, use_cache: bool = True) -> pd.DataFrame:
        """
        获取日线数据（前复权）- 支持多数据源重试
        
        Args:
            code: 股票代码，如 '000001'
            start_date: 起始日期，格式 '20240101'
            use_cache: 是否使用缓存
        
        Returns:
            DataFrame with columns: date, open, high, low, close, volume, amount, turnover_rate
        """
        # 计算缓存天数
        days = 120  # 默认 120 天
        if start_date:
            try:
                start = datetime.strptime(start_date, "%Y%m%d")
                days = (datetime.now() - start).days + 1
            except:
                pass
        
        # 尝试从缓存获取
        if use_cache and cache.is_available:
            cached_df = cache.get_kline(code, days)
            if cached_df is not None and not cached_df.empty:
                logger.debug(f"K线缓存命中: {code}, days={days}")
                return cached_df
        
        # 默认从一年前开始获取
        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        
        end_date = datetime.now().strftime("%Y%m%d")
        
        # 数据源1: akshare 东方财富（主要）
        try:
            logger.info(f"尝试数据源1 (东方财富): {code}, {start_date} - {end_date}")
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"  # 前复权
            )
            
            if df is not None and not df.empty:
                # 重命名列
                df = df.rename(columns={
                    "日期": "date",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                    "成交额": "amount",
                    "换手率": "turnover_rate"
                })
                
                result = df[["date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
                
                # 设置缓存
                if use_cache and cache.is_available:
                    cache.set_kline(code, result, days)
                
                logger.info(f"✅ 数据源1成功: {code}, 获取 {len(result)} 条记录")
                return result
        except Exception as e:
            logger.warning(f"数据源1失败 {code}: {e}")
        
        # 数据源2: 腾讯财经（备用）
        try:
            logger.info(f"尝试数据源2 (腾讯): {code}")
            df = ak.stock_zh_a_hist_tx(
                symbol=code,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"
            )
            
            if df is not None and not df.empty:
                # 腾讯数据列名可能不同，需要适配
                df = df.rename(columns={
                    "date": "date",
                    "open": "open",
                    "high": "high",
                    "low": "low",
                    "close": "close",
                    "volume": "volume",
                    "amount": "amount"
                })
                
                # 确保有 turnover_rate 列
                if "turnover_rate" not in df.columns:
                    df["turnover_rate"] = 0.0
                
                result = df[["date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
                
                if use_cache and cache.is_available:
                    cache.set_kline(code, result, days)
                
                logger.info(f"✅ 数据源2成功: {code}, 获取 {len(result)} 条记录")
                return result
        except Exception as e:
            logger.warning(f"数据源2失败 {code}: {e}")
        
        # 数据源3: 新浪财经（最后备选）
        try:
            logger.info(f"尝试数据源3 (新浪): {code}")
            df = ak.stock_zh_a_daily(
                symbol=code,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"
            )
            
            if df is not None and not df.empty:
                df = df.rename(columns={
                    "date": "date",
                    "open": "open",
                    "high": "high",
                    "low": "low",
                    "close": "close",
                    "volume": "volume",
                    "amount": "amount"
                })
                
                if "turnover_rate" not in df.columns:
                    df["turnover_rate"] = 0.0
                
                result = df[["date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
                
                if use_cache and cache.is_available:
                    cache.set_kline(code, result, days)
                
                logger.info(f"✅ 数据源3成功: {code}, 获取 {len(result)} 条记录")
                return result
        except Exception as e:
            logger.error(f"数据源3也失败 {code}: {e}")
        
        # 数据源4: 腾讯历史K线接口（直接HTTP）
        try:
            logger.info(f"尝试数据源4 (腾讯HTTP): {code}")
            import requests
            import json
            
            market = "sh" if code.startswith("6") else "sz"
            symbol = f"{market}{code}"
            
            # 腾讯K线数据接口（直接返回JSON）
            url = "http://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
            params = {
                "param": f"{symbol},day,,,{days},,qfq",
                "r": "0.123456789"
            }
            headers = {"Referer": "http://gu.qq.com/"}
            
            resp = requests.get(url, params=params, headers=headers, timeout=10)
            
            if resp.status_code == 200:
                data = resp.text
                
                # 尝试解析JSON
                json_data = None
                if data.startswith("{"):
                    # 纯JSON
                    json_data = json.loads(data)
                elif "=" in data:
                    # JSONP格式: fqkline_sh600547={...}
                    json_str = data.split("=", 1)[1]
                    json_data = json.loads(json_str)
                
                if json_data and json_data.get("code") == 0:
                    stock_data = json_data.get("data", {}).get(symbol, {})
                    day_data = stock_data.get("day", [])
                    
                    if day_data:
                        rows = []
                        for item in day_data:
                            # [日期, 开盘, 收盘, 最高, 最低, 成交量]
                            rows.append({
                                "date": item[0],
                                "open": float(item[1]),
                                "close": float(item[2]),
                                "high": float(item[3]),
                                "low": float(item[4]),
                                "volume": int(float(item[5])),
                                "amount": 0.0,
                                "turnover_rate": 0.0
                            })
                        
                        if rows:
                            result = pd.DataFrame(rows)
                            
                            if use_cache and cache.is_available:
                                cache.set_kline(code, result, days)
                            
                            logger.info(f"✅ 数据源4成功: {code}, 获取 {len(result)} 条记录")
                            return result
        except Exception as e:
            logger.error(f"数据源4失败 {code}: {e}")
        
        # 数据源5: 网易财经接口（最后备选）
        try:
            logger.info(f"尝试数据源5 (网易): {code}")
            import requests
            
            # 网易财经历史数据接口
            url = "http://quotes.money.163.com/service/chddata.html"
            params = {
                "code": f"{'0' if code.startswith('6') else '1'}{code}",
                "start": start_date,
                "end": end_date,
                "fields": "TCLOSE;HIGH;LOW;TOPEN;CHG;PCHG;VOTURNOVER;VATURNOVER"
            }
            
            resp = requests.get(url, params=params, timeout=10)
            
            if resp.status_code == 200:
                # 解析 CSV
                import io
                df = pd.read_csv(io.BytesIO(resp.content.encode('gbk')))
                
                if not df.empty:
                    df = df.rename(columns={
                        "日期": "date",
                        "开盘价": "open",
                        "最高价": "high",
                        "最低价": "low",
                        "收盘价": "close",
                        "成交量": "volume",
                        "成交金额": "amount"
                    })
                    
                    # 按日期升序排列
                    df = df.sort_values("date")
                    
                    # 确保有 turnover_rate 列
                    if "turnover_rate" not in df.columns:
                        df["turnover_rate"] = 0.0
                    
                    result = df[["date", "open", "high", "low", "close", "volume", "amount", "turnover_rate"]]
                    
                    if use_cache and cache.is_available:
                        cache.set_kline(code, result, days)
                    
                    logger.info(f"✅ 数据源5成功: {code}, 获取 {len(result)} 条记录")
                    return result
        except Exception as e:
            logger.error(f"数据源5失败 {code}: {e}")
        
        logger.error(f"❌ 所有数据源都失败: {code}")
        return pd.DataFrame()
    
    @staticmethod
    def fetch_daily_kline(code: str, days: int = 120, use_cache: bool = True) -> pd.DataFrame:
        """
        获取最近N天的日线数据（便捷方法）
        
        Args:
            code: 股票代码
            days: 天数，默认120天
            use_cache: 是否使用缓存
        """
        start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
        return DataFetcher.get_daily_kline(code, start_date, use_cache)
    
    @staticmethod
    def save_to_db(db: Session, stock_code: str, df: pd.DataFrame) -> int:
        """
        将K线数据保存到数据库（兼容旧方法名）
        Returns: 新增记录数
        """
        return DataFetcher.save_klines_to_db(db, stock_code, df)
    
    @staticmethod
    def save_klines_to_db(db: Session, stock_code: str, df: pd.DataFrame) -> int:
        """
        将K线数据保存到数据库
        Returns: 新增记录数
        """
        count = 0
        updated = 0
        
        for _, row in df.iterrows():
            try:
                # 处理日期格式
                date_val = row["date"]
                if isinstance(date_val, str):
                    trade_date = datetime.strptime(date_val, "%Y-%m-%d").date()
                else:
                    trade_date = pd.to_datetime(date_val).date()
                
                # 检查是否已存在
                existing = db.query(DailyKline).filter(
                    DailyKline.stock_code == stock_code,
                    DailyKline.trade_date == trade_date
                ).first()
                
                if existing:
                    # 更新已有数据
                    existing.open = float(row["open"])
                    existing.high = float(row["high"])
                    existing.low = float(row["low"])
                    existing.close = float(row["close"])
                    existing.volume = int(row["volume"])
                    existing.amount = float(row["amount"])
                    existing.turnover_rate = float(row.get("turnover_rate", 0))
                    updated += 1
                else:
                    # 新增数据
                    kline = DailyKline(
                        stock_code=stock_code,
                        trade_date=trade_date,
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=int(row["volume"]),
                        amount=float(row["amount"]),
                        turnover_rate=float(row.get("turnover_rate", 0))
                    )
                    db.add(kline)
                    count += 1
            except Exception as e:
                logger.warning(f"保存K线数据失败 {stock_code} {row.get('date')}: {e}")
                continue
        
        db.commit()
        
        # 失效缓存
        if cache.is_available:
            cache.invalidate_stock(stock_code)
        
        if count > 0 or updated > 0:
            logger.info(f"💾 保存K线数据: {stock_code}, 新增 {count} 条, 更新 {updated} 条")
        
        return count
    
    @staticmethod
    def get_realtime_quote(code: str, use_cache: bool = True, retries: int = 3) -> Optional[Dict]:
        """
        获取实时行情
        
        Args:
            code: 股票代码
            use_cache: 是否使用缓存
            retries: 重试次数
        
        Returns:
            行情数据字典
        """
        # 尝试从缓存获取
        if use_cache and cache.is_available:
            cached = cache.get_quote(code)
            if cached:
                return cached
        
        for attempt in range(retries):
            try:
                # 使用 akshare 获取实时行情
                df = ak.stock_zh_a_spot_em()
                stock = df[df['代码'] == code]
                
                if stock.empty:
                    logger.warning(f"未找到股票 {code}")
                    return None
                
                row = stock.iloc[0]
                quote = {
                    "code": code,
                    "name": row['名称'],
                    "price": float(row['最新价']) if pd.notna(row['最新价']) else 0,
                    "change": float(row['涨跌幅']) if pd.notna(row['涨跌幅']) else 0,
                    "change_amount": float(row['涨跌额']) if pd.notna(row['涨跌额']) else 0,
                    "volume": int(row['成交量']) if pd.notna(row['成交量']) else 0,
                    "amount": float(row['成交额']) if pd.notna(row['成交额']) else 0,
                    "high": float(row['最高']) if pd.notna(row['最高']) else 0,
                    "low": float(row['最低']) if pd.notna(row['最低']) else 0,
                    "open": float(row['今开']) if pd.notna(row['今开']) else 0,
                    "prev_close": float(row['昨收']) if pd.notna(row['昨收']) else 0,
                    "pe_ratio": float(row['市盈率-动态']) if pd.notna(row.get('市盈率-动态')) else 0,
                    "pb_ratio": float(row['市净率']) if pd.notna(row.get('市净率')) else 0,
                    "total_market_value": float(row['总市值']) if pd.notna(row.get('总市值')) else 0,
                    "circulating_market_value": float(row['流通市值']) if pd.notna(row.get('流通市值')) else 0,
                    "turnover_rate": float(row['换手率']) if pd.notna(row.get('换手率')) else 0,
                    "timestamp": datetime.now().isoformat()
                }
                
                # 设置缓存
                if cache.is_available:
                    cache.set_quote(code, quote)
                
                logger.info(f"✅ 获取实时行情成功: {code} - {quote['name']}")
                return quote
                
            except Exception as e:
                logger.warning(f"获取实时行情失败 {code} (尝试 {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(2)  # 等待2秒后重试
        
        logger.error(f"❌ 获取实时行情失败 {code}")
        return None
    
    @staticmethod
    def get_batch_quotes(codes: List[str], use_cache: bool = True) -> Dict[str, Dict]:
        """
        批量获取实时行情
        
        Args:
            codes: 股票代码列表
            use_cache: 是否使用缓存
        
        Returns:
            {code: quote} 字典
        """
        result = {}
        
        # 先从缓存获取
        if use_cache and cache.is_available:
            cache_keys = [CacheKeyBuilder.quote(code) for code in codes]
            cached = cache.get_many(cache_keys)
            
            for code in codes:
                key = CacheKeyBuilder.quote(code)
                if key in cached:
                    result[code] = cached[key]
        
        # 获取未缓存的数据
        uncached_codes = [code for code in codes if code not in result]
        
        if uncached_codes:
            try:
                df = ak.stock_zh_a_spot_em()
                
                for code in uncached_codes:
                    stock = df[df['代码'] == code]
                    if not stock.empty:
                        row = stock.iloc[0]
                        quote = {
                            "code": code,
                            "name": row['名称'],
                            "price": float(row['最新价']) if pd.notna(row['最新价']) else 0,
                            "change": float(row['涨跌幅']) if pd.notna(row['涨跌幅']) else 0,
                            "change_amount": float(row['涨跌额']) if pd.notna(row['涨跌额']) else 0,
                            "volume": int(row['成交量']) if pd.notna(row['成交量']) else 0,
                            "amount": float(row['成交额']) if pd.notna(row['成交额']) else 0,
                            "high": float(row['最高']) if pd.notna(row['最高']) else 0,
                            "low": float(row['最低']) if pd.notna(row['最低']) else 0,
                            "open": float(row['今开']) if pd.notna(row['今开']) else 0,
                            "prev_close": float(row['昨收']) if pd.notna(row['昨收']) else 0,
                            "timestamp": datetime.now().isoformat()
                        }
                        result[code] = quote
                        
                        # 设置缓存
                        if cache.is_available:
                            cache.set_quote(code, quote)
            except Exception as e:
                logger.error(f"批量获取行情失败: {e}")
        
        return result
    
    @staticmethod
    def sync_stock_data(db: Session, stock_code: str) -> dict:
        """
        同步单只股票的所有数据
        Returns: {"success": bool, "klines_added": int, "message": str}
        """
        # 获取股票信息（带缓存）
        info = DataFetcher.get_stock_info(stock_code)
        
        # 更新或创建股票记录
        stock = db.query(Stock).filter(Stock.code == stock_code).first()
        if not stock:
            stock = Stock(
                code=stock_code,
                name=info.get("name", ""),
                exchange=info.get("exchange", get_exchange_by_code(stock_code))
            )
            db.add(stock)
            db.commit()
        else:
            # 更新股票信息
            if info.get("name"):
                stock.name = info["name"]
            if info.get("exchange"):
                stock.exchange = info["exchange"]
            db.commit()
        
        # 获取最新数据日期
        latest = db.query(DailyKline).filter(
            DailyKline.stock_code == stock_code
        ).order_by(DailyKline.trade_date.desc()).first()
        
        start_date = None
        if latest:
            # 从最后一条数据的下一天开始获取
            next_day = latest.trade_date + timedelta(days=1)
            start_date = next_day.strftime("%Y%m%d")
        else:
            # 没有历史数据，获取最近一年
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        
        # 拉取日线数据（不使用缓存，需要最新数据）
        df = DataFetcher.get_daily_kline(stock_code, start_date, use_cache=False)
        
        if df.empty:
            return {"success": False, "klines_added": 0, "message": "未获取到数据"}
        
        # 保存到数据库
        added = DataFetcher.save_klines_to_db(db, stock_code, df)
        
        return {
            "success": True,
            "klines_added": added,
            "message": f"成功同步 {added} 条新数据"
        }
    
    @staticmethod
    def invalidate_cache(stock_code: str) -> int:
        """失效股票相关缓存"""
        return cache.invalidate_stock(stock_code)
    
    @staticmethod
    def get_cache_stats() -> dict:
        """获取缓存统计"""
        if not cache.is_available:
            return {"enabled": False, "available": False}
        
        return {
            "enabled": CacheConfig.ENABLED,
            "available": True,
            "ttl": {
                "kline": CacheConfig.TTL_KLINE,
                "quote": CacheConfig.TTL_QUOTE,
                "money_flow": CacheConfig.TTL_MONEY_FLOW,
                "lhb": CacheConfig.TTL_LHB,
            }
        }
