"""
通知配置 API
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from pydantic import BaseModel, Field
from typing import Optional, List
import os
import json
from pathlib import Path

from app.database import get_db

router = APIRouter(prefix="/notifications", tags=["notifications"])


# 配置文件路径
CONFIG_FILE = Path(__file__).parent.parent.parent / "notification_config.json"


class NotificationConfig(BaseModel):
    """通知配置"""
    # 企业微信
    wecom_enabled: bool = False
    wecom_webhook: Optional[str] = None
    
    # 钉钉
    dingtalk_enabled: bool = False
    dingtalk_webhook: Optional[str] = None
    dingtalk_secret: Optional[str] = None
    
    # Telegram
    telegram_enabled: bool = False
    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    
    # 邮件
    email_enabled: bool = False
    smtp_host: Optional[str] = None
    smtp_port: int = 465
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    email_from: Optional[str] = None
    email_to: Optional[str] = None
    
    # Server酱
    serverchan_enabled: bool = False
    serverchan_key: Optional[str] = None
    
    # 飞书
    feishu_enabled: bool = False
    feishu_webhook: Optional[str] = None
    feishu_secret: Optional[str] = None
    
    # 通知设置
    signal_channels: List[str] = ["wecom", "feishu", "telegram"]  # 信号通知渠道
    backtest_channels: List[str] = ["wecom", "feishu", "telegram"]  # 回测通知渠道
    notify_on_buy: bool = True  # 买入信号通知
    notify_on_sell: bool = True  # 卖出信号通知
    quiet_hours_start: Optional[int] = None  # 静默时段开始 (0-23)
    quiet_hours_end: Optional[int] = None  # 静默时段结束
    
    # P1-4: 通知分级
    severity_channels: dict = {
        "low": ["feishu"],           # 低优先级：仅飞书
        "medium": ["feishu", "wecom"],  # 中优先级：飞书+企业微信
        "high": ["feishu", "wecom", "telegram"],  # 高优先级：多渠道
        "critical": ["feishu", "wecom", "telegram", "email"],  # 紧急：全部渠道
    }
    
    # 智能推送
    merge_window_minutes: int = 5  # 合并窗口（分钟）
    max_merge_count: int = 10  # 单次合并最大条数
    dedupe_window_minutes: int = 30  # 去重窗口（分钟）
    rate_limit_per_hour: int = 50  # 每小时最大通知数


def load_config() -> NotificationConfig:
    """加载配置"""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
            return NotificationConfig(**data)
    return NotificationConfig()


def save_config(config: NotificationConfig):
    """保存配置"""
    with open(CONFIG_FILE, "w") as f:
        json.dump(config.model_dump(), f, indent=2, ensure_ascii=False)


@router.get("/config")
def get_notification_config(raw: bool = True):
    """
    获取通知配置
    
    Args:
        raw: 是否返回原始数据（默认True）。设为False返回脱敏数据。
    """
    config = load_config()
    data = config.model_dump()
    
    if not raw:
        # 脱敏处理
        if data.get("wecom_webhook"):
            data["wecom_webhook"] = data["wecom_webhook"][:30] + "..."
        if data.get("dingtalk_webhook"):
            data["dingtalk_webhook"] = data["dingtalk_webhook"][:30] + "..."
        if data.get("telegram_token"):
            data["telegram_token"] = data["telegram_token"][:10] + "..."
        if data.get("smtp_password"):
            data["smtp_password"] = "******"
        if data.get("serverchan_key"):
            data["serverchan_key"] = data["serverchan_key"][:10] + "..."
        if data.get("feishu_webhook"):
            data["feishu_webhook"] = data["feishu_webhook"][:30] + "..."
        if data.get("feishu_secret"):
            data["feishu_secret"] = "******"
    
    return data


@router.post("/config")
def update_notification_config(config: NotificationConfig):
    """更新通知配置"""
    # 加载现有配置，防止脱敏值覆盖真实值
    existing = load_config()
    existing_data = existing.model_dump()
    new_data = config.model_dump()
    
    # 脱敏占位符列表（这些值不应覆盖真实配置）
    # 检测规则：包含 "******" 或以 "..." 结尾（URL类脱敏），或值就是 "******"
    def is_masked(key: str, value) -> bool:
        if not isinstance(value, str) or not value:
            return False
        # 密码类：精确匹配 ******
        if value == "******":
            return True
        # URL类：截断后加了 "..." 如 "https://open.feishu.cn/open-ap..."
        if value.endswith("..."):
            return True
        # key 名中带 secret/password/key 的，包含 ****** 也算脱敏
        if "******" in value and any(kw in key for kw in ["secret", "password", "key", "token"]):
            return True
        return False
    
    for key, value in new_data.items():
        if value is None:
            continue
        # 如果新值是脱敏占位符，保留原值
        if is_masked(key, value):
            if existing_data.get(key):
                new_data[key] = existing_data[key]
            else:
                # 原来也没值，设为 None 而不是保存脱敏值
                new_data[key] = None
    
    merged_config = NotificationConfig(**new_data)
    save_config(merged_config)
    
    # 更新环境变量（用于当前会话）
    if merged_config.wecom_webhook:
        os.environ["WECOM_WEBHOOK_URL"] = merged_config.wecom_webhook
    
    if merged_config.dingtalk_webhook:
        os.environ["DINGTALK_WEBHOOK_URL"] = merged_config.dingtalk_webhook
    if merged_config.dingtalk_secret:
        os.environ["DINGTALK_SECRET"] = merged_config.dingtalk_secret
    
    if merged_config.telegram_token:
        os.environ["TELEGRAM_BOT_TOKEN"] = merged_config.telegram_token
    if merged_config.telegram_chat_id:
        os.environ["TELEGRAM_CHAT_ID"] = merged_config.telegram_chat_id
    
    if merged_config.smtp_host:
        os.environ["SMTP_HOST"] = merged_config.smtp_host
    if merged_config.smtp_user:
        os.environ["SMTP_USER"] = merged_config.smtp_user
    if merged_config.smtp_password:
        os.environ["SMTP_PASSWORD"] = merged_config.smtp_password
    
    if merged_config.serverchan_key:
        os.environ["SERVERCHAN_KEY"] = merged_config.serverchan_key
    
    if merged_config.feishu_webhook:
        os.environ["FEISHU_WEBHOOK_URL"] = merged_config.feishu_webhook
    if merged_config.feishu_secret:
        os.environ["FEISHU_SECRET"] = merged_config.feishu_secret
    
    # 重新加载 notifier 实例配置
    from app.services.notifier import notifier
    notifier.reload()
    
    return {"success": True, "message": "配置已保存"}


class TestNotificationRequest(BaseModel):
    """测试通知请求，支持临时传入webhook等参数"""
    channel: str = "wecom"
    # 各渠道临时参数（优先级高于已保存的配置）
    wecom_webhook: Optional[str] = None
    dingtalk_webhook: Optional[str] = None
    dingtalk_secret: Optional[str] = None
    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    email_from: Optional[str] = None
    email_to: Optional[str] = None
    serverchan_key: Optional[str] = None
    feishu_webhook: Optional[str] = None
    feishu_secret: Optional[str] = None


def _is_masked(value: str) -> bool:
    """检查值是否是脱敏占位符"""
    if not value:
        return False
    masked_patterns = ["******", "..."]
    return any(p in value for p in masked_patterns)


@router.post("/test")
async def test_notification(req: TestNotificationRequest = TestNotificationRequest()):
    """
    测试通知渠道
    
    支持两种方式：
    1. 仅传 channel — 使用已保存的配置
    2. 传 channel + 临时参数 — 使用临时参数测试（不保存）
    
    Args:
        req: 测试请求，channel 必填，其他参数可选
    """
    from app.services.notifier import Notifier
    
    channel = req.channel
    test_message = f"🔔 测试通知\n\n这是一条测试消息，发送时间：{__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    # 创建临时 notifier 实例，临时参数覆盖已保存配置
    temp_notifier = Notifier()
    
    # 用请求中的非脱敏参数覆盖
    if req.wecom_webhook and not _is_masked(req.wecom_webhook):
        temp_notifier.wecom_webhook = req.wecom_webhook
    if req.dingtalk_webhook and not _is_masked(req.dingtalk_webhook):
        temp_notifier.dingtalk_webhook = req.dingtalk_webhook
    if req.dingtalk_secret and not _is_masked(req.dingtalk_secret):
        temp_notifier.dingtalk_secret = req.dingtalk_secret
    if req.telegram_token and not _is_masked(req.telegram_token):
        temp_notifier.telegram_token = req.telegram_token
    if req.telegram_chat_id:
        temp_notifier.telegram_chat_id = req.telegram_chat_id
    if req.feishu_webhook and not _is_masked(req.feishu_webhook):
        temp_notifier.feishu_webhook = req.feishu_webhook
    if req.feishu_secret and not _is_masked(req.feishu_secret):
        temp_notifier.feishu_secret = req.feishu_secret
    if req.serverchan_key and not _is_masked(req.serverchan_key):
        temp_notifier.serverchan_key = req.serverchan_key
    if req.smtp_host:
        temp_notifier.smtp_host = req.smtp_host
    if req.smtp_port:
        temp_notifier.smtp_port = req.smtp_port
    if req.smtp_user:
        temp_notifier.smtp_user = req.smtp_user
    if req.smtp_password and not _is_masked(req.smtp_password):
        temp_notifier.smtp_password = req.smtp_password
    if req.email_from:
        temp_notifier.email_from = req.email_from
    if req.email_to:
        temp_notifier.email_to = req.email_to
    
    # 检查已保存配置中是否有脱敏值，提示用户重新输入
    config = load_config()
    
    results = {}
    
    if channel == "wecom":
        if not temp_notifier.wecom_webhook or _is_masked(temp_notifier.wecom_webhook):
            raise HTTPException(status_code=400, detail="未配置企业微信Webhook，请在通知配置中重新输入完整的Webhook地址")
        results = await temp_notifier.send_wecom(test_message)
    
    elif channel == "dingtalk":
        if not temp_notifier.dingtalk_webhook or _is_masked(temp_notifier.dingtalk_webhook):
            raise HTTPException(status_code=400, detail="未配置钉钉Webhook，请在通知配置中重新输入完整的Webhook地址")
        results = await temp_notifier.send_dingtalk(test_message)
    
    elif channel == "telegram":
        if not temp_notifier.telegram_token or not temp_notifier.telegram_chat_id:
            raise HTTPException(status_code=400, detail="未配置Telegram，请填写Bot Token和Chat ID")
        results = await temp_notifier.send_telegram(test_message)
    
    elif channel == "serverchan":
        if not temp_notifier.serverchan_key or _is_masked(temp_notifier.serverchan_key):
            raise HTTPException(status_code=400, detail="未配置Server酱，请重新输入SendKey")
        results = await temp_notifier.send_serverchan("测试通知", test_message)
    
    elif channel == "email":
        if not temp_notifier.smtp_host:
            raise HTTPException(status_code=400, detail="未配置邮件服务")
        if not req.email_to and not config.email_to:
            raise HTTPException(status_code=400, detail="未配置收件人邮箱")
        to_email = req.email_to or config.email_to
        results = temp_notifier.send_email(to_email, "测试通知", test_message)
    
    elif channel == "feishu":
        if not temp_notifier.feishu_webhook or _is_masked(temp_notifier.feishu_webhook):
            raise HTTPException(status_code=400, detail="未配置飞书Webhook，请在通知配置中重新输入完整的Webhook地址（当前保存的可能是脱敏值）")
        results = await temp_notifier.send_feishu(test_message)
    
    else:
        raise HTTPException(status_code=400, detail=f"未知渠道: {channel}")
    
    if results.get("success"):
        return {"success": True, "message": f"{channel} 测试消息发送成功"}
    else:
        return {"success": False, "message": f"发送失败: {results.get('error')}"}


@router.get("/channels")
def get_available_channels():
    """获取可用的通知渠道"""
    return {
        "channels": [
            {
                "id": "wecom",
                "name": "企业微信",
                "description": "企业微信机器人Webhook",
                "fields": ["wecom_webhook"],
                "docs": "https://developer.work.weixin.qq.com/document/path/91770"
            },
            {
                "id": "dingtalk",
                "name": "钉钉",
                "description": "钉钉机器人Webhook（支持加签）",
                "fields": ["dingtalk_webhook", "dingtalk_secret"],
                "docs": "https://open.dingtalk.com/document/robots/custom-robot-access"
            },
            {
                "id": "telegram",
                "name": "Telegram",
                "description": "Telegram Bot",
                "fields": ["telegram_token", "telegram_chat_id"],
                "docs": "https://core.telegram.org/bots"
            },
            {
                "id": "email",
                "name": "邮件",
                "description": "SMTP邮件发送",
                "fields": ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "email_from", "email_to"],
                "docs": ""
            },
            {
                "id": "serverchan",
                "name": "Server酱",
                "description": "微信推送服务",
                "fields": ["serverchan_key"],
                "docs": "https://sct.ftqq.com/"
            },
            {
                "id": "feishu",
                "name": "飞书",
                "description": "飞书机器人Webhook（支持加签）",
                "fields": ["feishu_webhook", "feishu_secret"],
                "docs": "https://open.feishu.cn/document/ukTMukTMukTM/ucTM5YjL3ETO24yNxkjN"
            }
        ]
    }


# ==================== P1-4: 智能通知 ====================

class SmartNotifyRequest(BaseModel):
    """智能通知请求"""
    title: str = Field(..., min_length=1, max_length=200, description="标题")
    message: str = Field(..., min_length=1, description="消息内容")
    severity: str = Field("medium", description="严重程度: low/medium/high/critical")
    category: Optional[str] = Field(None, description="分类: signal/alert/trade/system")
    related_type: Optional[str] = Field(None, description="关联类型")
    related_id: Optional[int] = Field(None, description="关联ID")
    stock_code: Optional[str] = Field(None, description="股票代码")
    dedupe_key: Optional[str] = Field(None, description="去重键")
    force_channels: Optional[List[str]] = Field(None, description="强制使用指定渠道")


class BatchNotifyRequest(BaseModel):
    """批量通知请求"""
    notifications: List[SmartNotifyRequest] = Field(..., min_length=1, description="通知列表")
    merge: bool = Field(True, description="是否合并相似通知")


@router.post(
    "/send",
    summary="发送智能通知",
    description="""
发送智能通知，自动：
- 根据严重程度选择渠道（severity_channels 配置）
- 检查静默时段（非紧急通知静默）
- 去重检测（相同 dedupe_key 会跳过）
- 频率限制（rate_limit_per_hour）
- 记录历史
    """,
)
def send_smart_notification(req: SmartNotifyRequest, db: Session = Depends(get_db)):
    from app.services.smart_notify import SmartNotifier
    notifier = SmartNotifier(db)
    result = notifier.send(
        title=req.title,
        message=req.message,
        severity=req.severity,
        category=req.category,
        related_type=req.related_type,
        related_id=req.related_id,
        stock_code=req.stock_code,
        dedupe_key=req.dedupe_key,
        force_channels=req.force_channels,
    )
    return result


@router.post(
    "/send-batch",
    summary="批量发送通知",
    description="批量发送通知，支持合并为一条汇总消息。",
)
def send_batch_notifications(req: BatchNotifyRequest, db: Session = Depends(get_db)):
    from app.services.smart_notify import SmartNotifier
    notifier = SmartNotifier(db)
    notifications = [n.model_dump() for n in req.notifications]
    result = notifier.send_batch(notifications, merge=req.merge)
    return result


@router.get(
    "/history",
    summary="获取通知历史",
)
def get_notification_history(
    severity: Optional[str] = Query(None, description="严重程度"),
    category: Optional[str] = Query(None, description="分类"),
    stock_code: Optional[str] = Query(None, description="股票代码"),
    success: Optional[bool] = Query(None, description="是否成功"),
    limit: int = Query(50, ge=1, le=200, description="返回数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    db: Session = Depends(get_db)
):
    from app.models.notification import NotificationLog
    query = db.query(NotificationLog)
    
    if severity:
        query = query.filter(NotificationLog.severity == severity)
    if category:
        query = query.filter(NotificationLog.category == category)
    if stock_code:
        query = query.filter(NotificationLog.stock_code == stock_code)
    if success is not None:
        query = query.filter(NotificationLog.success == success)
    
    total = query.count()
    logs = query.order_by(NotificationLog.created_at.desc()).offset(offset).limit(limit).all()
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "data": [log.to_dict() for log in logs],
    }


@router.get(
    "/stats",
    summary="通知统计",
)
def get_notification_stats(
    hours: int = Query(24, ge=1, le=168, description="统计时长（小时）"),
    db: Session = Depends(get_db)
):
    from app.models.notification import NotificationLog
    from sqlalchemy import func
    from datetime import datetime, timedelta
    
    since = datetime.now() - timedelta(hours=hours)
    
    # 总数
    total = db.query(NotificationLog).filter(
        NotificationLog.created_at >= since
    ).count()
    
    # 成功数
    success_count = db.query(NotificationLog).filter(
        and_(NotificationLog.created_at >= since, NotificationLog.success == True)
    ).count()
    
    # 按严重程度
    by_severity = dict(
        db.query(NotificationLog.severity, func.count(NotificationLog.id))
        .filter(NotificationLog.created_at >= since)
        .group_by(NotificationLog.severity)
        .all()
    )
    
    # 按分类
    by_category = dict(
        db.query(NotificationLog.category, func.count(NotificationLog.id))
        .filter(NotificationLog.created_at >= since)
        .group_by(NotificationLog.category)
        .all()
    )
    
    # 按小时分布
    hourly = dict(
        db.query(
            func.strftime("%Y-%m-%d %H:00", NotificationLog.created_at),
            func.count(NotificationLog.id)
        )
        .filter(NotificationLog.created_at >= since)
        .group_by(func.strftime("%Y-%m-%d %H:00", NotificationLog.created_at))
        .all()
    )
    
    return {
        "hours": hours,
        "total": total,
        "success": success_count,
        "failed": total - success_count,
        "success_rate": round(success_count / total * 100, 1) if total > 0 else 0,
        "by_severity": by_severity,
        "by_category": by_category,
        "hourly_distribution": hourly,
    }
