"""
回测结果模型
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, JSON
from datetime import datetime
from app.database import Base


class BacktestResult(Base):
    """回测结果"""
    __tablename__ = "backtest_results"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # 回测配置
    stock_code = Column(String(20), index=True, nullable=False)
    stock_name = Column(String(50))
    strategy_type = Column(String(50), nullable=False)
    strategy_params = Column(JSON)  # 策略参数
    
    # 回测时间范围
    start_date = Column(String(20))
    end_date = Column(String(20))
    
    # 统计指标
    total_return = Column(Float)  # 总收益率
    annual_return = Column(Float)  # 年化收益率
    max_drawdown = Column(Float)  # 最大回撤
    sharpe_ratio = Column(Float)  # 夏普比率
    win_rate = Column(Float)  # 胜率
    profit_loss_ratio = Column(Float)  # 盈亏比
    
    # 交易统计
    total_trades = Column(Integer, default=0)  # 总交易次数
    win_trades = Column(Integer, default=0)  # 盈利次数
    loss_trades = Column(Integer, default=0)  # 亏损次数
    
    # 详细数据
    trades = Column(JSON)  # 交易记录列表
    equity_curve = Column(JSON)  # 资金曲线
    
    # 元数据
    created_at = Column(DateTime, default=datetime.now, index=True)
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "stock_code": self.stock_code,
            "stock_name": self.stock_name,
            "strategy_type": self.strategy_type,
            "strategy_params": self.strategy_params,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "total_return": self.total_return,
            "annual_return": self.annual_return,
            "max_drawdown": self.max_drawdown,
            "sharpe_ratio": self.sharpe_ratio,
            "win_rate": self.win_rate,
            "profit_loss_ratio": self.profit_loss_ratio,
            "total_trades": self.total_trades,
            "win_trades": self.win_trades,
            "loss_trades": self.loss_trades,
            "trades": self.trades,
            "equity_curve": self.equity_curve,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
