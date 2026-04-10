"""
通知服务 - 支持多渠道推送
"""
import os
import json
import httpx
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, List
from datetime import datetime
from pathlib import Path
import asyncio


class Notifier:
    """多渠道通知服务"""
    
    def __init__(self):
        self._load_config()
    
    def _load_config(self):
        """从环境变量和配置文件加载配置"""
        # 企业微信机器人
        self.wecom_webhook = os.getenv("WECOM_WEBHOOK_URL")
        
        # 钉钉机器人
        self.dingtalk_webhook = os.getenv("DINGTALK_WEBHOOK_URL")
        self.dingtalk_secret = os.getenv("DINGTALK_SECRET")
        
        # Telegram
        self.telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
        
        # 邮件配置
        self.smtp_host = os.getenv("SMTP_HOST")
        self.smtp_port = int(os.getenv("SMTP_PORT", "465"))
        self.smtp_user = os.getenv("SMTP_USER")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.email_from = os.getenv("EMAIL_FROM")
        
        # Server酱
        self.serverchan_key = os.getenv("SERVERCHAN_KEY")
        
        # 飞书
        self.feishu_webhook = os.getenv("FEISHU_WEBHOOK_URL")
        self.feishu_secret = os.getenv("FEISHU_SECRET")
        
        # 从配置文件补充（配置文件优先级低于环境变量，但如果环境变量没设置就用配置文件）
        try:
            config_path = Path(__file__).parent.parent.parent / "notification_config.json"
            if config_path.exists():
                with open(config_path, "r") as f:
                    data = json.load(f)
                
                # 只在环境变量未设置时使用配置文件
                if not self.wecom_webhook and data.get("wecom_webhook"):
                    self.wecom_webhook = data["wecom_webhook"]
                if not self.dingtalk_webhook and data.get("dingtalk_webhook"):
                    self.dingtalk_webhook = data["dingtalk_webhook"]
                if not self.dingtalk_secret and data.get("dingtalk_secret"):
                    self.dingtalk_secret = data["dingtalk_secret"]
                if not self.telegram_token and data.get("telegram_token"):
                    self.telegram_token = data["telegram_token"]
                if not self.telegram_chat_id and data.get("telegram_chat_id"):
                    self.telegram_chat_id = data["telegram_chat_id"]
                if not self.smtp_host and data.get("smtp_host"):
                    self.smtp_host = data["smtp_host"]
                if not self.smtp_user and data.get("smtp_user"):
                    self.smtp_user = data["smtp_user"]
                if not self.smtp_password and data.get("smtp_password"):
                    self.smtp_password = data["smtp_password"]
                if not self.email_from and data.get("email_from"):
                    self.email_from = data["email_from"]
                if not self.serverchan_key and data.get("serverchan_key"):
                    self.serverchan_key = data["serverchan_key"]
                if not self.feishu_webhook and data.get("feishu_webhook"):
                    self.feishu_webhook = data["feishu_webhook"]
                if not self.feishu_secret and data.get("feishu_secret"):
                    self.feishu_secret = data["feishu_secret"]
        except Exception as e:
            print(f"⚠️ 加载通知配置文件失败: {e}")
    
    def reload(self):
        """重新加载配置（配置更新后调用）"""
        self._load_config()
        print(f"✅ 通知配置已重新加载: feishu_webhook={'已设置' if self.feishu_webhook else '未设置'}")
    
    # ==================== 企业微信 ====================
    
    async def send_wecom(self, message: str) -> dict:
        """发送企业微信机器人消息"""
        if not self.wecom_webhook:
            return {"success": False, "error": "未配置企业微信Webhook"}
        
        payload = {
            "msgtype": "text",
            "text": {
                "content": message
            }
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.wecom_webhook,
                    json=payload,
                    timeout=10
                )
                result = response.json()
                return {
                    "success": result.get("errcode") == 0,
                    "response": result
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def send_wecom_markdown(self, content: str) -> dict:
        """发送企业微信Markdown消息"""
        if not self.wecom_webhook:
            return {"success": False, "error": "未配置企业微信Webhook"}
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.wecom_webhook,
                    json=payload,
                    timeout=10
                )
                result = response.json()
                return {
                    "success": result.get("errcode") == 0,
                    "response": result
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ==================== 钉钉 ====================
    
    async def _send_dingtalk_payload(self, payload: dict) -> dict:
        """发送钉钉消息的公共方法（签名 + 请求 + 响应判断）"""
        if not self.dingtalk_webhook:
            return {"success": False, "error": "未配置钉钉Webhook"}
        
        webhook_url = self._build_dingtalk_sign()
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(webhook_url, json=payload, timeout=10)
                result = response.json()
                return {
                    "success": result.get("errcode") == 0,
                    "response": result
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def send_dingtalk(self, message: str) -> dict:
        """发送钉钉机器人消息"""
        payload = {
            "msgtype": "text",
            "text": {
                "content": message
            }
        }
        return await self._send_dingtalk_payload(payload)
    
    async def send_dingtalk_markdown(self, title: str, text: str) -> dict:
        """发送钉钉Markdown消息"""
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": text
            }
        }
        return await self._send_dingtalk_payload(payload)
    
    # ==================== Telegram ====================
    
    async def send_telegram(self, message: str, parse_mode: str = "HTML") -> dict:
        """发送Telegram消息"""
        if not self.telegram_token or not self.telegram_chat_id:
            return {"success": False, "error": "未配置Telegram"}
        
        url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
        
        payload = {
            "chat_id": self.telegram_chat_id,
            "text": message,
            "parse_mode": parse_mode
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=10)
                result = response.json()
                return {
                    "success": result.get("ok", False),
                    "response": result
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ==================== 邮件 ====================
    
    def send_email(self, to: str, subject: str, content: str, html: bool = False) -> dict:
        """发送邮件"""
        if not all([self.smtp_host, self.smtp_user, self.smtp_password]):
            return {"success": False, "error": "未配置邮件服务"}
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.email_from or self.smtp_user
            msg['To'] = to
            msg['Subject'] = subject
            
            if html:
                msg.attach(MIMEText(content, 'html', 'utf-8'))
            else:
                msg.attach(MIMEText(content, 'plain', 'utf-8'))
            
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port) as server:
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ==================== Server酱 ====================
    
    async def send_serverchan(self, title: str, content: str) -> dict:
        """发送Server酱消息（微信推送）"""
        if not self.serverchan_key:
            return {"success": False, "error": "未配置Server酱"}
        
        url = f"https://sctapi.ftqq.com/{self.serverchan_key}.send"
        
        payload = {
            "title": title,
            "desp": content
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=10)
                result = response.json()
                return {
                    "success": result.get("code") == 0,
                    "response": result
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ==================== 飞书 ====================
    
    def _build_feishu_sign(self) -> tuple:
        """
        构建飞书签名（提取公共逻辑）
        
        Returns:
            (timestamp, sign) 元组
        """
        import time
        import hmac
        import hashlib
        import base64
        
        timestamp = str(int(time.time()))
        if self.feishu_secret:
            string_to_sign = f"{timestamp}\n{self.feishu_secret}"
            hmac_code = hmac.new(
                self.feishu_secret.encode(),
                string_to_sign.encode(),
                digestmod=hashlib.sha256
            ).digest()
            sign = base64.b64encode(hmac_code).decode()
        else:
            sign = ""
        return timestamp, sign
    
    def _build_dingtalk_sign(self) -> str:
        """
        构建钉钉签名URL（提取公共逻辑）
        
        Returns:
            带签名参数的完整 webhook URL
        """
        import time
        import hmac
        import hashlib
        import base64
        import urllib.parse
        
        if self.dingtalk_secret:
            timestamp = str(round(time.time() * 1000))
            string_to_sign = f"{timestamp}\n{self.dingtalk_secret}"
            hmac_code = hmac.new(
                self.dingtalk_secret.encode(),
                string_to_sign.encode(),
                digestmod=hashlib.sha256
            ).digest()
            sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
            return f"{self.dingtalk_webhook}&timestamp={timestamp}&sign={sign}"
        return self.dingtalk_webhook
    
    async def _send_feishu_payload(self, payload: dict) -> dict:
        """
        发送飞书消息的公共方法（签名 + 请求 + 响应判断）
        
        Args:
            payload: 消息体（不含签名字段）
            
        Returns:
            发送结果
        """
        if not self.feishu_webhook:
            return {"success": False, "error": "未配置飞书Webhook"}
        
        timestamp, sign = self._build_feishu_sign()
        
        if sign:
            payload["timestamp"] = timestamp
            payload["sign"] = sign
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.feishu_webhook,
                    json=payload,
                    timeout=10
                )
                result = response.json()
                # 飞书新版API返回 code=0 表示成功，旧版返回 StatusCode=0
                success = result.get("code") == 0 or result.get("StatusCode") == 0
                if not success:
                    return {
                        "success": False,
                        "error": result.get("msg", str(result)),
                        "response": result
                    }
                return {"success": True, "response": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def send_feishu(self, message: str) -> dict:
        """发送飞书机器人消息（文本类型）"""
        payload = {
            "msg_type": "text",
            "content": {
                "text": message
            }
        }
        return await self._send_feishu_payload(payload)
    
    async def send_feishu_post(self, title: str, content: str) -> dict:
        """发送飞书富文本消息"""
        payload = {
            "msg_type": "post",
            "content": {
                "post": {
                    "zh_cn": {
                        "title": title,
                        "content": [
                            [{"tag": "text", "text": content}]
                        ]
                    }
                }
            }
        }
        return await self._send_feishu_payload(payload)
    
    async def send_feishu_card(
        self,
        title: str,
        content: list,
        color: str = "blue"
    ) -> dict:
        """
        发送飞书卡片消息
        
        Args:
            title: 卡片标题
            content: 卡片内容，格式: [[{"tag": "text", "text": "xxx"}], ...]
            color: 卡片颜色 (blue, wathet, turquoise, green, yellow, orange, red, carmine, violet, purple, indigo, grey)
        """
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    },
                    "template": color
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": "\n".join([item.get("text", "") for row in content for item in row])
                        }
                    }
                ]
            }
        }
        return await self._send_feishu_payload(payload)
    
    # ==================== 统一发送 ====================
    
    async def send_all(self, message: str, title: str = "交易信号通知") -> dict:
        """发送到所有已配置的渠道"""
        results = {}
        
        # 企业微信
        if self.wecom_webhook:
            results["wecom"] = await self.send_wecom(message)
        
        # 钉钉
        if self.dingtalk_webhook:
            results["dingtalk"] = await self.send_dingtalk(message)
        
        # Telegram
        if self.telegram_token and self.telegram_chat_id:
            results["telegram"] = await self.send_telegram(message)
        
        # Server酱
        if self.serverchan_key:
            results["serverchan"] = await self.send_serverchan(title, message)
        
        # 飞书
        if self.feishu_webhook:
            results["feishu"] = await self.send_feishu(message)
        
        return results
    
    async def send_signal(
        self,
        stock_code: str,
        stock_name: str,
        signal_type: str,
        price: float,
        reason: str,
        strategy_name: str = "",
        channels: List[str] = None
    ) -> dict:
        """
        发送交易信号通知
        
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            signal_type: 信号类型 (buy/sell)
            price: 价格
            reason: 原因
            strategy_name: 策略名称
            channels: 发送渠道列表 ["wecom", "dingtalk", "telegram", "email", "serverchan"]
        """
        # 构建消息
        signal_emoji = "🟢" if signal_type == "buy" else "🔴"
        signal_text = "买入" if signal_type == "buy" else "卖出"
        
        message = f"""🔔 交易信号提醒

{signal_emoji} {signal_text}信号
股票：{stock_name} ({stock_code})
价格：{price}
策略：{strategy_name}
原因：{reason}
时间：{datetime.now().strftime("%Y-%m-%d %H:%M")}
"""
        
        title = f"{signal_emoji} {stock_name} {signal_text}信号"
        
        # Markdown格式
        markdown = f"""## {signal_emoji} {signal_text}信号

**股票**: {stock_name} (`{stock_code}`)
**价格**: ¥{price}
**策略**: {strategy_name}
**原因**: {reason}
**时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}
"""
        
        results = {}
        channels = channels or ["wecom", "dingtalk", "telegram"]
        
        if "wecom" in channels:
            results["wecom"] = await self.send_wecom_markdown(markdown)
        
        if "dingtalk" in channels:
            results["dingtalk"] = await self.send_dingtalk_markdown(title, markdown)
        
        if "telegram" in channels:
            results["telegram"] = await self.send_telegram(f"<b>{title}</b>\n\n{message}")
        
        if "serverchan" in channels:
            results["serverchan"] = await self.send_serverchan(title, message)
        
        if "feishu" in channels:
            # 构建卡片消息
            card_content = [
                [{"tag": "text", "text": f"**股票**: {stock_name} ({stock_code})"}],
                [{"tag": "text", "text": f"**价格**: ¥{price}"}],
                [{"tag": "text", "text": f"**策略**: {strategy_name}"}],
                [{"tag": "text", "text": f"**原因**: {reason}"}],
                [{"tag": "text", "text": f"**时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"}]
            ]
            card_color = "green" if signal_type == "buy" else "red"
            results["feishu"] = await self.send_feishu_card(title, card_content, card_color)
        
        return results
    
    async def send_backtest_result(
        self,
        stock_code: str,
        stock_name: str,
        strategy_name: str,
        total_return: float,
        sharpe_ratio: float,
        win_rate: float,
        max_drawdown: float,
        channels: List[str] = None
    ) -> dict:
        """发送回测结果通知"""
        
        return_emoji = "📈" if total_return > 0 else "📉"
        
        message = f"""📊 回测结果报告

{return_emoji} 股票：{stock_name} ({stock_code})
策略：{strategy_name}

总收益：{total_return}%
夏普比率：{sharpe_ratio}
胜率：{win_rate}%
最大回撤：{max_drawdown}%

时间：{datetime.now().strftime("%Y-%m-%d %H:%M")}
"""
        
        title = f"📊 {stock_name} 回测结果"
        
        results = {}
        channels = channels or ["wecom", "feishu", "telegram"]
        
        if "wecom" in channels:
            results["wecom"] = await self.send_wecom(message)
        
        if "feishu" in channels:
            # 构建卡片消息
            card_content = [
                [{"tag": "text", "text": f"**股票**: {stock_name} ({stock_code})"}],
                [{"tag": "text", "text": f"**策略**: {strategy_name}"}],
                [{"tag": "text", "text": f"**总收益**: {total_return}%"}],
                [{"tag": "text", "text": f"**夏普比率**: {sharpe_ratio}"}],
                [{"tag": "text", "text": f"**胜率**: {win_rate}%"}],
                [{"tag": "text", "text": f"**最大回撤**: {max_drawdown}%"}],
                [{"tag": "text", "text": f"**时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"}]
            ]
            card_color = "blue"
            results["feishu"] = await self.send_feishu_card(title, card_content, card_color)
        
        if "telegram" in channels:
            results["telegram"] = await self.send_telegram(message)
        
        return results


# 全局实例
notifier = Notifier()


# 兼容旧代码的函数
async def notify_signal(
    stock_code: str,
    stock_name: str,
    signal_type: str,
    price: float,
    reason: str,
    strategy_name: str = ""
):
    """发送信号通知（兼容函数）"""
    return await notifier.send_signal(
        stock_code, stock_name, signal_type, price, reason, strategy_name
    )


def send_message(message: str, title: str = "通知"):
    """发送消息（同步版本）"""
    return asyncio.run(notifier.send_all(message, title))
