"""
监控规则检测引擎

核心逻辑：
1. 加载所有启用的规则
2. 根据规则类型获取对应数据
3. 检测是否触发条件
4. 生成告警并执行动作
"""
import json
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.monitor import MonitorRule, MonitorAlert
from app.models.portfolio import Portfolio, Position
from app.models.stock import Stock
from app.models.signal import Signal
from app.services.enhanced_fetcher import EnhancedDataFetcher


class MonitorEngine:
    """监控检测引擎"""

    @staticmethod
    def check_rule(rule: MonitorRule, db: Session) -> List[MonitorAlert]:
        """检测单条规则，返回触发的告警列表"""
        if not rule.enabled:
            return []

        # 冷却检查
        if not MonitorEngine._check_cooldown(rule):
            return []

        # 日触发次数检查
        if not MonitorEngine._check_daily_limit(rule):
            return []

        # 获取监控目标
        target_codes = MonitorEngine._get_target_codes(rule, db)
        if not target_codes:
            return []

        alerts = []
        for code in target_codes:
            triggered = MonitorEngine._detect(rule, code, db)
            if triggered:
                alert = MonitorEngine._create_alert(rule, code, triggered, db)
                if alert:
                    alerts.append(alert)

        return alerts

    @staticmethod
    def run_all(db: Session) -> Dict:
        """运行所有启用的规则，返回汇总"""
        rules = db.query(MonitorRule).filter(MonitorRule.enabled == True).all()
        total_alerts = []
        errors = []

        for rule in rules:
            try:
                alerts = MonitorEngine.check_rule(rule, db)
                total_alerts.extend(alerts)
            except Exception as e:
                errors.append({"rule_id": rule.id, "rule_name": rule.name, "error": str(e)})

        return {
            "rules_checked": len(rules),
            "alerts_triggered": len(total_alerts),
            "alerts": [a.to_dict() for a in total_alerts],
            "errors": errors,
        }

    @staticmethod
    def run_for_stock(stock_code: str, db: Session) -> List[MonitorAlert]:
        """检测某只股票相关的所有规则"""
        rules = db.query(MonitorRule).filter(MonitorRule.enabled == True).all()
        alerts = []

        for rule in rules:
            # 检查规则是否覆盖该股票
            target_codes = MonitorEngine._get_target_codes(rule, db)
            if stock_code not in target_codes:
                continue
            if not MonitorEngine._check_cooldown(rule):
                continue
            if not MonitorEngine._check_daily_limit(rule):
                continue

            triggered = MonitorEngine._detect(rule, stock_code, db)
            if triggered:
                alert = MonitorEngine._create_alert(rule, stock_code, triggered, db)
                if alert:
                    alerts.append(alert)

        return alerts

    # ==================== 检测逻辑 ====================

    @staticmethod
    def _detect(rule: MonitorRule, stock_code: str, db: Session) -> Optional[Dict]:
        """根据规则类型检测是否触发"""
        condition = json.loads(rule.condition) if rule.condition else {}
        detector = {
            "price_above": MonitorEngine._detect_price_above,
            "price_below": MonitorEngine._detect_price_below,
            "change_pct_above": MonitorEngine._detect_change_pct_above,
            "change_pct_below": MonitorEngine._detect_change_pct_below,
            "volume_surge": MonitorEngine._detect_volume_surge,
            "ma_cross": MonitorEngine._detect_ma_cross,
            "stop_loss": MonitorEngine._detect_stop_loss,
            "take_profit": MonitorEngine._detect_take_profit,
            "money_flow_in": MonitorEngine._detect_money_flow_in,
            "money_flow_out": MonitorEngine._detect_money_flow_out,
        }.get(rule.rule_type)

        if not detector:
            return None

        return detector(rule, stock_code, condition, db)

    @staticmethod
    def _detect_price_above(rule, stock_code, condition, db) -> Optional[Dict]:
        """价格突破"""
        threshold = condition.get("threshold")
        if not threshold:
            return None
        quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
        if not quote or not quote.get("price"):
            return None
        price = quote["price"]
        if price >= threshold:
            return {
                "message": f"🔥 {stock_code} 价格突破 {threshold}，当前价 {price}",
                "trigger_data": {"price": price, "threshold": threshold},
            }
        return None

    @staticmethod
    def _detect_price_below(rule, stock_code, condition, db) -> Optional[Dict]:
        """价格跌破"""
        threshold = condition.get("threshold")
        if not threshold:
            return None
        quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
        if not quote or not quote.get("price"):
            return None
        price = quote["price"]
        if price <= threshold:
            return {
                "message": f"⚠️ {stock_code} 价格跌破 {threshold}，当前价 {price}",
                "trigger_data": {"price": price, "threshold": threshold},
            }
        return None

    @staticmethod
    def _detect_change_pct_above(rule, stock_code, condition, db) -> Optional[Dict]:
        """涨幅超限"""
        threshold = condition.get("threshold", 0.05)
        quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
        if not quote or quote.get("change_pct") is None:
            return None
        change_pct = quote["change_pct"]
        if change_pct >= threshold * 100:
            return {
                "message": f"🚀 {stock_code} 涨幅 {change_pct:.2f}% 超过阈值 {threshold*100:.1f}%",
                "trigger_data": {"change_pct": change_pct, "threshold": threshold * 100},
            }
        return None

    @staticmethod
    def _detect_change_pct_below(rule, stock_code, condition, db) -> Optional[Dict]:
        """跌幅超限"""
        threshold = condition.get("threshold", -0.05)
        quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
        if not quote or quote.get("change_pct") is None:
            return None
        change_pct = quote["change_pct"]
        if change_pct <= threshold * 100:
            return {
                "message": f"📉 {stock_code} 跌幅 {change_pct:.2f}% 超过阈值 {threshold*100:.1f}%",
                "trigger_data": {"change_pct": change_pct, "threshold": threshold * 100},
            }
        return None

    @staticmethod
    def _detect_volume_surge(rule, stock_code, condition, db) -> Optional[Dict]:
        """成交量异动"""
        multiplier = condition.get("multiplier", 2.0)  # 默认2倍
        from app.models.kline import DailyKline
        klines = db.query(DailyKline).filter(
            DailyKline.stock_code == stock_code
        ).order_by(DailyKline.trade_date.desc()).limit(20).all()

        if len(klines) < 2:
            return None

        today_vol = klines[0].volume
        avg_vol = sum(k.volume for k in klines[1:]) / len(klines[1:])

        if avg_vol > 0 and today_vol >= avg_vol * multiplier:
            return {
                "message": f"📊 {stock_code} 成交量异动！今日 {today_vol:.0f}，均量 {avg_vol:.0f}，{today_vol/avg_vol:.1f}倍",
                "trigger_data": {"today_vol": today_vol, "avg_vol": avg_vol, "ratio": round(today_vol / avg_vol, 2)},
            }
        return None

    @staticmethod
    def _detect_ma_cross(rule, stock_code, condition, db) -> Optional[Dict]:
        """均线交叉"""
        short_period = condition.get("short_period", 5)
        long_period = condition.get("long_period", 20)
        from app.models.kline import DailyKline
        klines = db.query(DailyKline).filter(
            DailyKline.stock_code == stock_code
        ).order_by(DailyKline.trade_date.desc()).limit(long_period + 5).all()

        if len(klines) < long_period + 2:
            return None

        # 反转为时间正序
        klines = list(reversed(klines))

        closes = [k.close for k in klines]
        # 计算均线
        short_ma_today = sum(closes[-short_period:]) / short_period
        long_ma_today = sum(closes[-long_period:]) / long_period
        short_ma_yest = sum(closes[-short_period-1:-1]) / short_period
        long_ma_yest = sum(closes[-long_period-1:-1]) / long_period

        # 金叉：短期均线从下方穿越长期均线
        if short_ma_yest <= long_ma_yest and short_ma_today > long_ma_today:
            return {
                "message": f"✨ {stock_code} MA{short_period}上穿MA{long_period}形成金叉！短MA={short_ma_today:.2f} 长MA={long_ma_today:.2f}",
                "trigger_data": {"type": "golden_cross", "short_ma": round(short_ma_today, 2), "long_ma": round(long_ma_today, 2)},
            }
        # 死叉
        if short_ma_yest >= long_ma_yest and short_ma_today < long_ma_today:
            return {
                "message": f"💀 {stock_code} MA{short_period}下穿MA{long_period}形成死叉！短MA={short_ma_today:.2f} 长MA={long_ma_today:.2f}",
                "trigger_data": {"type": "death_cross", "short_ma": round(short_ma_today, 2), "long_ma": round(long_ma_today, 2)},
            }
        return None

    @staticmethod
    def _detect_stop_loss(rule, stock_code, condition, db) -> Optional[Dict]:
        """止损触发（基于持仓）"""
        if not rule.portfolio_id:
            return None
        positions = db.query(Position).filter(
            and_(Position.portfolio_id == rule.portfolio_id,
                 Position.stock_code == stock_code,
                 Position.status == "open")
        ).all()

        alerts = []
        for pos in positions:
            if pos.stop_loss_price and pos.current_price <= pos.stop_loss_price:
                return {
                    "message": f"🛑 {stock_code} 触发止损！当前价 {pos.current_price} ≤ 止损价 {pos.stop_loss_price}，亏损 {pos.pnl_pct*100:.1f}%",
                    "trigger_data": {
                        "position_id": pos.id,
                        "current_price": pos.current_price,
                        "stop_loss_price": pos.stop_loss_price,
                        "pnl_pct": round(pos.pnl_pct * 100, 2),
                        "unrealized_pnl": round(pos.unrealized_pnl, 2),
                    },
                }
        return None

    @staticmethod
    def _detect_take_profit(rule, stock_code, condition, db) -> Optional[Dict]:
        """止盈触发（基于持仓）"""
        if not rule.portfolio_id:
            return None
        positions = db.query(Position).filter(
            and_(Position.portfolio_id == rule.portfolio_id,
                 Position.stock_code == stock_code,
                 Position.status == "open")
        ).all()

        for pos in positions:
            if pos.take_profit_price and pos.current_price >= pos.take_profit_price:
                return {
                    "message": f"🎯 {stock_code} 达到止盈价！当前价 {pos.current_price} ≥ 止盈价 {pos.take_profit_price}，盈利 {pos.pnl_pct*100:.1f}%",
                    "trigger_data": {
                        "position_id": pos.id,
                        "current_price": pos.current_price,
                        "take_profit_price": pos.take_profit_price,
                        "pnl_pct": round(pos.pnl_pct * 100, 2),
                        "unrealized_pnl": round(pos.unrealized_pnl, 2),
                    },
                }
        return None

    @staticmethod
    def _detect_money_flow_in(rule, stock_code, condition, db) -> Optional[Dict]:
        """资金大幅流入"""
        threshold = condition.get("threshold", 50_000_000)  # 默认5000万
        from app.models.enhanced import MoneyFlow
        mf = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == stock_code
        ).order_by(MoneyFlow.trade_date.desc()).first()

        if not mf:
            return None
        # 用主力净流入
        net_inflow = getattr(mf, "net_mf_amount", 0) or 0
        if net_inflow >= threshold:
            return {
                "message": f"💰 {stock_code} 主力资金净流入 {net_inflow/10000:.0f}万，超过阈值 {threshold/10000:.0f}万",
                "trigger_data": {"net_inflow": net_inflow, "threshold": threshold},
            }
        return None

    @staticmethod
    def _detect_money_flow_out(rule, stock_code, condition, db) -> Optional[Dict]:
        """资金大幅流出"""
        threshold = condition.get("threshold", -50_000_000)  # 默认-5000万
        from app.models.enhanced import MoneyFlow
        mf = db.query(MoneyFlow).filter(
            MoneyFlow.stock_code == stock_code
        ).order_by(MoneyFlow.trade_date.desc()).first()

        if not mf:
            return None
        net_inflow = getattr(mf, "net_mf_amount", 0) or 0
        if net_inflow <= threshold:
            return {
                "message": f"💸 {stock_code} 主力资金净流出 {abs(net_inflow)/10000:.0f}万，超过阈值 {abs(threshold)/10000:.0f}万",
                "trigger_data": {"net_inflow": net_inflow, "threshold": threshold},
            }
        return None

    # ==================== 辅助方法 ====================

    @staticmethod
    def _check_cooldown(rule: MonitorRule) -> bool:
        """检查冷却时间"""
        if not rule.last_triggered_at:
            return True
        elapsed = (datetime.now() - rule.last_triggered_at).total_seconds() / 60
        return elapsed >= rule.cooldown_minutes

    @staticmethod
    def _check_daily_limit(rule: MonitorRule) -> bool:
        """检查日触发次数"""
        if rule.max_triggers_per_day <= 0:
            return True
        return rule.trigger_count_today < rule.max_triggers_per_day

    @staticmethod
    def _get_target_codes(rule: MonitorRule, db: Session) -> List[str]:
        """获取规则监控的股票代码列表"""
        if rule.target_codes:
            return json.loads(rule.target_codes)

        if rule.target_type == "stock":
            # 全部活跃股票
            stocks = db.query(Stock).filter(Stock.status == "active").all()
            return [s.code for s in stocks]
        elif rule.target_type == "portfolio" and rule.portfolio_id:
            # 组合持仓
            positions = db.query(Position).filter(
                and_(Position.portfolio_id == rule.portfolio_id, Position.status == "open")
            ).all()
            return list(set(p.stock_code for p in positions))

        return []

    @staticmethod
    def _create_alert(rule: MonitorRule, stock_code: str, triggered: Dict, db: Session) -> Optional[MonitorAlert]:
        """创建告警记录并执行动作"""
        stock = db.query(Stock).filter(Stock.code == stock_code).first()
        stock_name = stock.name if stock else stock_code

        alert = MonitorAlert(
            rule_id=rule.id,
            stock_code=stock_code,
            stock_name=stock_name,
            alert_type=rule.rule_type,
            severity=rule.severity,
            message=triggered["message"],
            trigger_data=json.dumps(triggered.get("trigger_data", {}), ensure_ascii=False),
            status="pending",
        )
        db.add(alert)

        # 更新规则触发信息
        rule.last_triggered_at = datetime.now()
        rule.trigger_count_today += 1
        rule.total_trigger_count += 1

        # 执行动作
        action_result = MonitorEngine._execute_action(rule, alert, stock_code, db)
        if action_result:
            alert.action_taken = rule.action
            alert.action_result = json.dumps(action_result, ensure_ascii=False)
            if rule.action == "signal":
                alert.status = "acknowledged"

        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def _execute_action(rule: MonitorRule, alert: MonitorAlert, stock_code: str, db: Session) -> Optional[Dict]:
        """执行规则动作"""
        if rule.action == "notify":
            return {"action": "notify", "message": "已发送通知"}

        elif rule.action == "signal":
            # 生成交易信号
            action_params = json.loads(rule.action_params) if rule.action_params else {}
            direction = "buy" if rule.rule_type in (
                "price_above", "change_pct_above", "ma_cross", "money_flow_in", "take_profit"
            ) else "sell"

            # 从触发数据推断建议操作和信心分
            severity_confidence = {"low": 40, "medium": 60, "high": 80, "critical": 95}
            confidence = severity_confidence.get(rule.severity, 60)

            signal = Signal(
                stock_code=stock_code,
                signal_type=direction,
                direction=direction,
                price=0,  # 由实时行情填充
                strength=confidence / 100.0,
                reason=alert.message,
                details=alert.trigger_data,
                status="pending",
                suggested_action="strong_buy" if confidence >= 80 else "buy" if direction == "buy" else "strong_sell" if confidence >= 80 else "sell",
                confidence=confidence,
                position_advice=action_params.get("quantity_pct", 0.1),
            )
            db.add(signal)
            db.flush()  # 获取 signal.id

            return {"action": "signal", "signal_id": signal.id, "direction": direction}

        elif rule.action == "auto_trade":
            # 自动交易（记录意图，需确认）
            action_params = json.loads(rule.action_params) if rule.action_params else {}
            return {
                "action": "auto_trade",
                "portfolio_id": action_params.get("portfolio_id"),
                "stock_code": stock_code,
                "direction": "buy" if rule.rule_type in ("price_above", "change_pct_above", "ma_cross", "money_flow_in") else "sell",
                "note": "需确认执行",
            }

        return None

    @staticmethod
    def reset_daily_counters(db: Session):
        """重置每日触发计数（定时任务调用）"""
        db.query(MonitorRule).update({MonitorRule.trigger_count_today: 0})
        db.commit()
        return {"reset": True}
