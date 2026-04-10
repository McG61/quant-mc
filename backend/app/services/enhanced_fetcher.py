"""
数据增强服务 - 资金流向、板块、龙虎榜等
"""
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models import Stock
from app.models.enhanced import MoneyFlow, StockSector, SectorIndex, DragonTigerList, StockFinancial


class EnhancedDataFetcher:
    """增强数据抓取器"""
    
    # ==================== 资金流向 ====================
    
    @staticmethod
    def fetch_money_flow(stock_code: str, days: int = 30) -> pd.DataFrame:
        """
        获取个股资金流向数据
        
        Args:
            stock_code: 股票代码
            days: 获取天数
        
        Returns:
            DataFrame with columns: date, main_net_inflow, main_net_inflow_pct, etc.
        """
        # 数据源1: akshare 东方财富
        try:
            df = ak.stock_individual_fund_flow(stock=stock_code, market="sh" if stock_code.startswith("6") else "sz")
            
            # 重命名列
            df = df.rename(columns={
                '日期': 'date',
                '主力净流入-净额': 'main_net_inflow',
                '主力净流入-净占比': 'main_net_inflow_pct',
                '超大单净流入-净额': 'super_large_net_inflow',
                '超大单净流入-净占比': 'super_large_net_inflow_pct',
                '大单净流入-净额': 'large_net_inflow',
                '大单净流入-净占比': 'large_net_inflow_pct',
                '中单净流入-净额': 'medium_net_inflow',
                '中单净流入-净占比': 'medium_net_inflow_pct',
                '小单净流入-净额': 'small_net_inflow',
                '小单净流入-净占比': 'small_net_inflow_pct',
            })
            
            if not df.empty:
                # 检查数据是否够新（最新日期应在7天内）
                latest_date = pd.to_datetime(df.iloc[0]['date']).date()
                days_old = (datetime.now().date() - latest_date).days
                
                if days_old <= 7:
                    df = df.head(days)
                    print(f"✅ 资金流向(东方财富)获取成功: {stock_code}, {len(df)} 条, 最新日期: {latest_date}")
                    return df
                else:
                    print(f"⚠️ 东方财富数据太旧: {stock_code}, 最新日期: {latest_date} (距今{days_old}天)，尝试备用数据源")
            
        except Exception as e:
            print(f"资金流向(东方财富)获取失败 {stock_code}: {e}")
        
        # 数据源2: 东方财富HTTP直接请求
        try:
            import requests
            market_id = "1" if stock_code.startswith("6") else "0"
            url = "http://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
            params = {
                "secid": f"{market_id}.{stock_code}",
                "fields1": "f1,f2,f3,f7",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
                "lmt": str(days),
                "klt": "101"
            }
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
                "Referer": "https://quote.eastmoney.com/"
            }
            
            resp = requests.get(url, params=params, headers=headers, timeout=10)
            
            if resp.status_code == 200:
                data = resp.json()
                klines = data.get("data", {}).get("klines", [])
                
                if klines:
                    rows = []
                    for line in klines:
                        parts = line.split(",")
                        if len(parts) >= 10:
                            rows.append({
                                "date": parts[0],
                                "main_net_inflow": float(parts[1]),
                                "small_net_inflow": float(parts[2]),
                                "medium_net_inflow": float(parts[3]),
                                "large_net_inflow": float(parts[4]),
                                "super_large_net_inflow": float(parts[5]),
                                "main_net_inflow_pct": float(parts[6]),
                                "small_net_inflow_pct": float(parts[7]),
                                "medium_net_inflow_pct": float(parts[8]),
                                "large_net_inflow_pct": float(parts[9]),
                                "super_large_net_inflow_pct": float(parts[10]) if len(parts) > 10 else 0,
                            })
                    
                    if rows:
                        df = pd.DataFrame(rows)
                        # 东方财富返回的是时间升序，需要反转为最新的在前
                        df = df.iloc[::-1].reset_index(drop=True)
                        print(f"✅ 资金流向(东方财富HTTP)获取成功: {stock_code}, {len(df)} 条, 最新日期: {df.iloc[0]['date']}")
                        return df
        except Exception as e:
            print(f"资金流向(东方财富HTTP)获取失败 {stock_code}: {e}")
        
        print(f"❌ 资金流向所有数据源失败: {stock_code}")
        return pd.DataFrame()
    
    @staticmethod
    def save_money_flow_to_db(db: Session, stock_code: str, df: pd.DataFrame) -> int:
        """保存资金流向数据到数据库（已有数据则更新）"""
        count = 0
        updated = 0
        for _, row in df.iterrows():
            try:
                date = pd.to_datetime(row['date']).date()
                
                # 检查是否已存在
                existing = db.query(MoneyFlow).filter(
                    MoneyFlow.stock_code == stock_code,
                    MoneyFlow.trade_date == date
                ).first()
                
                if existing:
                    # 更新已有数据
                    existing.main_net_inflow = row.get('main_net_inflow')
                    existing.main_net_inflow_pct = row.get('main_net_inflow_pct')
                    existing.super_large_net_inflow = row.get('super_large_net_inflow')
                    existing.super_large_net_inflow_pct = row.get('super_large_net_inflow_pct')
                    existing.large_net_inflow = row.get('large_net_inflow')
                    existing.large_net_inflow_pct = row.get('large_net_inflow_pct')
                    existing.medium_net_inflow = row.get('medium_net_inflow')
                    existing.medium_net_inflow_pct = row.get('medium_net_inflow_pct')
                    existing.small_net_inflow = row.get('small_net_inflow')
                    existing.small_net_inflow_pct = row.get('small_net_inflow_pct')
                    updated += 1
                    continue
                
                mf = MoneyFlow(
                    stock_code=stock_code,
                    trade_date=date,
                    main_net_inflow=row.get('main_net_inflow'),
                    main_net_inflow_pct=row.get('main_net_inflow_pct'),
                    super_large_net_inflow=row.get('super_large_net_inflow'),
                    super_large_net_inflow_pct=row.get('super_large_net_inflow_pct'),
                    large_net_inflow=row.get('large_net_inflow'),
                    large_net_inflow_pct=row.get('large_net_inflow_pct'),
                    medium_net_inflow=row.get('medium_net_inflow'),
                    medium_net_inflow_pct=row.get('medium_net_inflow_pct'),
                    small_net_inflow=row.get('small_net_inflow'),
                    small_net_inflow_pct=row.get('small_net_inflow_pct'),
                )
                db.add(mf)
                count += 1
            except Exception as e:
                print(f"保存资金流向失败: {e}")
                continue
        
        db.commit()
        if count > 0 or updated > 0:
            print(f"💾 保存资金流向: {stock_code}, 新增 {count} 条, 更新 {updated} 条")
        return count
    
    # ==================== 板块数据 ====================
    
    @staticmethod
    def fetch_industry_sectors() -> List[Dict]:
        """获取行业板块列表"""
        try:
            df = ak.stock_board_industry_name_em()
            return df.to_dict('records')
        except Exception as e:
            print(f"获取行业板块失败: {e}")
            return []
    
    @staticmethod
    def fetch_concept_sectors() -> List[Dict]:
        """获取概念板块列表"""
        try:
            df = ak.stock_board_concept_name_em()
            return df.to_dict('records')
        except Exception as e:
            print(f"获取概念板块失败: {e}")
            return []
    
    @staticmethod
    def fetch_sector_stocks(sector_name: str, sector_type: str = "industry") -> List[str]:
        """
        获取板块内股票列表
        
        Args:
            sector_name: 板块名称
            sector_type: industry/concept
        
        Returns:
            股票代码列表
        """
        try:
            if sector_type == "industry":
                df = ak.stock_board_industry_cons_em(symbol=sector_name)
            else:
                df = ak.stock_board_concept_cons_em(symbol=sector_name)
            
            return df['代码'].tolist()
        except Exception as e:
            print(f"获取板块股票失败 {sector_name}: {e}")
            return []
    
    @staticmethod
    def fetch_stock_sectors(stock_code: str) -> Dict[str, List[str]]:
        """
        获取股票所属板块
        
        优化策略：
        1. 行业板块：使用 stock_individual_info_em 获取（单次请求）
        2. 概念板块：使用 ak.stock_individual_info_em 获取行业，
           然后用 ak.stock_board_industry_cons_em 反查，
           概念板块改为只查少量热门概念而非遍历全部
        
        Returns:
            {"industry": [...], "concept": [...]}
        """
        result = {"industry": [], "concept": []}
        
        try:
            # 行业板块：单次 API 调用
            industry_df = ak.stock_individual_info_em(symbol=stock_code)
            for _, row in industry_df.iterrows():
                if row['item'] == '行业':
                    result['industry'].append(row['value'])
                    break
        except:
            pass
        
        try:
            # 概念板块优化：使用腾讯/东方财富个股概念接口
            # 方法1：akshare 的 stock_individual_info_em 可能返回概念板块信息
            # 方法2：通过个股所属概念接口一次性获取，而非遍历所有概念
            import requests
            
            # 使用东方财富个股概念板块接口（单次请求获取所有概念）
            market_id = "1" if stock_code.startswith("6") else "0"
            url = f"http://push2.eastmoney.com/api/qt/slist/get"
            params = {
                "secid": f"{market_id}.{stock_code}",
                "spt": 1,
                "fields": "f12,f14",
                "fid": "f62",
                "po": 1,
                "pn": 1,
                "pz": 50,
                "np": 1,
                "ut": "bd1d9ddb04089700cf9c27f6f7426281"
            }
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
                "Referer": "https://quote.eastmoney.com/"
            }
            
            resp = requests.get(url, params=params, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                diff = data.get("data", {}).get("diff", [])
                if diff:
                    for item in diff:
                        concept_name = item.get("f14", "")
                        if concept_name:
                            result["concept"].append(concept_name)
            
            if result["concept"]:
                print(f"✅ 概念板块(东方财富接口)获取成功: {stock_code}, {len(result['concept'])} 个概念")
                return result
        except Exception as e:
            print(f"概念板块(东方财富接口)获取失败 {stock_code}: {e}")
        
        # 备用方案：仅查询前20个热门概念（大幅减少 API 调用）
        if not result["concept"]:
            try:
                concepts = ak.stock_board_concept_name_em()
                for _, concept in concepts.head(20).iterrows():  # 只查前20个概念
                    try:
                        cons = ak.stock_board_concept_cons_em(symbol=concept['板块名称'])
                        if stock_code in cons['代码'].values:
                            result['concept'].append(concept['板块名称'])
                    except:
                        continue
            except:
                pass
        
        return result
    
    @staticmethod
    def save_stock_sectors_to_db(db: Session, stock_code: str, sectors: Dict[str, List[str]]) -> int:
        """保存股票板块关联"""
        count = 0
        
        # 先删除旧的
        db.query(StockSector).filter(StockSector.stock_code == stock_code).delete()
        
        for sector_type, names in sectors.items():
            for name in names:
                ss = StockSector(
                    stock_code=stock_code,
                    sector_name=name,
                    sector_type=sector_type
                )
                db.add(ss)
                count += 1
        
        db.commit()
        return count
    
    # ==================== 龙虎榜 ====================
    
    @staticmethod
    def fetch_dragon_tiger(start_date: Optional[str] = None, days: int = 5) -> pd.DataFrame:
        """
        获取龙虎榜数据
        
        Args:
            start_date: 开始日期，格式 YYYYMMDD
            days: 获取天数
        
        Returns:
            DataFrame
        """
        try:
            if not start_date:
                start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
            
            end_date = datetime.now().strftime("%Y%m%d")
            
            df = ak.stock_lhb_detail_em(start_date=start_date, end_date=end_date)
            
            return df
        except Exception as e:
            print(f"获取龙虎榜失败: {e}")
            return pd.DataFrame()
    
    @staticmethod
    def save_dragon_tiger_to_db(db: Session, df: pd.DataFrame) -> int:
        """保存龙虎榜数据"""
        count = 0
        for _, row in df.iterrows():
            try:
                code = row['代码']
                date = pd.to_datetime(row['日期']).date()
                
                # 检查是否已存在
                existing = db.query(DragonTigerList).filter(
                    DragonTigerList.stock_code == code,
                    DragonTigerList.trade_date == date
                ).first()
                
                if existing:
                    continue
                
                dt = DragonTigerList(
                    stock_code=code,
                    stock_name=row.get('名称', ''),
                    trade_date=date,
                    change_pct=row.get('涨跌幅', 0),
                    reason=row.get('上榜原因', ''),
                    buy_value=row.get('龙虎榜买入金额', 0),
                    sell_value=row.get('龙虎榜卖出金额', 0),
                    net_buy_value=row.get('龙虎榜净买入', 0),
                    buyer1_name=row.get('买入一营业部', ''),
                    buyer1_value=row.get('买入一金额', 0),
                    buyer2_name=row.get('买入二营业部', ''),
                    buyer2_value=row.get('买入二金额', 0),
                    buyer3_name=row.get('买入三营业部', ''),
                    buyer3_value=row.get('买入三金额', 0),
                    seller1_name=row.get('卖出一营业部', ''),
                    seller1_value=row.get('卖出一金额', 0),
                    seller2_name=row.get('卖出二营业部', ''),
                    seller2_value=row.get('卖出二金额', 0),
                    seller3_name=row.get('卖出三营业部', ''),
                    seller3_value=row.get('卖出三金额', 0),
                )
                db.add(dt)
                count += 1
            except Exception as e:
                print(f"保存龙虎榜失败: {e}")
                continue
        
        db.commit()
        return count
    
    # ==================== 财务数据 ====================
    
    @staticmethod
    def fetch_financial_indicator(stock_code: str) -> Dict:
        """
        获取财务指标数据
        
        Returns:
            财务指标字典
        """
        try:
            df = ak.stock_financial_abstract_ths(symbol=stock_code, indicator="按报告期")
            
            if df.empty:
                return {}
            
            # 取最新一期
            latest = df.iloc[0]
            
            return {
                "report_date": pd.to_datetime(latest.get('报告期', None)).date() if pd.notna(latest.get('报告期')) else None,
                "eps": latest.get('每股收益'),
                "bvps": latest.get('每股净资产'),
                "roe": latest.get('净资产收益率'),
                "gross_margin": latest.get('销售毛利率'),
                "net_margin": latest.get('销售净利率'),
            }
        except Exception as e:
            print(f"获取财务指标失败 {stock_code}: {e}")
            return {}
    
    # ==================== 实时行情（批量缓存） ====================
    
    # 类级别缓存：全量行情 DataFrame + 缓存时间
    _spot_cache_df = None
    _spot_cache_time = 0
    _spot_cache_ttl = 30  # 缓存有效期（秒）
    
    @classmethod
    def _get_spot_df(cls) -> pd.DataFrame:
        """获取全量 A 股行情 DataFrame（带 30 秒缓存）"""
        import time
        now = time.time()
        if cls._spot_cache_df is not None and (now - cls._spot_cache_time) < cls._spot_cache_ttl:
            return cls._spot_cache_df
        
        try:
            df = ak.stock_zh_a_spot_em()
            cls._spot_cache_df = df
            cls._spot_cache_time = now
            print(f"✅ 刷新全量行情缓存: {len(df)} 只股票")
            return df
        except Exception as e:
            print(f"刷新全量行情缓存失败: {e}")
            # 返回过期缓存也好过没有
            return cls._spot_cache_df if cls._spot_cache_df is not None else pd.DataFrame()
    
    @classmethod
    def fetch_realtime_quote(cls, stock_code: str, retries: int = 3) -> Dict:
        """
        获取实时行情数据（包含市值、PE、PB等）
        优先从缓存的批量数据中查，未命中再走单股接口
        """
        # 优先从全量缓存中查找
        df = cls._get_spot_df()
        if not df.empty:
            stock = df[df['代码'] == stock_code]
            if not stock.empty:
                row = stock.iloc[0]
                return {
                    "code": stock_code,
                    "name": row.get('名称', ''),
                    "price": float(row.get('最新价', 0) or 0),
                    "change_pct": float(row.get('涨跌幅', 0) or 0),
                    "change_amount": float(row.get('涨跌额', 0) or 0),
                    "volume": int(row.get('成交量', 0) or 0),
                    "amount": float(row.get('成交额', 0) or 0),
                    "high": float(row.get('最高', 0) or 0),
                    "low": float(row.get('最低', 0) or 0),
                    "open": float(row.get('今开', 0) or 0),
                    "prev_close": float(row.get('昨收', 0) or 0),
                    "pe_ratio": float(row.get('市盈率-动态', 0) or 0),
                    "pb_ratio": float(row.get('市净率', 0) or 0),
                    "total_market_value": float(row.get('总市值', 0) or 0),
                    "circulating_market_value": float(row.get('流通市值', 0) or 0),
                    "turnover_rate": float(row.get('换手率', 0) or 0),
                }
        
        # 缓存未命中，走备用接口
        import time
        
        # 数据源2: 腾讯股票接口（备用）
        try:
            print(f"尝试腾讯接口: {stock_code}")
            market = "sh" if stock_code.startswith("6") else "sz"
            symbol = f"{market}{stock_code}"
            
            import requests
            url = f"http://qt.gtimg.cn/q={symbol}"
            resp = requests.get(url, timeout=5)
            resp.encoding = 'gbk'
            
            if resp.status_code == 200:
                data = resp.text
                if '~' in data:
                    parts = data.split('~')
                    if len(parts) >= 40:
                        return {
                            "code": stock_code,
                            "name": parts[1],
                            "price": float(parts[3] or 0),
                            "prev_close": float(parts[4] or 0),
                            "open": float(parts[5] or 0),
                            "volume": int(float(parts[6] or 0) * 100),
                            "change_amount": float(parts[31] or 0),
                            "change_pct": float(parts[32] or 0),
                            "high": float(parts[33] or 0),
                            "low": float(parts[34] or 0),
                            "amount": float(parts[37] or 0) * 10000,
                            "turnover_rate": float(parts[38] or 0),
                            "pe_ratio": float(parts[39] or 0),
                            "pb_ratio": float(parts[46] or 0) if len(parts) > 46 else 0,
                            "total_market_value": float(parts[45] or 0) * 100000000 if len(parts) > 45 else 0,
                            "circulating_market_value": 0,
                        }
        except Exception as e:
            print(f"腾讯接口也失败 {stock_code}: {e}")
        
        # 数据源3: 新浪接口（最后备选）
        try:
            print(f"尝试新浪接口: {stock_code}")
            market = "sh" if stock_code.startswith("6") else "sz"
            symbol = f"{market}{stock_code}"
            
            import requests
            url = f"http://hq.sinajs.cn/list={symbol}"
            resp = requests.get(url, timeout=5)
            resp.encoding = 'gbk'
            
            if resp.status_code == 200:
                data = resp.text
                if '=' in data and '"' in data:
                    content = data.split('"')[1]
                    if content:
                        parts = content.split(',')
                        if len(parts) >= 32:
                            return {
                                "code": stock_code,
                                "name": parts[0],
                                "price": float(parts[3] or 0),
                                "change_pct": round((float(parts[3] or 0) - float(parts[2] or 0)) / float(parts[2] or 1) * 100, 2) if parts[2] else 0,
                                "change_amount": round(float(parts[3] or 0) - float(parts[2] or 0), 2),
                                "volume": int(float(parts[8] or 0)),
                                "amount": float(parts[9] or 0),
                                "high": float(parts[4] or 0),
                                "low": float(parts[5] or 0),
                                "open": float(parts[1] or 0),
                                "prev_close": float(parts[2] or 0),
                                "pe_ratio": 0,
                                "pb_ratio": 0,
                                "total_market_value": 0,
                                "circulating_market_value": 0,
                                "turnover_rate": 0,
                            }
        except Exception as e:
            print(f"新浪接口也失败 {stock_code}: {e}")
        
        return {}
    
    @classmethod
    def fetch_batch_realtime_quotes(cls, stock_codes: List[str]) -> Dict[str, Dict]:
        """
        批量获取多只股票实时行情（从缓存中一次性取）
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            {stock_code: quote_dict, ...}
        """
        df = cls._get_spot_df()
        results = {}
        
        if df.empty:
            return results
        
        for code in stock_codes:
            stock = df[df['代码'] == code]
            if not stock.empty:
                row = stock.iloc[0]
                results[code] = {
                    "code": code,
                    "name": row.get('名称', ''),
                    "price": float(row.get('最新价', 0) or 0),
                    "change_pct": float(row.get('涨跌幅', 0) or 0),
                    "change_amount": float(row.get('涨跌额', 0) or 0),
                    "volume": int(row.get('成交量', 0) or 0),
                    "amount": float(row.get('成交额', 0) or 0),
                    "high": float(row.get('最高', 0) or 0),
                    "low": float(row.get('最低', 0) or 0),
                    "open": float(row.get('今开', 0) or 0),
                    "prev_close": float(row.get('昨收', 0) or 0),
                    "pe_ratio": float(row.get('市盈率-动态', 0) or 0),
                    "pb_ratio": float(row.get('市净率', 0) or 0),
                    "total_market_value": float(row.get('总市值', 0) or 0),
                    "circulating_market_value": float(row.get('流通市值', 0) or 0),
                    "turnover_rate": float(row.get('换手率', 0) or 0),
                }
        
        return results
    
    # ==================== 综合同步 ====================
    
    @staticmethod
    def sync_enhanced_data(db: Session, stock_code: str) -> Dict:
        """
        同步增强数据
        
        Returns:
            {"money_flow": int, "sectors": int, "financial": bool, "quote": bool}
        """
        result = {"money_flow": 0, "sectors": 0, "financial": False, "quote": False}
        
        # 1. 资金流向
        try:
            df = EnhancedDataFetcher.fetch_money_flow(stock_code, days=30)
            if not df.empty:
                result["money_flow"] = EnhancedDataFetcher.save_money_flow_to_db(db, stock_code, df)
        except Exception as e:
            print(f"同步资金流向失败: {e}")
        
        # 2. 板块关联
        try:
            sectors = EnhancedDataFetcher.fetch_stock_sectors(stock_code)
            result["sectors"] = EnhancedDataFetcher.save_stock_sectors_to_db(db, stock_code, sectors)
        except Exception as e:
            print(f"同步板块数据失败: {e}")
        
        # 3. 实时行情
        try:
            quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
            result["quote"] = bool(quote)
        except Exception as e:
            print(f"同步行情数据失败: {e}")
        
        return result
