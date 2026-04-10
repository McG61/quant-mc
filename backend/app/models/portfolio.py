"""
持仓与仓位管理模型
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, JSON, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Portfolio(Base):
    """投资组合"""
    __tablename__ = "portfolios"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="组合名称")
    description = Column(String(200), nullable=True, comment="组合描述")
    cash_balance = Column(Float, default=100000.0, comment="可用现金")
    total_value = Column(Float, default=100000.0, comment="总资产（现金+持仓市值）")
    status = Column(String(20), default="active", comment="状态 active/archived")

    # 风控参数
    max_position_pct = Column(Float, default=0.3, comment="单只最大仓位占比(0-1)")
    stop_loss_pct = Column(Float, default=0.08, comment="默认止损比例(0-1)")
    take_profit_pct = Column(Float, default=0.15, comment="默认止盈比例(0-1)")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # 关联
    positions = relationship("Position", back_populates="portfolio", cascade="all, delete-orphan")
    trades = relationship("Trade", back_populates="portfolio", cascade="all, delete-orphan")
    snapshots = relationship("PortfolioSnapshot", back_populates="portfolio", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Portfolio({self.id} {self.name} ¥{self.total_value:.2f})>"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "cash_balance": self.cash_balance,
            "total_value": self.total_value,
            "status": self.status,
            "max_position_pct": self.max_position_pct,
            "stop_loss_pct": self.stop_loss_pct,
            "take_profit_pct": self.take_profit_pct,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Position(Base):
    """持仓"""
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False, comment="组合ID")
    stock_code = Column(String(10), nullable=False, index=True, comment="股票代码")
    stock_name = Column(String(50), comment="股票名称")

    # 仓位信息
    quantity = Column(Integer, default=0, comment="持有数量（股）")
    available_quantity = Column(Integer, default=0, comment="可卖数量（股）")
    avg_cost = Column(Float, default=0, comment="持仓均价")
    current_price = Column(Float, default=0, comment="当前价格")
    market_value = Column(Float, default=0, comment="持仓市值")
    unrealized_pnl = Column(Float, default=0, comment="浮动盈亏")
    pnl_pct = Column(Float, default=0, comment="浮盈亏比例(0-1)")

    # 止盈止损
    stop_loss_price = Column(Float, nullable=True, comment="止损价")
    take_profit_price = Column(Float, nullable=True, comment="止盈价")

    # 状态
    status = Column(String(20), default="open", comment="状态 open/closed")
    tags = Column(JSON, nullable=True, comment="自定义标签")

    opened_at = Column(DateTime, server_default=func.now(), comment="建仓时间")
    closed_at = Column(DateTime, nullable=True, comment="平仓时间")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # 关联
    portfolio = relationship("Portfolio", back_populates="positions")
    trades = relationship("Trade", back_populates="position")

    def __repr__(self):
        return f"<Position({self.stock_code} {self.quantity}股 均价{self.avg_cost:.2f})>"

    def to_dict(self):
        return {
            "id": self.id,
            "portfolio_id": self.portfolio_id,
            "stock_code": self.stock_code,
            "stock_name": self.stock_name,
            "quantity": self.quantity,
            "available_quantity": self.available_quantity,
            "avg_cost": self.avg_cost,
            "current_price": self.current_price,
            "market_value": self.market_value,
            "unrealized_pnl": self.unrealized_pnl,
            "pnl_pct": self.pnl_pct,
            "stop_loss_price": self.stop_loss_price,
            "take_profit_price": self.take_profit_price,
            "status": self.status,
            "tags": self.tags,
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def update_pnl(self, current_price: float):
        """根据当前价格更新盈亏"""
        self.current_price = current_price
        self.market_value = self.quantity * current_price
        if self.avg_cost > 0:
            self.unrealized_pnl = (current_price - self.avg_cost) * self.quantity
            self.pnl_pct = (current_price - self.avg_cost) / self.avg_cost
        else:
            self.unrealized_pnl = 0
            self.pnl_pct = 0


class Trade(Base):
    """交易记录"""
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False, comment="组合ID")
    position_id = Column(Integer, ForeignKey("positions.id"), nullable=True, comment="持仓ID")
    stock_code = Column(String(10), nullable=False, index=True, comment="股票代码")
    stock_name = Column(String(50), comment="股票名称")

    # 交易信息
    direction = Column(String(10), nullable=False, comment="方向 buy/sell")
    quantity = Column(Integer, nullable=False, comment="数量（股）")
    price = Column(Float, nullable=False, comment="成交价格")
    amount = Column(Float, nullable=False, comment="成交金额")

    # 费用
    commission = Column(Float, default=0, comment="佣金")
    stamp_tax = Column(Float, default=0, comment="印花税（仅卖出）")
    transfer_fee = Column(Float, default=0, comment="过户费")
    total_fee = Column(Float, default=0, comment="总费用")
    net_amount = Column(Float, nullable=False, comment="净金额（含费用）")

    # 关联信号
    signal_id = Column(Integer, ForeignKey("signals.id"), nullable=True, comment="触发信号ID")
    reason = Column(String(200), nullable=True, comment="交易原因/备注")
    tags = Column(JSON, nullable=True, comment="自定义标签")

    created_at = Column(DateTime, server_default=func.now())

    # 关联
    portfolio = relationship("Portfolio", back_populates="trades")
    position = relationship("Position", back_populates="trades")
    signal = relationship("Signal")

    def __repr__(self):
        return f"<Trade({self.direction} {self.stock_code} {self.quantity}股 @{self.price:.2f})>"

    def to_dict(self):
        return {
            "id": self.id,
            "portfolio_id": self.portfolio_id,
            "position_id": self.position_id,
            "stock_code": self.stock_code,
            "stock_name": self.stock_name,
            "direction": self.direction,
            "quantity": self.quantity,
            "price": self.price,
            "amount": self.amount,
            "commission": self.commission,
            "stamp_tax": self.stamp_tax,
            "transfer_fee": self.transfer_fee,
            "total_fee": self.total_fee,
            "net_amount": self.net_amount,
            "signal_id": self.signal_id,
            "reason": self.reason,
            "tags": self.tags,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PortfolioSnapshot(Base):
    """组合快照（每日）"""
    __tablename__ = "portfolio_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=False, comment="组合ID")
    date = Column(String(10), nullable=False, comment="日期 YYYY-MM-DD")

    # 资产
    cash_balance = Column(Float, default=0, comment="现金余额")
    total_market_value = Column(Float, default=0, comment="持仓总市值")
    total_value = Column(Float, default=0, comment="总资产")

    # 收益
    daily_return = Column(Float, default=0, comment="当日收益率(0-1)")
    cumulative_return = Column(Float, default=0, comment="累计收益率(0-1)")

    # 统计
    position_count = Column(Integer, default=0, comment="持仓数量")
    top_holdings = Column(JSON, nullable=True, comment="前N大持仓")

    created_at = Column(DateTime, server_default=func.now())

    # 关联
    portfolio = relationship("Portfolio", back_populates="snapshots")

    def __repr__(self):
        return f"<Snapshot({self.portfolio_id} {self.date} ¥{self.total_value:.2f})>"

    def to_dict(self):
        return {
            "id": self.id,
            "portfolio_id": self.portfolio_id,
            "date": self.date,
            "cash_balance": self.cash_balance,
            "total_market_value": self.total_market_value,
            "total_value": self.total_value,
            "daily_return": self.daily_return,
            "cumulative_return": self.cumulative_return,
            "position_count": self.position_count,
            "top_holdings": self.top_holdings,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
