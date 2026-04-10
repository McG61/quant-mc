"""
持仓与仓位管理服务

核心业务逻辑：
- 买入/卖出（含费用计算）
- 浮盈亏实时更新
- 持仓集中度检查
- 组合总资产计算
- 每日快照
"""
from typing import List, Optional, Dict
from datetime import date, datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.portfolio import Portfolio, Position, Trade, PortfolioSnapshot
from app.models.stock import Stock
from app.services.enhanced_fetcher import EnhancedDataFetcher


# ==================== 费用计算 ====================

# A 股交易费用常量
COMMISSION_RATE = 0.0003      # 佣金率 万3
COMMISSION_MIN = 5.0          # 最低佣金 5元
STAMP_TAX_RATE = 0.001        # 印花税 千1（仅卖出）
TRANSFER_FEE_RATE = 0.00001   # 过户费 万0.1（沪市）


def calc_commission(amount: float) -> float:
    """计算佣金"""
    return max(amount * COMMISSION_RATE, COMMISSION_MIN)


def calc_stamp_tax(amount: float) -> float:
    """计算印花税（仅卖出）"""
    return amount * STAMP_TAX_RATE


def calc_transfer_fee(amount: float, stock_code: str) -> float:
    """计算过户费（沪市股票）"""
    # 6开头为沪市，0/3开头为深市
    if stock_code.startswith("6"):
        return amount * TRANSFER_FEE_RATE
    return 0.0


def calc_buy_fees(amount: float, stock_code: str) -> Dict[str, float]:
    """计算买入费用"""
    commission = calc_commission(amount)
    transfer_fee = calc_transfer_fee(amount, stock_code)
    return {
        "commission": round(commission, 2),
        "stamp_tax": 0.0,
        "transfer_fee": round(transfer_fee, 2),
        "total_fee": round(commission + transfer_fee, 2),
    }


def calc_sell_fees(amount: float, stock_code: str) -> Dict[str, float]:
    """计算卖出费用"""
    commission = calc_commission(amount)
    stamp_tax = calc_stamp_tax(amount)
    transfer_fee = calc_transfer_fee(amount, stock_code)
    return {
        "commission": round(commission, 2),
        "stamp_tax": round(stamp_tax, 2),
        "transfer_fee": round(transfer_fee, 2),
        "total_fee": round(commission + stamp_tax + transfer_fee, 2),
    }


# ==================== Portfolio Service ====================

class PortfolioService:
    """持仓管理服务"""

    # ---------- 组合 CRUD ----------

    @staticmethod
    def create_portfolio(db: Session, name: str, description: str = "",
                        cash_balance: float = 100000.0,
                        max_position_pct: float = 0.3,
                        stop_loss_pct: float = 0.08,
                        take_profit_pct: float = 0.15) -> Portfolio:
        """创建投资组合"""
        portfolio = Portfolio(
            name=name,
            description=description,
            cash_balance=cash_balance,
            total_value=cash_balance,
            max_position_pct=max_position_pct,
            stop_loss_pct=stop_loss_pct,
            take_profit_pct=take_profit_pct,
        )
        db.add(portfolio)
        db.commit()
        db.refresh(portfolio)
        return portfolio

    @staticmethod
    def get_portfolio(db: Session, portfolio_id: int) -> Optional[Portfolio]:
        """获取组合（含实时浮盈亏）"""
        portfolio = db.query(Portfolio).filter(Portfolio.id == portfolio_id).first()
        if not portfolio:
            return None
        # 刷新持仓市值
        PortfolioService.refresh_portfolio_value(db, portfolio)
        return portfolio

    @staticmethod
    def list_portfolios(db: Session, status: str = None) -> List[Portfolio]:
        """列出所有组合"""
        query = db.query(Portfolio)
        if status:
            query = query.filter(Portfolio.status == status)
        return query.order_by(Portfolio.created_at.desc()).all()

    @staticmethod
    def update_portfolio(db: Session, portfolio_id: int, **kwargs) -> Optional[Portfolio]:
        """更新组合信息"""
        portfolio = db.query(Portfolio).filter(Portfolio.id == portfolio_id).first()
        if not portfolio:
            return None
        for key, value in kwargs.items():
            if hasattr(portfolio, key) and value is not None:
                setattr(portfolio, key, value)
        db.commit()
        db.refresh(portfolio)
        return portfolio

    @staticmethod
    def delete_portfolio(db: Session, portfolio_id: int) -> bool:
        """删除组合"""
        portfolio = db.query(Portfolio).filter(Portfolio.id == portfolio_id).first()
        if not portfolio:
            return False
        db.delete(portfolio)
        db.commit()
        return True

    # ---------- 买入/卖出 ----------

    @staticmethod
    def buy(db: Session, portfolio_id: int, stock_code: str,
            quantity: int, price: float,
            reason: str = None, signal_id: int = None,
            tags: list = None) -> Dict:
        """
        买入股票

        Args:
            portfolio_id: 组合ID
            stock_code: 股票代码
            quantity: 买入数量（必须为100的整数倍）
            price: 买入价格
            reason: 交易原因
            signal_id: 关联信号ID
            tags: 标签

        Returns:
            {trade, position, portfolio}
        """
        portfolio = db.query(Portfolio).filter(Portfolio.id == portfolio_id).first()
        if not portfolio:
            raise ValueError(f"组合不存在: {portfolio_id}")

        # 检查数量
        if quantity <= 0 or quantity % 100 != 0:
            raise ValueError("买入数量必须为100的整数倍")

        amount = quantity * price
        fees = calc_buy_fees(amount, stock_code)
        net_amount = amount + fees["total_fee"]  # 买入：实际花费 = 金额 + 费用

        # 检查资金
        if net_amount > portfolio.cash_balance:
            raise ValueError(
                f"资金不足: 需要 ¥{net_amount:.2f}，可用 ¥{portfolio.cash_balance:.2f}"
            )

        # 检查持仓集中度
        position_pct = (amount + fees["total_fee"]) / portfolio.total_value if portfolio.total_value > 0 else 1
        existing_position = db.query(Position).filter(
            and_(Position.portfolio_id == portfolio_id,
                 Position.stock_code == stock_code,
                 Position.status == "open")
        ).first()
        existing_value = existing_position.market_value if existing_position else 0
        total_position_value = existing_value + amount
        if total_position_value / portfolio.total_value > portfolio.max_position_pct:
            raise ValueError(
                f"超过最大仓位限制 {portfolio.max_position_pct*100:.0f}%: "
                f"买入后占比 {total_position_value/portfolio.total_value*100:.1f}%"
            )

        # 获取股票名称
        stock = db.query(Stock).filter(Stock.code == stock_code).first()
        stock_name = stock.name if stock else stock_code

        # 更新或创建持仓
        if existing_position:
            # 加仓：加权平均成本
            old_total = existing_position.avg_cost * existing_position.quantity
            new_total = old_total + amount
            existing_position.quantity += quantity
            existing_position.available_quantity += quantity
            existing_position.avg_cost = round(new_total / existing_position.quantity, 4)
            existing_position.current_price = price
            existing_position.update_pnl(price)
            existing_position.updated_at = datetime.now()
            position = existing_position
        else:
            # 新建仓
            position = Position(
                portfolio_id=portfolio_id,
                stock_code=stock_code,
                stock_name=stock_name,
                quantity=quantity,
                available_quantity=quantity,
                avg_cost=round(price + fees["total_fee"] / quantity, 4),  # 含费用均价
                current_price=price,
                stop_loss_price=round(price * (1 - portfolio.stop_loss_pct), 2),
                take_profit_price=round(price * (1 + portfolio.take_profit_pct), 2),
                status="open",
                tags=tags,
            )
            position.update_pnl(price)
            db.add(position)

        # 创建交易记录
        trade = Trade(
            portfolio_id=portfolio_id,
            position_id=position.id,
            stock_code=stock_code,
            stock_name=stock_name,
            direction="buy",
            quantity=quantity,
            price=price,
            amount=round(amount, 2),
            commission=fees["commission"],
            stamp_tax=fees["stamp_tax"],
            transfer_fee=fees["transfer_fee"],
            total_fee=fees["total_fee"],
            net_amount=round(net_amount, 2),
            signal_id=signal_id,
            reason=reason,
            tags=tags,
        )
        db.add(trade)

        # 扣减现金
        portfolio.cash_balance = round(portfolio.cash_balance - net_amount, 2)
        portfolio.updated_at = datetime.now()

        db.commit()
        db.refresh(position)
        db.refresh(trade)

        # 刷新组合总资产
        PortfolioService.refresh_portfolio_value(db, portfolio)

        return {
            "trade": trade.to_dict(),
            "position": position.to_dict(),
            "portfolio": portfolio.to_dict(),
        }

    @staticmethod
    def sell(db: Session, portfolio_id: int, stock_code: str,
             quantity: int, price: float,
             reason: str = None, signal_id: int = None,
             tags: list = None) -> Dict:
        """
        卖出股票

        Args:
            quantity: 卖出数量（必须为100的整数倍，不超过可卖数量）
            price: 卖出价格
        """
        portfolio = db.query(Portfolio).filter(Portfolio.id == portfolio_id).first()
        if not portfolio:
            raise ValueError(f"组合不存在: {portfolio_id}")

        if quantity <= 0 or quantity % 100 != 0:
            raise ValueError("卖出数量必须为100的整数倍")

        # 查找持仓
        position = db.query(Position).filter(
            and_(Position.portfolio_id == portfolio_id,
                 Position.stock_code == stock_code,
                 Position.status == "open")
        ).first()
        if not position:
            raise ValueError(f"未持有 {stock_code}")
        if quantity > position.available_quantity:
            raise ValueError(
                f"可卖数量不足: 持有 {position.quantity}股，可卖 {position.available_quantity}股"
            )

        amount = quantity * price
        fees = calc_sell_fees(amount, stock_code)
        net_amount = amount - fees["total_fee"]  # 卖出：实际到账 = 金额 - 费用

        # 更新持仓
        position.quantity -= quantity
        position.available_quantity -= quantity
        position.current_price = price
        position.updated_at = datetime.now()

        if position.quantity == 0:
            # 清仓
            position.status = "closed"
            position.closed_at = datetime.now()
            position.unrealized_pnl = 0
            position.pnl_pct = 0
            position.market_value = 0
        else:
            position.update_pnl(price)

        # 创建交易记录
        trade = Trade(
            portfolio_id=portfolio_id,
            position_id=position.id,
            stock_code=stock_code,
            stock_name=position.stock_name,
            direction="sell",
            quantity=quantity,
            price=price,
            amount=round(amount, 2),
            commission=fees["commission"],
            stamp_tax=fees["stamp_tax"],
            transfer_fee=fees["transfer_fee"],
            total_fee=fees["total_fee"],
            net_amount=round(net_amount, 2),
            signal_id=signal_id,
            reason=reason,
            tags=tags,
        )
        db.add(trade)

        # 回收现金
        portfolio.cash_balance = round(portfolio.cash_balance + net_amount, 2)
        portfolio.updated_at = datetime.now()

        db.commit()
        db.refresh(position)
        db.refresh(trade)

        # 刷新组合总资产
        PortfolioService.refresh_portfolio_value(db, portfolio)

        return {
            "trade": trade.to_dict(),
            "position": position.to_dict(),
            "portfolio": portfolio.to_dict(),
        }

    # ---------- 持仓查询 ----------

    @staticmethod
    def list_positions(db: Session, portfolio_id: int,
                      status: str = "open") -> List[Position]:
        """列出持仓"""
        query = db.query(Position).filter(Position.portfolio_id == portfolio_id)
        if status:
            query = query.filter(Position.status == status)
        return query.order_by(Position.opened_at.desc()).all()

    @staticmethod
    def get_position(db: Session, position_id: int) -> Optional[Position]:
        """获取单个持仓"""
        return db.query(Position).filter(Position.id == position_id).first()

    @staticmethod
    def update_position(db: Session, position_id: int, **kwargs) -> Optional[Position]:
        """更新持仓信息（止损止盈价、标签等，不涉及交易）"""
        position = db.query(Position).filter(Position.id == position_id).first()
        if not position:
            return None
        allowed_fields = {"stop_loss_price", "take_profit_price", "tags"}
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(position, key, value)
        db.commit()
        db.refresh(position)
        return position

    @staticmethod
    def close_position(db: Session, position_id: int, price: float,
                       reason: str = "手动平仓") -> Dict:
        """按当前价平仓"""
        position = db.query(Position).filter(Position.id == position_id).first()
        if not position:
            raise ValueError(f"持仓不存在: {position_id}")
        if position.status == "closed":
            raise ValueError("持仓已平仓")
        return PortfolioService.sell(
            db, position.portfolio_id, position.stock_code,
            position.available_quantity, price, reason=reason
        )

    # ---------- 交易记录 ----------

    @staticmethod
    def list_trades(db: Session, portfolio_id: int,
                    stock_code: str = None,
                    direction: str = None,
                    limit: int = 50) -> List[Trade]:
        """查询交易记录"""
        query = db.query(Trade).filter(Trade.portfolio_id == portfolio_id)
        if stock_code:
            query = query.filter(Trade.stock_code == stock_code)
        if direction:
            query = query.filter(Trade.direction == direction)
        return query.order_by(Trade.created_at.desc()).limit(limit).all()

    # ---------- 组合价值刷新 ----------

    @staticmethod
    def refresh_portfolio_value(db: Session, portfolio: Portfolio) -> Portfolio:
        """刷新组合总资产（基于实时行情）"""
        positions = db.query(Position).filter(
            and_(Position.portfolio_id == portfolio.id, Position.status == "open")
        ).all()

        if not positions:
            portfolio.total_value = portfolio.cash_balance
            db.commit()
            return portfolio

        # 批量获取实时行情
        codes = [p.stock_code for p in positions]
        quotes = EnhancedDataFetcher.fetch_batch_realtime_quotes(codes)

        total_market_value = 0.0
        for pos in positions:
            quote = quotes.get(pos.stock_code, {})
            current_price = quote.get("price", pos.current_price)
            if current_price > 0:
                pos.update_pnl(current_price)
            total_market_value += pos.market_value

        portfolio.total_value = round(portfolio.cash_balance + total_market_value, 2)
        db.commit()
        return portfolio

    # ---------- 每日快照 ----------

    @staticmethod
    def take_snapshot(db: Session, portfolio_id: int) -> Optional[PortfolioSnapshot]:
        """创建每日快照"""
        portfolio = PortfolioService.get_portfolio(db, portfolio_id)
        if not portfolio:
            return None

        today = date.today().isoformat()

        # 检查是否已有今日快照
        existing = db.query(PortfolioSnapshot).filter(
            and_(PortfolioSnapshot.portfolio_id == portfolio_id,
                 PortfolioSnapshot.date == today)
        ).first()

        positions = db.query(Position).filter(
            and_(Position.portfolio_id == portfolio_id, Position.status == "open")
        ).all()

        # 计算前一日快照用于算日收益率
        prev_snapshot = db.query(PortfolioSnapshot).filter(
            PortfolioSnapshot.portfolio_id == portfolio_id
        ).order_by(PortfolioSnapshot.date.desc()).first()

        daily_return = 0.0
        if prev_snapshot and prev_snapshot.total_value > 0:
            daily_return = (portfolio.total_value - prev_snapshot.total_value) / prev_snapshot.total_value

        cumulative_return = 0.0
        # 初始资金取组合创建时的 cash_balance（total_value 初始等于 cash_balance）
        initial_value = 100000.0  # 默认
        if prev_snapshot:
            # 找最早的快照
            first_snapshot = db.query(PortfolioSnapshot).filter(
                PortfolioSnapshot.portfolio_id == portfolio_id
            ).order_by(PortfolioSnapshot.date.asc()).first()
            if first_snapshot:
                initial_value = first_snapshot.total_value
        if initial_value > 0:
            cumulative_return = (portfolio.total_value - initial_value) / initial_value

        # 前N大持仓
        sorted_positions = sorted(positions, key=lambda p: p.market_value, reverse=True)
        top_holdings = [
            {"code": p.stock_code, "name": p.stock_name,
             "value": round(p.market_value, 2), "pct": round(p.market_value / portfolio.total_value, 4) if portfolio.total_value > 0 else 0}
            for p in sorted_positions[:5]
        ]

        total_market_value = sum(p.market_value for p in positions)

        snapshot_data = {
            "portfolio_id": portfolio_id,
            "date": today,
            "cash_balance": round(portfolio.cash_balance, 2),
            "total_market_value": round(total_market_value, 2),
            "total_value": round(portfolio.total_value, 2),
            "daily_return": round(daily_return, 6),
            "cumulative_return": round(cumulative_return, 6),
            "position_count": len(positions),
            "top_holdings": top_holdings,
        }

        if existing:
            # 更新今日快照
            for key, value in snapshot_data.items():
                setattr(existing, key, value)
            db.commit()
            db.refresh(existing)
            return existing
        else:
            snapshot = PortfolioSnapshot(**snapshot_data)
            db.add(snapshot)
            db.commit()
            db.refresh(snapshot)
            return snapshot

    @staticmethod
    def list_snapshots(db: Session, portfolio_id: int,
                      limit: int = 30) -> List[PortfolioSnapshot]:
        """查询快照历史"""
        return db.query(PortfolioSnapshot).filter(
            PortfolioSnapshot.portfolio_id == portfolio_id
        ).order_by(PortfolioSnapshot.date.desc()).limit(limit).all()

    # ---------- 绩效分析 ----------

    @staticmethod
    def get_performance(db: Session, portfolio_id: int) -> Dict:
        """组合绩效分析"""
        portfolio = PortfolioService.get_portfolio(db, portfolio_id)
        if not portfolio:
            return {}

        positions = db.query(Position).filter(
            and_(Position.portfolio_id == portfolio_id, Position.status == "open")
        ).all()

        trades = db.query(Trade).filter(
            Trade.portfolio_id == portfolio_id
        ).all()

        # 基本统计
        total_market_value = sum(p.market_value for p in positions)
        total_unrealized_pnl = sum(p.unrealized_pnl for p in positions)

        # 持仓分布
        position_distribution = []
        for p in positions:
            weight = p.market_value / portfolio.total_value if portfolio.total_value > 0 else 0
            position_distribution.append({
                "code": p.stock_code,
                "name": p.stock_name,
                "market_value": round(p.market_value, 2),
                "weight": round(weight, 4),
                "pnl_pct": round(p.pnl_pct * 100, 2),  # 转百分比
                "unrealized_pnl": round(p.unrealized_pnl, 2),
            })

        # 交易统计
        buy_trades = [t for t in trades if t.direction == "buy"]
        sell_trades = [t for t in trades if t.direction == "sell"]
        total_fees = sum(t.total_fee for t in trades)

        # 止损/止盈触发检查
        alerts = []
        for p in positions:
            if p.stop_loss_price and p.current_price <= p.stop_loss_price:
                alerts.append({
                    "type": "stop_loss",
                    "code": p.stock_code,
                    "name": p.stock_name,
                    "current_price": p.current_price,
                    "stop_loss_price": p.stop_loss_price,
                    "message": f"⚠️ {p.stock_name}({p.stock_code}) 触及止损价 {p.stop_loss_price}，当前价 {p.current_price}"
                })
            if p.take_profit_price and p.current_price >= p.take_profit_price:
                alerts.append({
                    "type": "take_profit",
                    "code": p.stock_code,
                    "name": p.stock_name,
                    "current_price": p.current_price,
                    "take_profit_price": p.take_profit_price,
                    "message": f"🎯 {p.stock_name}({p.stock_code}) 达到止盈价 {p.take_profit_price}，当前价 {p.current_price}"
                })

        return {
            "portfolio": portfolio.to_dict(),
            "summary": {
                "total_value": round(portfolio.total_value, 2),
                "cash_balance": round(portfolio.cash_balance, 2),
                "cash_ratio": round(portfolio.cash_balance / portfolio.total_value, 4) if portfolio.total_value > 0 else 0,
                "market_value": round(total_market_value, 2),
                "unrealized_pnl": round(total_unrealized_pnl, 2),
                "position_count": len(positions),
                "trade_count": len(trades),
                "buy_count": len(buy_trades),
                "sell_count": len(sell_trades),
                "total_fees": round(total_fees, 2),
            },
            "positions": position_distribution,
            "alerts": alerts,
        }
