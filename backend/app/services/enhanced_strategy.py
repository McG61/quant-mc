"""
增强策略引擎 - 资金流向、龙虎榜、板块轮动
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import date, timedelta
from typing import List, Dict, Optional
from app.models import Stock, Signal
from app.models.strategy import Strategy, StockStrategy
from app.models.kline import DailyKline
from app.models.enhanced import MoneyFlow, StockSector, DragonTigerList


class EnhancedStrategyEngine:
    """增强策略引擎"""
    
    # ==================== 资金流向策略 ====================
    
    @staticmethod
    def check_money_flow_injection(
        db: Session, 
        stock_code: str, 
        days: int = 3,
        min_inflow: float = 0,
        min_ratio: float = 0
    ) -> Optional[Dict]:
        """
        资金流入策略
        
        Args:
            stock_code: 股票代码
            days: 连续流入天数
            min_inflow: 最小净流入金额（元）
            min_ratio: 最小净流入占比（%）
        
        Returns:
            信号详情或None
        """
        # 获取最近N天的资金流向
        flows = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == stock_code
        ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()
        
        if len(flows) < days:
            return None
        
        # 检查是否连续N天主力净流入
        for f in flows:
            if f.main_net_inflow <= 0:
                return None
            if min_inflow > 0 and f.main_net_inflow < min_inflow:
                return None
            if min_ratio > 0 and (f.main_net_inflow_pct or 0) < min_ratio:
                return None
        
        # 计算总流入
        total_inflow = sum(f.main_net_inflow for f in flows)
        avg_ratio = sum(f.main_net_inflow_pct or 0 for f in flows) / days
        
        return {
            "signal_type": "money_flow_injection",
            "strength": "strong" if avg_ratio > 5 else "medium" if avg_ratio > 2 else "weak",
            "details": {
                "days": days,
                "total_inflow": total_inflow,
                "avg_inflow_ratio": round(avg_ratio, 2),
                "latest_date": flows[0].trade_date.strftime("%Y-%m-%d")
            }
        }
    
    @staticmethod
    def check_money_flow_outflow(
        db: Session,
        stock_code: str,
        days: int = 3,
        min_outflow: float = 0
    ) -> Optional[Dict]:
        """
        资金流出策略 - 卖出信号
        
        检查连续N天主力净流出
        """
        flows = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == stock_code
        ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()
        
        if len(flows) < days:
            return None
        
        # 检查是否连续N天主力净流出
        for f in flows:
            if f.main_net_inflow >= 0:
                return None
        
        total_outflow = abs(sum(f.main_net_inflow for f in flows))
        
        return {
            "signal_type": "money_flow_outflow",
            "strength": "strong" if total_outflow > min_outflow * 3 else "medium",
            "details": {
                "days": days,
                "total_outflow": total_outflow,
                "latest_date": flows[0].trade_date.strftime("%Y-%m-%d")
            }
        }
    
    @staticmethod
    def check_super_large_buy(
        db: Session,
        stock_code: str,
        days: int = 1,
        min_inflow: float = 10000000  # 默认1000万
    ) -> Optional[Dict]:
        """
        超大单买入策略
        
        检测超大单（机构）大额买入
        """
        flows = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == stock_code
        ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()
        
        if len(flows) < days:
            return None
        
        # 检查超大单净流入
        for f in flows:
            if f.super_large_net_inflow < min_inflow:
                return None
        
        total_super = sum(f.super_large_net_inflow for f in flows)
        
        return {
            "signal_type": "super_large_buy",
            "strength": "strong" if total_super > min_inflow * 3 else "medium",
            "details": {
                "days": days,
                "total_super_inflow": total_super,
                "min_inflow": min_inflow,
                "latest_date": flows[0].trade_date.strftime("%Y-%m-%d")
            }
        }
    
    # ==================== 龙虎榜策略 ====================
    
    @staticmethod
    def check_dragon_tiger_buy(
        db: Session,
        stock_code: str,
        days: int = 5,
        min_net_buy: float = 50000000  # 5000万
    ) -> Optional[Dict]:
        """
        龙虎榜净买入策略
        
        检测龙虎榜上机构/游资净买入
        """
        start_date = date.today() - timedelta(days=days)
        
        records = db.query(DragonTigerList).filter(
            DragonTigerList.stock_code == stock_code,
            DragonTigerList.trade_date >= start_date
        ).order_by(DragonTigerList.trade_date.desc()).all()
        
        if not records:
            return None
        
        # 计算净买入
        total_net_buy = sum(r.net_buy_value or 0 for r in records)
        
        if total_net_buy < min_net_buy:
            return None
        
        return {
            "signal_type": "dragon_tiger_buy",
            "strength": "strong" if total_net_buy > min_net_buy * 2 else "medium",
            "details": {
                "days": days,
                "total_net_buy": total_net_buy,
                "appearances": len(records),
                "latest_date": records[0].trade_date.strftime("%Y-%m-%d"),
                "latest_reason": records[0].reason
            }
        }
    
    # ==================== 板块策略 ====================
    
    @staticmethod
    def check_sector_heat(
        db: Session,
        stock_code: str,
        sector_change_threshold: float = 3.0
    ) -> Optional[Dict]:
        """
        板块热度策略
        
        检测股票所属板块是否走强
        """
        # 获取股票所属板块
        sectors = db.query(StockSector).filter(
            StockSector.stock_code == stock_code
        ).all()
        
        if not sectors:
            return None
        
        hot_sectors = []
        
        for s in sectors:
            # 查询板块今日涨幅（简化：从概念板块推断）
            # 实际需要板块指数数据
            # 这里先返回板块信息
            hot_sectors.append({
                "name": s.sector_name,
                "type": s.sector_type
            })
        
        if not hot_sectors:
            return None
        
        return {
            "signal_type": "sector_heat",
            "strength": "medium",
            "details": {
                "sectors": hot_sectors[:5]  # 最多返回5个板块
            }
        }
    
    # ==================== 综合策略 ====================
    
    @staticmethod
    def check_combined_signal(
        db: Session,
        stock_code: str
    ) -> Dict:
        """
        综合信号检测
        
        Returns:
            {"buy": [...], "sell": [...]}
        """
        buy_signals = []
        sell_signals = []
        
        # 1. 资金流入
        signal = EnhancedStrategyEngine.check_money_flow_injection(db, stock_code, days=3)
        if signal:
            buy_signals.append(signal)
        
        # 2. 超大单买入
        signal = EnhancedStrategyEngine.check_super_large_buy(db, stock_code, days=1)
        if signal:
            buy_signals.append(signal)
        
        # 3. 龙虎榜净买入
        signal = EnhancedStrategyEngine.check_dragon_tiger_buy(db, stock_code, days=5)
        if signal:
            buy_signals.append(signal)
        
        # 4. 资金流出
        signal = EnhancedStrategyEngine.check_money_flow_outflow(db, stock_code, days=3)
        if signal:
            sell_signals.append(signal)
        
        return {
            "stock_code": stock_code,
            "buy": buy_signals,
            "sell": sell_signals,
            "recommendation": "buy" if len(buy_signals) >= 2 else "sell" if len(sell_signals) >= 2 else "hold"
        }
    
    # ==================== 生成信号 ====================
    
    @staticmethod
    def generate_enhanced_signals(
        db: Session,
        stock_codes: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        为股票生成增强信号
        
        Args:
            stock_codes: 指定股票列表，None则处理所有活跃股票
        
        Returns:
            信号列表
        """
        signals = []
        
        # 获取股票列表
        if stock_codes:
            stocks = db.query(Stock).filter(
                Stock.code.in_(stock_codes),
                Stock.status == "active"
            ).all()
        else:
            stocks = db.query(Stock).filter(Stock.status == "active").all()
        
        for stock in stocks:
            try:
                result = EnhancedStrategyEngine.check_combined_signal(db, stock.code)
                
                # 只返回有信号的结果
                if result["buy"] or result["sell"]:
                    signals.append(result)
                    
                    # 保存到数据库
                    import json as _json
                    for sig in result["buy"]:
                        signal = Signal(
                            stock_code=stock.code,
                            strategy_id=None,  # 增强信号
                            signal_type="buy",
                            direction="buy",
                            price=0,  # 增强信号无具体价格
                            strength=1.0 if sig.get("strength") == "strong" else 0.6 if sig.get("strength") == "medium" else 0.3,
                            reason=f"{sig['signal_type']}: {sig.get('strength', 'medium')} 信号",
                            details=_json.dumps(sig.get("details", {}), ensure_ascii=False, default=str),
                            is_read=False
                        )
                        db.add(signal)
                    
                    for sig in result["sell"]:
                        signal = Signal(
                            stock_code=stock.code,
                            strategy_id=None,
                            signal_type="sell",
                            direction="sell",
                            price=0,
                            strength=1.0 if sig.get("strength") == "strong" else 0.6 if sig.get("strength") == "medium" else 0.3,
                            reason=f"{sig['signal_type']}: {sig.get('strength', 'medium')} 信号",
                            details=_json.dumps(sig.get("details", {}), ensure_ascii=False, default=str),
                            is_read=False
                        )
                        db.add(signal)
            
            except Exception as e:
                print(f"生成增强信号失败 {stock.code}: {e}")
                continue
        
        db.commit()
        return signals
