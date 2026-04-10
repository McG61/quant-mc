from sqlalchemy import Column, String, DateTime, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Stock(Base):
    """股票池"""
    __tablename__ = "stocks"
    
    code = Column(String(10), primary_key=True, comment="股票代码")
    name = Column(String(50), comment="股票名称")
    exchange = Column(String(10), comment="交易所 sh/sz")
    status = Column(String(20), default="active", comment="状态 active/paused/deleted")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # 关联
    strategies = relationship("StockStrategy", back_populates="stock")
    signals = relationship("Signal", back_populates="stock")
    klines = relationship("DailyKline", back_populates="stock")
    
    def __repr__(self):
        return f"<Stock({self.code} {self.name})>"
