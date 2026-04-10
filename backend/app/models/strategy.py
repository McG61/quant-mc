from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Text, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Strategy(Base):
    """策略配置"""
    __tablename__ = "strategies"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), comment="策略名称")
    type = Column(String(50), comment="策略类型 ma/macd/rsi/boll")
    params = Column(Text, default="{}", comment="策略参数 JSON")
    description = Column(Text, comment="策略描述")
    enabled = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock_strategies = relationship("StockStrategy", back_populates="strategy")
    
    def __repr__(self):
        return f"<Strategy({self.id} {self.name})>"


class StockStrategy(Base):
    """股票-策略订阅关系"""
    __tablename__ = "stock_strategies"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    strategy_id = Column(Integer, ForeignKey("strategies.id"), comment="策略ID")
    enabled = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", back_populates="strategies")
    strategy = relationship("Strategy", back_populates="stock_strategies")
    
    def __repr__(self):
        return f"<StockStrategy({self.stock_code} -> {self.strategy_id})>"
