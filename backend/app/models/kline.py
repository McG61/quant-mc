from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class DailyKline(Base):
    """日线K线数据"""
    __tablename__ = "daily_klines"
    __table_args__ = (
        UniqueConstraint("stock_code", "trade_date", name="uix_stock_date"),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    trade_date = Column(Date, comment="交易日期")
    open = Column(Float, comment="开盘价")
    high = Column(Float, comment="最高价")
    low = Column(Float, comment="最低价")
    close = Column(Float, comment="收盘价")
    volume = Column(Float, comment="成交量(手)")
    amount = Column(Float, comment="成交额(元)")
    turnover_rate = Column(Float, comment="换手率%")
    
    # 关联
    stock = relationship("Stock", back_populates="klines")
    
    def __repr__(self):
        return f"<DailyKline({self.stock_code} {self.trade_date} close={self.close})>"
