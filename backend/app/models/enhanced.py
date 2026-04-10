"""
数据增强模型 - 资金流向、板块、龙虎榜等
"""
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class MoneyFlow(Base):
    """资金流向数据"""
    __tablename__ = "money_flows"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    trade_date = Column(Date, comment="交易日期")
    
    # 主力资金
    main_net_inflow = Column(Float, comment="主力净流入(元)")
    main_net_inflow_pct = Column(Float, comment="主力净流入占比%")
    
    # 超大单
    super_large_net_inflow = Column(Float, comment="超大单净流入")
    super_large_net_inflow_pct = Column(Float, comment="超大单净流入占比%")
    
    # 大单
    large_net_inflow = Column(Float, comment="大单净流入")
    large_net_inflow_pct = Column(Float, comment="大单净流入占比%")
    
    # 中单
    medium_net_inflow = Column(Float, comment="中单净流入")
    medium_net_inflow_pct = Column(Float, comment="中单净流入占比%")
    
    # 小单
    small_net_inflow = Column(Float, comment="小单净流入")
    small_net_inflow_pct = Column(Float, comment="小单净流入占比%")
    
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", backref="money_flows")
    
    def __repr__(self):
        return f"<MoneyFlow({self.stock_code} {self.trade_date} 主力:{self.main_net_inflow})>"


class StockSector(Base):
    """股票所属板块"""
    __tablename__ = "stock_sectors"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    sector_name = Column(String(100), comment="板块名称")
    sector_type = Column(String(20), comment="板块类型 industry/concept/region")
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", backref="sectors")
    
    def __repr__(self):
        return f"<StockSector({self.stock_code} -> {self.sector_name})>"


class SectorIndex(Base):
    """板块指数数据"""
    __tablename__ = "sector_indices"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    sector_name = Column(String(100), comment="板块名称")
    sector_type = Column(String(20), comment="板块类型")
    trade_date = Column(Date, comment="交易日期")
    
    change_pct = Column(Float, comment="涨跌幅%")
    turnover = Column(Float, comment="成交额(元)")
    up_count = Column(Integer, comment="上涨股票数")
    down_count = Column(Integer, comment="下跌股票数")
    leading_stock = Column(String(10), comment="领涨股代码")
    leading_stock_name = Column(String(50), comment="领涨股名称")
    leading_change_pct = Column(Float, comment="领涨股涨幅%")
    
    created_at = Column(DateTime, server_default=func.now())
    
    def __repr__(self):
        return f"<SectorIndex({self.sector_name} {self.trade_date} {self.change_pct}%)>"


class DragonTigerList(Base):
    """龙虎榜数据"""
    __tablename__ = "dragon_tiger"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    stock_name = Column(String(50), comment="股票名称")
    trade_date = Column(Date, comment="交易日期")
    
    # 涨跌幅
    change_pct = Column(Float, comment="涨跌幅%")
    
    # 上榜原因
    reason = Column(Text, comment="上榜原因")
    
    # 买入信息
    buy_value = Column(Float, comment="龙虎榜买入金额(元)")
    sell_value = Column(Float, comment="龙虎榜卖出金额(元)")
    net_buy_value = Column(Float, comment="龙虎榜净买入(元)")
    
    # 买入营业部
    buyer1_name = Column(String(100), comment="买入一营业部")
    buyer1_value = Column(Float, comment="买入一金额")
    buyer2_name = Column(String(100), comment="买入二营业部")
    buyer2_value = Column(Float, comment="买入二金额")
    buyer3_name = Column(String(100), comment="买入三营业部")
    buyer3_value = Column(Float, comment="买入三金额")
    
    # 卖出营业部
    seller1_name = Column(String(100), comment="卖出一营业部")
    seller1_value = Column(Float, comment="卖出一金额")
    seller2_name = Column(String(100), comment="卖出二营业部")
    seller2_value = Column(Float, comment="卖出二金额")
    seller3_name = Column(String(100), comment="卖出三营业部")
    seller3_value = Column(Float, comment="卖出三金额")
    
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", backref="dragon_tiger")
    
    def __repr__(self):
        return f"<DragonTiger({self.stock_code} {self.trade_date})>"


class StockFinancial(Base):
    """财务数据摘要"""
    __tablename__ = "stock_financials"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), ForeignKey("stocks.code"), comment="股票代码")
    report_date = Column(Date, comment="报告期")
    
    # 核心指标
    total_revenue = Column(Float, comment="营业总收入(元)")
    net_profit = Column(Float, comment="净利润(元)")
    net_profit_yoy = Column(Float, comment="净利润同比增长%")
    
    # 估值指标
    pe_ratio = Column(Float, comment="市盈率PE")
    pb_ratio = Column(Float, comment="市净率PB")
    total_market_value = Column(Float, comment="总市值(元)")
    circulating_market_value = Column(Float, comment="流通市值(元)")
    
    # 每股指标
    eps = Column(Float, comment="每股收益EPS")
    bvps = Column(Float, comment="每股净资产")
    
    # 盈利能力
    roe = Column(Float, comment="净资产收益率ROE%")
    gross_margin = Column(Float, comment="毛利率%")
    net_margin = Column(Float, comment="净利率%")
    
    created_at = Column(DateTime, server_default=func.now())
    
    # 关联
    stock = relationship("Stock", backref="financials")
    
    def __repr__(self):
        return f"<StockFinancial({self.stock_code} {self.report_date})>"
