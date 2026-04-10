"""
回测引擎 - 用历史数据验证策略收益
"""
from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import List, Dict, Optional, Callable
from app.models import Stock, DailyKline, Strategy
from app.models.strategy import StockStrategy
import pandas as pd
import numpy as np
from dataclasses import dataclass
import json


@dataclass
class BacktestResult:
    """回测结果"""
    stock_code: str
    stock_name: str
    strategy_name: str
    
    # 收益指标
    total_return: float          # 总收益率 %
    annual_return: float         # 年化收益率 %
    benchmark_return: float      # 基准收益率 % (沪深300)
    
    # 风险指标
    max_drawdown: float          # 最大回撤 %
    volatility: float            # 年化波动率 %
    sharpe_ratio: float          # 夏普比率
    sortino_ratio: float         # 索提诺比率
    
    # 交易统计
    total_trades: int            # 总交易次数
    win_trades: int              # 盈利次数
    lose_trades: int             # 亏损次数
    win_rate: float              # 胜率 %
    profit_loss_ratio: float     # 盈亏比
    
    # 交易记录
    trades: List[Dict]           # 交易明细
    
    # 净值曲线
    equity_curve: List[Dict]     # 净值曲线数据


class BacktestEngine:
    """回测引擎"""
    
    def __init__(
        self,
        initial_capital: float = 100000,  # 初始资金 10万
        commission_rate: float = 0.0003,   # 手续费 0.03%
        slippage_rate: float = 0.0001,     # 滑点 0.01%
        risk_free_rate: float = 0.03       # 无风险利率 3%
    ):
        self.initial_capital = initial_capital
        self.commission_rate = commission_rate
        self.slippage_rate = slippage_rate
        self.risk_free_rate = risk_free_rate
    
    def run_backtest(
        self,
        db: Session,
        stock_code: str,
        strategy_type: str,
        params: Dict,
        start_date: date,
        end_date: date,
        strategy_name: str = "自定义策略"
    ) -> BacktestResult:
        """
        运行单只股票的回测
        
        Args:
            db: 数据库会话
            stock_code: 股票代码
            strategy_type: 策略类型
            params: 策略参数
            start_date: 开始日期
            end_date: 结束日期
            strategy_name: 策略名称
        
        Returns:
            回测结果
        """
        # 获取股票信息
        stock = db.query(Stock).filter(Stock.code == stock_code).first()
        if not stock:
            raise ValueError(f"股票 {stock_code} 不存在")
        
        # 获取K线数据
        klines = db.query(DailyKline).filter(
            DailyKline.stock_code == stock_code,
            DailyKline.trade_date >= start_date,
            DailyKline.trade_date <= end_date
        ).order_by(DailyKline.trade_date.asc()).all()
        
        if len(klines) < 30:
            raise ValueError(f"K线数据不足，需要至少30条，实际{len(klines)}条")
        
        # 转为DataFrame
        df = pd.DataFrame([{
            "date": k.trade_date,
            "open": k.open,
            "high": k.high,
            "low": k.low,
            "close": k.close,
            "volume": k.volume
        } for k in klines])
        
        # 获取策略实例
        from app.services import get_strategy
        strategy = get_strategy(strategy_type, params)
        if not strategy:
            raise ValueError(f"未知策略类型: {strategy_type}")
        
        # 运行回测
        trades = []
        equity_curve = []
        position = 0  # 持仓数量
        cash = self.initial_capital
        equity = self.initial_capital
        buy_price = 0
        max_equity = self.initial_capital
        
        for i in range(30, len(df)):
            current_date = df.iloc[i]['date']
            current_price = df.iloc[i]['close']
            
            # 获取历史数据用于分析
            hist_df = df.iloc[:i+1]
            
            # 策略分析
            analysis = strategy.analyze(hist_df)
            signal = analysis.get('signal', 'hold')
            
            # 执行交易
            if signal == 'buy' and position == 0:
                # 买入
                buy_price = current_price * (1 + self.slippage_rate)
                max_shares = int(cash / buy_price / 100) * 100  # 整手
                if max_shares >= 100:
                    commission = max_shares * buy_price * self.commission_rate
                    cost = max_shares * buy_price + commission
                    
                    if cost <= cash:
                        position = max_shares
                        cash -= cost
                        
                        trades.append({
                            "date": current_date.strftime("%Y-%m-%d"),
                            "type": "buy",
                            "price": round(buy_price, 2),
                            "shares": position,
                            "amount": round(cost, 2),
                            "reason": analysis.get('reason', '')
                        })
            
            elif signal == 'sell' and position > 0:
                # 卖出
                sell_price = current_price * (1 - self.slippage_rate)
                revenue = position * sell_price
                commission = revenue * self.commission_rate
                profit = revenue - position * buy_price - commission
                
                cash += revenue - commission
                
                trades.append({
                    "date": current_date.strftime("%Y-%m-%d"),
                    "type": "sell",
                    "price": round(sell_price, 2),
                    "shares": position,
                    "amount": round(revenue - commission, 2),
                    "profit": round(profit, 2),
                    "profit_pct": round(profit / (position * buy_price) * 100, 2),
                    "reason": analysis.get('reason', '')
                })
                
                position = 0
                buy_price = 0
            
            # 计算当前净值
            equity = cash + position * current_price
            max_equity = max(max_equity, equity)
            
            equity_curve.append({
                "date": current_date.strftime("%Y-%m-%d"),
                "equity": round(equity, 2),
                "cash": round(cash, 2),
                "position": position,
                "price": round(current_price, 2)
            })
        
        # 如果还持仓，最后一天平仓
        if position > 0:
            last_price = df.iloc[-1]['close']
            sell_price = last_price * (1 - self.slippage_rate)
            revenue = position * sell_price
            commission = revenue * self.commission_rate
            profit = revenue - position * buy_price - commission
            
            cash += revenue - commission
            
            trades.append({
                "date": df.iloc[-1]['date'].strftime("%Y-%m-%d"),
                "type": "sell",
                "price": round(sell_price, 2),
                "shares": position,
                "amount": round(revenue - commission, 2),
                "profit": round(profit, 2),
                "profit_pct": round(profit / (position * buy_price) * 100, 2),
                "reason": "回测结束平仓"
            })
            
            equity = cash
        
        # 计算指标
        metrics = self._calculate_metrics(
            equity_curve, 
            trades, 
            start_date, 
            end_date,
            df
        )
        
        return BacktestResult(
            stock_code=stock_code,
            stock_name=stock.name,
            strategy_name=strategy_name,
            **metrics,
            trades=trades,
            equity_curve=equity_curve
        )
    
    def _calculate_metrics(
        self,
        equity_curve: List[Dict],
        trades: List[Dict],
        start_date: date,
        end_date: date,
        price_df: pd.DataFrame
    ) -> Dict:
        """计算回测指标"""
        
        # 时间跨度
        days = (end_date - start_date).days
        years = days / 365.25
        
        # 总收益率
        final_equity = equity_curve[-1]['equity'] if equity_curve else self.initial_capital
        total_return = (final_equity - self.initial_capital) / self.initial_capital * 100
        
        # 年化收益率
        annual_return = ((final_equity / self.initial_capital) ** (1 / years) - 1) * 100 if years > 0 else 0
        
        # 基准收益率（沪深300，简化处理）
        first_price = price_df.iloc[0]['close']
        last_price = price_df.iloc[-1]['close']
        benchmark_return = (last_price - first_price) / first_price * 100
        
        # 最大回撤
        max_dd = 0
        peak = self.initial_capital
        for e in equity_curve:
            if e['equity'] > peak:
                peak = e['equity']
            dd = (peak - e['equity']) / peak * 100
            if dd > max_dd:
                max_dd = dd
        
        # 年化波动率
        if len(equity_curve) > 1:
            returns = []
            for i in range(1, len(equity_curve)):
                r = (equity_curve[i]['equity'] - equity_curve[i-1]['equity']) / equity_curve[i-1]['equity']
                returns.append(r)
            volatility = np.std(returns) * np.sqrt(252) * 100
        else:
            volatility = 0
        
        # 夏普比率
        if volatility > 0:
            sharpe_ratio = (annual_return - self.risk_free_rate * 100) / volatility
        else:
            sharpe_ratio = 0
        
        # 索提诺比率（只考虑下行风险）
        if len(equity_curve) > 1:
            negative_returns = [r for r in returns if r < 0]
            if negative_returns:
                downside_std = np.std(negative_returns) * np.sqrt(252) * 100
                sortino_ratio = (annual_return - self.risk_free_rate * 100) / downside_std if downside_std > 0 else 0
            else:
                sortino_ratio = float('inf')
        else:
            sortino_ratio = 0
        
        # 交易统计
        sell_trades = [t for t in trades if t['type'] == 'sell']
        total_trades = len(sell_trades)
        win_trades = len([t for t in sell_trades if t.get('profit', 0) > 0])
        lose_trades = len([t for t in sell_trades if t.get('profit', 0) <= 0])
        win_rate = win_trades / total_trades * 100 if total_trades > 0 else 0
        
        # 盈亏比
        if win_trades > 0 and lose_trades > 0:
            avg_win = np.mean([t['profit'] for t in sell_trades if t.get('profit', 0) > 0])
            avg_lose = abs(np.mean([t['profit'] for t in sell_trades if t.get('profit', 0) <= 0]))
            profit_loss_ratio = avg_win / avg_lose if avg_lose > 0 else 0
        else:
            profit_loss_ratio = 0
        
        return {
            "total_return": round(total_return, 2),
            "annual_return": round(annual_return, 2),
            "benchmark_return": round(benchmark_return, 2),
            "max_drawdown": round(max_dd, 2),
            "volatility": round(volatility, 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "sortino_ratio": round(sortino_ratio, 2) if sortino_ratio != float('inf') else 999,
            "total_trades": total_trades,
            "win_trades": win_trades,
            "lose_trades": lose_trades,
            "win_rate": round(win_rate, 2),
            "profit_loss_ratio": round(profit_loss_ratio, 2)
        }
    
    def compare_strategies(
        self,
        db: Session,
        stock_code: str,
        strategies: List[Dict],
        start_date: date,
        end_date: date
    ) -> List[BacktestResult]:
        """
        比较多个策略在同一股票上的表现
        
        Args:
            strategies: [{"name": "策略名", "type": "策略类型", "params": {...}}, ...]
        """
        results = []
        
        for s in strategies:
            try:
                result = self.run_backtest(
                    db, stock_code, s['type'], s.get('params', {}),
                    start_date, end_date, s['name']
                )
                results.append(result)
            except Exception as e:
                print(f"策略 {s['name']} 回测失败: {e}")
        
        # 按总收益率排序
        results.sort(key=lambda x: x.total_return, reverse=True)
        
        return results
    
    def backtest_portfolio(
        self,
        db: Session,
        stock_codes: List[str],
        strategy_type: str,
        params: Dict,
        start_date: date,
        end_date: date,
        equal_weight: bool = True
    ) -> Dict:
        """
        组合回测 - 多只股票用同一策略
        
        简化版：等权重分配资金
        """
        results = []
        
        for code in stock_codes:
            try:
                result = self.run_backtest(
                    db, code, strategy_type, params,
                    start_date, end_date
                )
                results.append(result)
            except Exception as e:
                print(f"股票 {code} 回测失败: {e}")
        
        if not results:
            return {"error": "没有有效的回测结果"}
        
        # 计算组合收益
        avg_return = np.mean([r.total_return for r in results])
        avg_sharpe = np.mean([r.sharpe_ratio for r in results])
        avg_win_rate = np.mean([r.win_rate for r in results])
        
        return {
            "total_stocks": len(results),
            "avg_return": round(avg_return, 2),
            "avg_sharpe": round(avg_sharpe, 2),
            "avg_win_rate": round(avg_win_rate, 2),
            "best_performer": max(results, key=lambda x: x.total_return).stock_code,
            "worst_performer": min(results, key=lambda x: x.total_return).stock_code,
            "results": [{
                "stock_code": r.stock_code,
                "stock_name": r.stock_name,
                "total_return": r.total_return,
                "sharpe_ratio": r.sharpe_ratio,
                "max_drawdown": r.max_drawdown,
                "win_rate": r.win_rate
            } for r in results]
        }
