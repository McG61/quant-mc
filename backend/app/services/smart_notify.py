"""
智能通知服务

支持：
- 通知分级（根据严重程度选择渠道）
- 静默时段
- 去重和合并
- 频率限制
- 历史记录
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_
import json
import hashlib

from app.models.notification import NotificationLog
from app.api.notifications import load_config


class SmartNotifier:
    """智能通知发送器"""

    def __init__(self, db: Session = None):
        self.db = db
        self.config = load_config()

    def send(
        self,
        title: str,
        message: str,
        severity: str = "medium",
        category: str = None,
        related_type: str = None,
        related_id: int = None,
        stock_code: str = None,
        dedupe_key: str = None,
        force_channels: List[str] = None,
    ) -> Dict:
        """
        智能发送通知
        
        Args:
            title: 标题
            message: 消息内容
            severity: 严重程度 low/medium/high/critical
            category: 分类 signal/alert/trade/system
            related_type: 关联类型
            related_id: 关联ID
            stock_code: 股票代码
            dedupe_key: 去重键（相同键的通知会合并/跳过）
            force_channels: 强制使用指定渠道
        
        Returns:
            发送结果
        """
        # 1. 检查静默时段
        if self._is_quiet_hours():
            # 静默时段只发送紧急通知
            if severity != "critical":
                return self._log_and_return(
                    title, message, severity, category, related_type, related_id,
                    stock_code, [], False, "静默时段，非紧急通知已跳过", dedupe_key
                )

        # 2. 检查去重
        if dedupe_key and self.db:
            if self._is_duplicate(dedupe_key):
                return self._log_and_return(
                    title, message, severity, category, related_type, related_id,
                    stock_code, [], False, "重复通知已去重", dedupe_key
                )

        # 3. 检查频率限制
        if self.db and self._is_rate_limited():
            return self._log_and_return(
                title, message, severity, category, related_type, related_id,
                stock_code, [], False, "已达到频率限制", dedupe_key
            )

        # 4. 确定发送渠道
        channels = force_channels or self._get_channels_for_severity(severity)

        # 5. 发送
        from app.services.notifier import Notifier
        notifier = Notifier()
        
        results = {}
        full_message = f"{title}\n\n{message}"
        
        for channel in channels:
            try:
                if channel == "wecom" and notifier.wecom_webhook:
                    result = await_sync(notifier.send_wecom(full_message))
                elif channel == "feishu" and notifier.feishu_webhook:
                    result = await_sync(notifier.send_feishu(full_message))
                elif channel == "dingtalk" and notifier.dingtalk_webhook:
                    result = await_sync(notifier.send_dingtalk(full_message))
                elif channel == "telegram" and notifier.telegram_token:
                    result = await_sync(notifier.send_telegram(full_message))
                elif channel == "serverchan" and notifier.serverchan_key:
                    result = await_sync(notifier.send_serverchan(title, message))
                elif channel == "email" and notifier.smtp_host:
                    to_email = self.config.email_to
                    if to_email:
                        result = notifier.send_email(to_email, title, full_message)
                    else:
                        result = {"success": False, "error": "未配置收件人"}
                else:
                    result = {"success": False, "error": f"渠道 {channel} 未配置"}
                
                results[channel] = result
            except Exception as e:
                results[channel] = {"success": False, "error": str(e)}

        # 6. 记录日志
        success = any(r.get("success") for r in results.values())
        error_msg = "; ".join(f"{k}: {v.get('error')}" for k, v in results.items() if not v.get("success"))
        
        return self._log_and_return(
            title, message, severity, category, related_type, related_id,
            stock_code, channels, success, error_msg if not success else None, dedupe_key
        )

    def _is_quiet_hours(self) -> bool:
        """检查是否在静默时段"""
        start = self.config.quiet_hours_start
        end = self.config.quiet_hours_end
        if start is None or end is None:
            return False
        
        hour = datetime.now().hour
        if start <= end:
            return start <= hour < end
        else:  # 跨天
            return hour >= start or hour < end

    def _is_duplicate(self, dedupe_key: str) -> bool:
        """检查是否重复"""
        from datetime import timezone
        
        window = self.config.dedupe_window_minutes
        # 使用 UTC 时间，避免时区问题
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        since = now_utc - timedelta(minutes=window)
        
        existing = self.db.query(NotificationLog).filter(
            and_(
                NotificationLog.dedupe_key == dedupe_key,
                NotificationLog.created_at >= since
            )
        ).first()
        
        return existing is not None

    def _is_rate_limited(self) -> bool:
        """检查是否超过频率限制"""
        from datetime import timezone
        
        limit = self.config.rate_limit_per_hour
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        since = now_utc - timedelta(hours=1)
        
        count = self.db.query(NotificationLog).filter(
            NotificationLog.created_at >= since
        ).count()
        
        return count >= limit

    def _get_channels_for_severity(self, severity: str) -> List[str]:
        """根据严重程度获取发送渠道"""
        severity_map = self.config.severity_channels or {}
        channels = severity_map.get(severity, severity_map.get("medium", ["feishu"]))
        return channels

    def _log_and_return(
        self, title, message, severity, category, related_type, related_id,
        stock_code, channels, success, error_message, dedupe_key
    ) -> Dict:
        """记录日志并返回结果"""
        if self.db:
            log = NotificationLog(
                title=title,
                message=message,
                severity=severity,
                category=category,
                related_type=related_type,
                related_id=related_id,
                stock_code=stock_code,
                channels=json.dumps(channels, ensure_ascii=False) if channels else None,
                success=success,
                error_message=error_message,
                dedupe_key=dedupe_key,
            )
            self.db.add(log)
            self.db.commit()
            log_id = log.id
        else:
            log_id = None

        result = {
            "success": success,
            "log_id": log_id,
            "channels": channels,
        }
        if error_message:
            result["error"] = error_message
        return result

    # ==================== 批量发送 ====================

    def send_batch(
        self,
        notifications: List[Dict],
        merge: bool = True,
    ) -> Dict:
        """
        批量发送通知（支持合并）
        
        Args:
            notifications: 通知列表，每项包含 title, message, severity 等
            merge: 是否合并相似通知
        
        Returns:
            发送结果
        """
        if not notifications:
            return {"success": True, "sent": 0, "message": "无通知"}

        if merge and len(notifications) > 1:
            # 合并通知
            return self._merge_and_send(notifications)
        else:
            # 逐条发送
            results = []
            for n in notifications:
                results.append(self.send(**n))
            
            success_count = sum(1 for r in results if r.get("success"))
            return {
                "success": success_count > 0,
                "sent": success_count,
                "total": len(notifications),
                "results": results,
            }

    def _merge_and_send(self, notifications: List[Dict]) -> Dict:
        """合并多条通知为一条"""
        # 按严重程度分组
        by_severity = {}
        for n in notifications:
            sev = n.get("severity", "medium")
            if sev not in by_severity:
                by_severity[sev] = []
            by_severity[sev].append(n)

        # 生成合并消息
        parts = []
        for sev in ["critical", "high", "medium", "low"]:
            if sev in by_severity:
                items = by_severity[sev]
                parts.append(f"【{sev.upper()}】{len(items)}条")
                for item in items[:self.config.max_merge_count]:
                    parts.append(f"• {item.get('title', '通知')}")
                if len(items) > self.config.max_merge_count:
                    parts.append(f"  ... 还有 {len(items) - self.config.max_merge_count} 条")

        title = f"📊 通知汇总（{len(notifications)}条）"
        message = "\n".join(parts)

        # 使用最高严重程度
        max_severity = "low"
        for sev in ["critical", "high", "medium", "low"]:
            if sev in by_severity:
                max_severity = sev
                break

        return self.send(
            title=title,
            message=message,
            severity=max_severity,
            category="batch",
        )


def await_sync(coro):
    """同步等待异步函数"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)
