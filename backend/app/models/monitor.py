"""
监控规则模型

支持用户自定义监控规则，自动检测市场异动：
- 价格突破/跌破
- 涨跌幅超限
- 成交量异动
- 均线交叉
- 止损止盈触发
- 资金流入/流出
"""
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.sql import func
from app.database import Base


class MonitorRule(Base):
    """监控规则"""
    __tablename__ = "monitor_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="规则名称")
    description = Column(Text, nullable=True, comment="规则描述")

    # 监控目标
    target_type = Column(String(20), nullable=False, comment="监控目标类型: stock/portfolio/sector")
    target_codes = Column(Text, nullable=True, comment="监控代码列表 JSON，如 [\"600519\",\"000001\"]，null=全部")

    # 规则类型和条件
    rule_type = Column(String(30), nullable=False, comment="""
规则类型:
- price_above: 价格突破
- price_below: 价格跌破
- change_pct_above: 涨幅超限
- change_pct_below: 跌幅超限
- volume_surge: 成交量异动
- ma_cross: 均线交叉
- stop_loss: 止损触发
- take_profit: 止盈触发
- money_flow_in: 资金大幅流入
- money_flow_out: 资金大幅流出
""")
    condition = Column(Text, nullable=False, comment="规则条件 JSON，如 {\"threshold\": 0.05, \"period\": 5}")
    severity = Column(String(10), default="medium", comment="严重程度: low/medium/high/critical")

    # 触发行为
    action = Column(String(30), default="notify", comment="""
触发行为:
- notify: 仅通知
- signal: 生成信号
- auto_trade: 自动交易（需确认）
""")
    action_params = Column(Text, nullable=True, comment="行为参数 JSON，如 {\"portfolio_id\": 1, \"quantity_pct\": 0.3}")

    # 频率控制
    cooldown_minutes = Column(Integer, default=60, comment="冷却时间（分钟），同一规则触发的最小间隔")
    max_triggers_per_day = Column(Integer, default=3, comment="每日最大触发次数")

    # 状态
    enabled = Column(Boolean, default=True, comment="是否启用")
    last_triggered_at = Column(DateTime, nullable=True, comment="上次触发时间")
    trigger_count_today = Column(Integer, default=0, comment="今日触发次数")
    total_trigger_count = Column(Integer, default=0, comment="累计触发次数")

    # 关联
    portfolio_id = Column(Integer, ForeignKey("portfolios.id"), nullable=True, comment="关联组合ID（用于止损止盈规则）")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<MonitorRule({self.name} {self.rule_type})>"

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "target_type": self.target_type,
            "target_codes": json.loads(self.target_codes) if self.target_codes else None,
            "rule_type": self.rule_type,
            "condition": json.loads(self.condition) if self.condition else {},
            "severity": self.severity,
            "action": self.action,
            "action_params": json.loads(self.action_params) if self.action_params else None,
            "cooldown_minutes": self.cooldown_minutes,
            "max_triggers_per_day": self.max_triggers_per_day,
            "enabled": self.enabled,
            "last_triggered_at": self.last_triggered_at.isoformat() if self.last_triggered_at else None,
            "trigger_count_today": self.trigger_count_today,
            "total_trigger_count": self.total_trigger_count,
            "portfolio_id": self.portfolio_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class MonitorAlert(Base):
    """监控告警记录"""
    __tablename__ = "monitor_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rule_id = Column(Integer, ForeignKey("monitor_rules.id"), nullable=False, comment="规则ID")
    stock_code = Column(String(10), nullable=False, comment="触发的股票代码")
    stock_name = Column(String(50), nullable=True, comment="股票名称")

    # 触发详情
    alert_type = Column(String(30), nullable=False, comment="告警类型（同 rule_type）")
    severity = Column(String(10), default="medium", comment="严重程度")
    message = Column(Text, nullable=False, comment="告警消息")
    trigger_data = Column(Text, nullable=True, comment="触发数据 JSON")

    # 处理状态
    status = Column(String(20), default="pending", comment="状态: pending/acknowledged/resolved/ignored")
    action_taken = Column(String(30), nullable=True, comment="采取的行动: notified/signaled/auto_traded")
    action_result = Column(Text, nullable=True, comment="行动结果 JSON")

    created_at = Column(DateTime, server_default=func.now())
    resolved_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<MonitorAlert({self.alert_type} {self.stock_code})>"

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "rule_id": self.rule_id,
            "stock_code": self.stock_code,
            "stock_name": self.stock_name,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "trigger_data": json.loads(self.trigger_data) if self.trigger_data else None,
            "status": self.status,
            "action_taken": self.action_taken,
            "action_result": json.loads(self.action_result) if self.action_result else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }
