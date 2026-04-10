"""
监控规则检测引擎

支持多种监控类型的实时检测：
- 价格突破/跌破
- 涨跌幅超限
- 成交量异动
- 均线交叉
- 止损止盈触发
- 资金流入/流出
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_
import json

from app.models.monitor import MonitorRule, MonitorAlert
from app.models.portfolio import Portfolio, Position
from app.models.stock import Stock
from app.models.signal import Signal
from app.services.enhanced_fetcher import EnhancedDataFetcher


class MonitorEngine:
    """监控规则检测引擎"""

    # ==================== 规则检测入口 ====================

    @staticmethod
    def check_all_rules(db: Session, target_codes: List[str] = None) -> List[Dict]:
        """
        检测所有启用的规则
        
        Args:
            db: 数据库会话
            target_codes: 可选，只检测指定股票
        
        Returns:
            触发的告警列表
        """
        rules = db.query(MonitorRule).filter(MonitorRule.enabled == True).all()
        if not rules:
            return []

        alerts = []
        for rule in rules:
            try:
                rule_alerts = MonitorEngine._check_single_rule(db, rule, target_codes)
                alerts.extend(rule_alerts)
            except Exception as e:
                print(f"Rule {rule.id} check error: {e}")
                continue

        return alerts

    @staticmethod
    def check_rule(db: Session, rule_id: int, target_codes: List[str] = None) -> List[Dict]:
        """检测指定规则"""
        rule = db.query(MonitorRule).filter(MonitorRule.id == rule_id).first()
        if not rule:
            return []
        if not rule.enabled:
            return []
        return MonitorEngine._check_single_rule(db, rule, target_codes)

    @staticmethod
    def _check_single_rule(db: Session, rule: MonitorRule, target_codes: List[str] = None) -> List[Dict]:
        """检测单个规则"""
        # 检查触发限制
        if not MonitorEngine._can_trigger(rule):
            return []

        # 确定监控目标
        codes = target_codes
        if not codes:
            if rule.target_codes:
                codes = json.loads(rule.target_codes)
            elif rule.target_type == "portfolio" and rule.portfolio_id:
                # 组合监控：获取组合内持仓
                positions = db.query(Position).filter(
                    and_(Position.portfolio_id == rule.portfolio_id, Position.status == "open")
                ).all()
                codes = [p.stock_code for p in positions]
            else:
                # 全部活跃股票
                stocks = db.query(Stock).filter(Stock.status == "active").limit(100).all()
                codes = [s.code for s in stocks]

        if not codes:
            return []

        # 根据规则类型检测
        alerts = []
        for code in codes:
            alert = MonitorEngine._check_stock(db, rule, code)
            if alert:
                alerts.append(alert)

        # 更新规则统计
        if alerts:
            rule.last_triggered_at = datetime.now()
            rule.trigger_count_today += len(alerts)
            rule.total_trigger_count += len(alerts)
            db.commit()

        return alerts

    @staticmethod
    def _can_trigger(rule: MonitorRule) -> bool:
        """检查规则是否可以触发"""
        # 每日次数限制
        if rule.trigger_count_today >= rule.max_triggers_per_day:
            return False

        # 冷却时间
        if rule.last_triggered_at:
            cooldown = timedelta(minutes=rule.cooldown_minutes)
            if datetime.now() - rule.last_triggered_at < cooldown:
                return False

        return True

    # ==================== 股票检测 ====================

    @staticmethod
    def _check_stock(db: Session, rule: MonitorRule, stock_code: str) -> Optional[Dict]:
        """检测单只股票"""
        # 获取实时行情
        quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
        if not quote:
            return None

        stock = db.query(Stock).filter(Stock.code == stock_code).first()
        stock_name = stock.name if stock else stock_code

        condition = json.loads(rule.condition) if rule.condition else {}
        triggered = False
        message = ""
        trigger_data = {}

        if rule.rule_type == "price_above":
            triggered, message, trigger_data = MonitorEngine._check_price_above(
                stock_code, quote, condition
            )
        elif rule.rule_type == "price_below":
            triggered, message, trigger_data = MonitorEngine._check_price_below(
                stock_code, quote, condition
            )
        elif rule.rule_type == "change_pct_above":
            triggered, message, trigger_data = MonitorEngine._check_change_pct_above(
                stock_code, quote, condition
            )
        elif rule.rule_type == "change_pct_below":
            triggered, message, trigger_data = MonitorEngine._check_change_pct_below(
                stock_code, quote, condition
            )
        elif rule.rule_type == "volume_surge":
            triggered, message, trigger_data = MonitorEngine._check_volume_surge(
                db, stock_code, quote, condition
            )
        elif rule.rule_type == "stop_loss":
            triggered, message, trigger_data = MonitorEngine._check_stop_loss(
                db, rule, stock_code, quote, condition
            )
        elif rule.rule_type == "take_profit":
            triggered, message, trigger_data = MonitorEngine._check_take_profit(
                db, rule, stock_code, quote, condition
            )
        elif rule.rule_type == "money_flow_in":
            triggered, message, trigger_data = MonitorEngine._check_money_flow_in(
                db, stock_code, condition
            )
        elif rule.rule_type == "money_flow_out":
            triggered, message, trigger_data = MonitorEngine._check_money_flow_out(
                db, stock_code, condition
            )

        if not triggered:
            return None

        # 创建告警记录
        alert = MonitorAlert(
            rule_id=rule.id,
            stock_code=stock_code,
            stock_name=stock_name,
            alert_type=rule.rule_type,
            severity=rule.severity,
            message=message,
            trigger_data=json.dumps(trigger_data, ensure_ascii=False),
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)

        # 执行动作
        action_result = MonitorEngine._execute_action(db, rule, alert, stock_code, quote)
        alert.action_result = json.dumps(action_result, ensure_ascii=False) if action_result else None
        db.commit()

        return alert.to_dict()

    # ==================== 规则类型检测 ====================

    @staticmethod
    def _check_price_above(code: str, quote: dict, condition: dict) -> tuple:
        """价格突破"""
        threshold = condition.get("threshold", 0)
        price = quote.get("price", 0)
        if price > 0 and price >= threshold:
            return True, f"{code} 价格突破 {threshold}，当前价 {price}", {"price": price, "threshold": threshold}
        return False, "", {}

    @staticmethod
    def _check_price_below(code: str, quote: dict, condition: dict) -> tuple:
        """价格跌破"""
        threshold = condition.get("threshold", 0)
        price = quote.get("price", 0)
        if price > 0 and price <= threshold:
            return True, f"{code} 价格跌破 {threshold}，当前价 {price}", {"price": price, "threshold": threshold}
        return False, "", {}

    @staticmethod
    def _check_change_pct_above(code: str, quote: dict, condition: dict) -> tuple:
        """涨幅超限"""
        threshold = condition.get("threshold", 0.05)  # 默认5%
        change_pct = quote.get("change_pct", 0)
        if change_pct >= threshold * 100:
            return True, f"{code} 涨幅 {change_pct:.2f}% 超过阈值 {threshold*100:.1f}%", {"change_pct": change_pct, "threshold": threshold}
        return False, "", {}

    @staticmethod
    def _check_change_pct_below(code: str, quote: dict, condition: dict) -> tuple:
        """跌幅超限"""
        threshold = condition.get("threshold", -0.05)  # 默认-5%
        change_pct = quote.get("change_pct", 0)
        if change_pct <= threshold * 100:
            return True, f"{code} 跌幅 {change_pct:.2f}% 超过阈值 {threshold*100:.1f}%", {"change_pct": change_pct, "threshold": threshold}
        return False, "", {}

    @staticmethod
    def _check_volume_surge(db: Session, code: str, quote: dict, condition: dict) -> tuple:
        """成交量异动"""
        from app.models.kline import DailyKline
        import pandas as pd

        multiplier = condition.get("multiplier", 2.0)  # 默认2倍
        period = condition.get("period", 5)  # 默认5日均量

        volume = quote.get("volume", 0)
        if volume <= 0:
            return False, "", {}

        # 获取历史成交量
        klines = db.query(DailyKline).filter(
            DailyKline.stock_code == code
        ).order_by(DailyKline.trade_date.desc()).limit(period + 1).all()

        if len(klines) < period:
            return False, "", {}

        # 计算均量（排除当天）
        avg_volume = pd.DataFrame([{"v": k.volume} for k in klines[1:]])["v"].mean()
        if avg_volume > 0 and volume >= avg_volume * multiplier:
            return True, f"{code} 成交量 {volume:.0f} 为 {period}日均量 {avg_volume:.0f} 的 {volume/avg_volume:.1f}倍", {
                "volume": volume, "avg_volume": round(avg_volume, 0), "ratio": round(volume / avg_volume, 2)
            }
        return False, "", {}

    @staticmethod
    def _check_stop_loss(db: Session, rule: MonitorRule, code: str, quote: dict, condition: dict) -> tuple:
        """止损触发"""
        if not rule.portfolio_id:
            return False, "", {}

        price = quote.get("price", 0)
        if price <= 0:
            return False, "", {}

        position = db.query(Position).filter(
            and_(Position.portfolio_id == rule.portfolio_id,
                 Position.stock_code == code,
                 Position.status == "open")
        ).first()

        if not position or not position.stop_loss_price:
            return False, "", {}

        if price <= position.stop_loss_price:
            loss_pct = (position.avg_cost - price) / position.avg_cost * 100
            return True, f"{code} 触及止损价 {position.stop_loss_price}，当前价 {price}，亏损 {loss_pct:.1f}%", {
                "avg_cost": position.avg_cost, "stop_loss_price": position.stop_loss_price,
                "current_price": price, "loss_pct": round(loss_pct, 2)
            }
        return False, "", {}

    @staticmethod
    def _check_take_profit(db: Session, rule: MonitorRule, code: str, quote: dict, condition: dict) -> tuple:
        """止盈触发"""
        if not rule.portfolio_id:
            return False, "", {}

        price = quote.get("price", 0)
        if price <= 0:
            return False, "", {}

        position = db.query(Position).filter(
            and_(Position.portfolio_id == rule.portfolio_id,
                 Position.stock_code == code,
                 Position.status == "open")
        ).first()

        if not position or not position.take_profit_price:
            return False, "", {}

        if price >= position.take_profit_price:
            profit_pct = (price - position.avg_cost) / position.avg_cost * 100
            return True, f"{code} 达到止盈价 {position.take_profit_price}，当前价 {price}，盈利 {profit_pct:.1f}%", {
                "avg_cost": position.avg_cost, "take_profit_price": position.take_profit_price,
                "current_price": price, "profit_pct": round(profit_pct, 2)
            }
        return False, "", {}

    @staticmethod
    def _check_money_flow_in(db: Session, code: str, condition: dict) -> tuple:
        """资金大幅流入"""
        from app.models.enhanced import MoneyFlow
        from datetime import date

        threshold = condition.get("threshold", 10000000)  # 默认1000万
        days = condition.get("days", 1)  # 最近N天

        flows = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == code
        ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()

        if not flows:
            return False, "", {}

        total_inflow = sum(f.main_net_inflow or 0 for f in flows)
        if total_inflow >= threshold:
            return True, f"{code} 最近{days}天主力净流入 {total_inflow/10000:.0f}万元", {
                "total_inflow": total_inflow, "days": days, "threshold": threshold
            }
        return False, "", {}

    @staticmethod
    def _check_money_flow_out(db: Session, code: str, condition: dict) -> tuple:
        """资金大幅流出"""
        from app.models.enhanced import MoneyFlow

        threshold = condition.get("threshold", -10000000)  # 默认-1000万
        days = condition.get("days", 1)

        flows = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == code
        ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()

        if not flows:
            return False, "", {}

        total_outflow = sum(f.main_net_inflow or 0 for f in flows)
        if total_outflow <= threshold:
            return True, f"{code} 最近{days}天主力净流出 {abs(total_outflow)/10000:.0f}万元", {
                "total_outflow": total_outflow, "days": days, "threshold": threshold
            }
        return False, "", {}

    # ==================== 动作执行 ====================

    @staticmethod
    def _execute_action(db: Session, rule: MonitorRule, alert: MonitorAlert,
                        stock_code: str, quote: dict) -> Optional[Dict]:
        """执行触发动作"""
        if rule.action == "notify":
            # 仅通知，已在 alert 中记录
            alert.action_taken = "notified"
            alert.status = "pending"
            return {"action": "notify", "status": "created"}

        elif rule.action == "signal":
            # 生成信号
            signal = Signal(
                stock_code=stock_code,
                signal_type="sell" if "stop_loss" in rule.rule_type or "below" in rule.rule_type else "buy",
                price=quote.get("price", 0),
                reason=alert.message,
                status="pending",
                suggested_action="strong_sell" if "stop_loss" in rule.rule_type else 
                               "strong_buy" if "take_profit" in rule.rule_type else "hold",
                confidence=90 if rule.severity in ("high", "critical") else 70,
            )
            db.add(signal)
            db.commit()
            db.refresh(signal)

            alert.action_taken = "signaled"
            alert.status = "acknowledged"
            return {"action": "signal", "signal_id": signal.id}

        elif rule.action == "auto_trade":
            # 自动交易（需要后续确认）
            alert.action_taken = "pending_auto_trade"
            alert.status = "pending"
            return {"action": "auto_trade", "status": "pending_confirmation"}

        return None

    # ==================== 统计重置 ====================

    @staticmethod
    def reset_daily_counters(db: Session):
        """重置每日触发计数（定时任务调用）"""
        db.query(MonitorRule).update({MonitorRule.trigger_count_today: 0})
        db.commit()
        return {"message": "Daily counters reset"}
