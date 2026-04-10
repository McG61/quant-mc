from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Signal(Base):
    """交易信号记录"""
    __tablename__ = "signals"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    strategy_id = Column(Integer, ForeignKey("strategies.id"), nullable=True, comment="策略ID（增强信号为空）")
    signal_type = Column(String(20), comment="信号类型 buy/sell")
    direction = Column(String(20), comment="方向 buy/sell/hold")
    price = Column(Float, comment="触发价格")
    strength = Column(Float, default=0, comment="信号强度 0-1")
    reason = Column(Text, comment="信号原因")
    details = Column(Text, nullable=True, comment="详细信息 JSON")
    status = Column(String(20), default="pending", comment="状态 pending/notified/acked/executed/dismissed")
    is_read = Column(Boolean, default=False, comment="是否已读")

    # 信号增强字段（P1新增）
    suggested_action = Column(String(20), nullable=True, comment="建议操作 strong_buy/buy/hold/sell/strong_sell")
    confidence = Column(Integer, nullable=True, comment="信心分 0-100")
    target_price = Column(Float, nullable=True, comment="目标价格")
    stop_loss_price = Column(Float, nullable=True, comment="建议止损价")
    position_advice = Column(Float, nullable=True, comment="建议仓位占比 0-1")

    # 关联交易
    related_position_id = Column(Integer, ForeignKey("positions.id"), nullable=True, comment="关联持仓ID")

    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", back_populates="signals")
    position = relationship("Position", backref="signals")

    def __repr__(self):
        return f"<Signal({self.stock_code} {self.signal_type} @{self.price})>"

    def to_dict(self):
        return {
            "id": self.id,
            "stock_code": self.stock_code,
            "strategy_id": self.strategy_id,
            "signal_type": self.signal_type,
            "direction": self.direction,
            "price": self.price,
            "strength": self.strength,
            "reason": self.reason,
            "details": self.details,
            "status": self.status,
            "is_read": self.is_read,
            "suggested_action": self.suggested_action,
            "confidence": self.confidence,
            "target_price": self.target_price,
            "stop_loss_price": self.stop_loss_price,
            "position_advice": self.position_advice,
            "related_position_id": self.related_position_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
