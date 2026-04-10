"""
通知历史记录模型

记录所有发送的通知，支持：
- 去重检测
- 频率限制
- 历史查询
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.sql import func
from app.database import Base


class NotificationLog(Base):
    """通知历史记录"""
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 通知内容
    title = Column(String(200), nullable=False, comment="标题")
    message = Column(Text, nullable=False, comment="消息内容")
    severity = Column(String(10), default="medium", comment="严重程度: low/medium/high/critical")
    category = Column(String(30), nullable=True, comment="分类: signal/alert/trade/system")
    
    # 关联
    related_type = Column(String(20), nullable=True, comment="关联类型: signal/alert/position/trade")
    related_id = Column(Integer, nullable=True, comment="关联ID")
    stock_code = Column(String(10), nullable=True, comment="相关股票代码")
    
    # 发送渠道
    channels = Column(String(200), nullable=True, comment="发送渠道列表 JSON")
    
    # 结果
    success = Column(Boolean, default=False, comment="是否发送成功")
    error_message = Column(Text, nullable=True, comment="错误信息")
    
    # 去重和限流
    dedupe_key = Column(String(100), nullable=True, comment="去重键（用于合并相似通知）")
    
    created_at = Column(DateTime, server_default=func.now(), index=True)

    def __repr__(self):
        return f"<NotificationLog({self.title} @{self.created_at})>"

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "severity": self.severity,
            "category": self.category,
            "related_type": self.related_type,
            "related_id": self.related_id,
            "stock_code": self.stock_code,
            "channels": json.loads(self.channels) if self.channels else [],
            "success": self.success,
            "error_message": self.error_message,
            "dedupe_key": self.dedupe_key,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
