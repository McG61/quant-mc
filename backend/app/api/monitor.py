"""
监控规则 API

支持规则的创建、检测和告警管理。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime
import json

from app.database import get_db
from app.models.monitor import MonitorRule, MonitorAlert
from app.models.portfolio import Portfolio
from app.services.monitor import MonitorEngine

router = APIRouter(prefix="/monitor", tags=["monitor"])


# ==================== Request Models ====================

class RuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="规则名称")
    description: Optional[str] = Field(None, description="规则描述")
    target_type: str = Field(..., description="监控类型: stock/portfolio/sector")
    target_codes: Optional[List[str]] = Field(None, description="监控代码列表")
    rule_type: str = Field(..., description="规则类型")
    condition: dict = Field(..., description="规则条件")
    severity: str = Field("medium", description="严重程度: low/medium/high/critical")
    action: str = Field("notify", description="触发行为: notify/signal/auto_trade")
    action_params: Optional[dict] = Field(None, description="行为参数")
    cooldown_minutes: int = Field(60, ge=0, description="冷却时间（分钟）")
    max_triggers_per_day: int = Field(3, ge=1, le=100, description="每日最大触发次数")
    portfolio_id: Optional[int] = Field(None, description="关联组合ID")


class RuleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    target_codes: Optional[List[str]] = None
    condition: Optional[dict] = None
    severity: Optional[str] = None
    action: Optional[str] = None
    action_params: Optional[dict] = None
    cooldown_minutes: Optional[int] = Field(None, ge=0)
    max_triggers_per_day: Optional[int] = Field(None, ge=1, le=100)
    enabled: Optional[bool] = None


# ==================== 规则 CRUD ====================

@router.post(
    "/rules",
    summary="创建监控规则",
    description="""
创建监控规则，支持的规则类型：
- price_above: 价格突破（条件: {"threshold": 100}）
- price_below: 价格跌破（条件: {"threshold": 50}）
- change_pct_above: 涨幅超限（条件: {"threshold": 0.05}）
- change_pct_below: 跌幅超限（条件: {"threshold": -0.05}）
- volume_surge: 成交量异动（条件: {"multiplier": 2, "period": 5}）
- stop_loss: 止损触发（需关联 portfolio_id）
- take_profit: 止盈触发（需关联 portfolio_id）
- money_flow_in: 资金大幅流入（条件: {"threshold": 10000000, "days": 1}）
- money_flow_out: 资金大幅流出（条件: {"threshold": -10000000, "days": 1}）
    """,
)
def create_rule(req: RuleCreate, db: Session = Depends(get_db)):
    if req.portfolio_id:
        portfolio = db.query(Portfolio).filter(Portfolio.id == req.portfolio_id).first()
        if not portfolio:
            raise HTTPException(status_code=404, detail="组合不存在")

    rule = MonitorRule(
        name=req.name,
        description=req.description,
        target_type=req.target_type,
        target_codes=json.dumps(req.target_codes, ensure_ascii=False) if req.target_codes else None,
        rule_type=req.rule_type,
        condition=json.dumps(req.condition, ensure_ascii=False),
        severity=req.severity,
        action=req.action,
        action_params=json.dumps(req.action_params, ensure_ascii=False) if req.action_params else None,
        cooldown_minutes=req.cooldown_minutes,
        max_triggers_per_day=req.max_triggers_per_day,
        portfolio_id=req.portfolio_id,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule.to_dict()


@router.get(
    "/rules",
    summary="获取规则列表",
)
def list_rules(
    enabled: Optional[bool] = Query(None, description="是否启用"),
    target_type: Optional[str] = Query(None, description="监控类型"),
    rule_type: Optional[str] = Query(None, description="规则类型"),
    portfolio_id: Optional[int] = Query(None, description="关联组合"),
    db: Session = Depends(get_db)
):
    query = db.query(MonitorRule)
    if enabled is not None:
        query = query.filter(MonitorRule.enabled == enabled)
    if target_type:
        query = query.filter(MonitorRule.target_type == target_type)
    if rule_type:
        query = query.filter(MonitorRule.rule_type == rule_type)
    if portfolio_id:
        query = query.filter(MonitorRule.portfolio_id == portfolio_id)

    rules = query.order_by(MonitorRule.created_at.desc()).all()
    return [r.to_dict() for r in rules]


@router.get(
    "/rules/{rule_id}",
    summary="获取规则详情",
)
def get_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.query(MonitorRule).filter(MonitorRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="规则不存在")
    return rule.to_dict()


@router.patch(
    "/rules/{rule_id}",
    summary="更新规则",
)
def update_rule(rule_id: int, req: RuleUpdate, db: Session = Depends(get_db)):
    rule = db.query(MonitorRule).filter(MonitorRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="规则不存在")

    updates = req.model_dump(exclude_none=True)
    if "target_codes" in updates:
        updates["target_codes"] = json.dumps(updates["target_codes"], ensure_ascii=False)
    if "condition" in updates:
        updates["condition"] = json.dumps(updates["condition"], ensure_ascii=False)
    if "action_params" in updates:
        updates["action_params"] = json.dumps(updates["action_params"], ensure_ascii=False)

    for key, value in updates.items():
        setattr(rule, key, value)
    rule.updated_at = datetime.now()
    db.commit()
    db.refresh(rule)
    return rule.to_dict()


@router.delete(
    "/rules/{rule_id}",
    summary="删除规则",
)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.query(MonitorRule).filter(MonitorRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="规则不存在")
    db.delete(rule)
    db.commit()
    return {"message": "删除成功", "rule_id": rule_id}


# ==================== 规则检测 ====================

@router.post(
    "/rules/{rule_id}/check",
    summary="检测单个规则",
    description="手动触发单个规则的检测。",
)
def check_rule(
    rule_id: int,
    target_codes: Optional[str] = Query(None, description="逗号分隔的股票代码"),
    db: Session = Depends(get_db)
):
    codes = [c.strip() for c in target_codes.split(",")] if target_codes else None
    alerts = MonitorEngine.check_rule(db, rule_id, codes)
    return {
        "rule_id": rule_id,
        "triggered_count": len(alerts),
        "alerts": alerts,
    }


@router.post(
    "/check-all",
    summary="检测所有规则",
    description="手动触发所有启用规则的检测。",
)
def check_all_rules(
    target_codes: Optional[str] = Query(None, description="逗号分隔的股票代码"),
    db: Session = Depends(get_db)
):
    codes = [c.strip() for c in target_codes.split(",")] if target_codes else None
    alerts = MonitorEngine.check_all_rules(db, codes)
    return {
        "triggered_count": len(alerts),
        "alerts": alerts,
    }


@router.post(
    "/reset-daily",
    summary="重置每日计数",
    description="重置所有规则的每日触发计数（通常由定时任务调用）。",
)
def reset_daily_counters(db: Session = Depends(get_db)):
    return MonitorEngine.reset_daily_counters(db)


# ==================== 告警管理 ====================

@router.get(
    "/alerts",
    summary="获取告警列表",
)
def list_alerts(
    status: Optional[str] = Query(None, description="状态: pending/acknowledged/resolved/ignored"),
    severity: Optional[str] = Query(None, description="严重程度"),
    rule_id: Optional[int] = Query(None, description="规则ID"),
    stock_code: Optional[str] = Query(None, description="股票代码"),
    limit: int = Query(50, ge=1, le=200, description="返回数量"),
    db: Session = Depends(get_db)
):
    query = db.query(MonitorAlert)
    if status:
        query = query.filter(MonitorAlert.status == status)
    if severity:
        query = query.filter(MonitorAlert.severity == severity)
    if rule_id:
        query = query.filter(MonitorAlert.rule_id == rule_id)
    if stock_code:
        query = query.filter(MonitorAlert.stock_code == stock_code)

    alerts = query.order_by(MonitorAlert.created_at.desc()).limit(limit).all()
    return [a.to_dict() for a in alerts]


@router.get(
    "/alerts/{alert_id}",
    summary="获取告警详情",
)
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(MonitorAlert).filter(MonitorAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="告警不存在")
    return alert.to_dict()


@router.patch(
    "/alerts/{alert_id}",
    summary="更新告警状态",
)
def update_alert(
    alert_id: int,
    status: str = Query(..., description="新状态"),
    db: Session = Depends(get_db)
):
    alert = db.query(MonitorAlert).filter(MonitorAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="告警不存在")

    if status not in ("pending", "acknowledged", "resolved", "ignored"):
        raise HTTPException(status_code=400, detail="无效状态")

    alert.status = status
    if status == "resolved":
        alert.resolved_at = datetime.now()
    db.commit()
    return alert.to_dict()


@router.post(
    "/alerts/{alert_id}/acknowledge",
    summary="确认告警",
)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(MonitorAlert).filter(MonitorAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="告警不存在")
    alert.status = "acknowledged"
    db.commit()
    return {"message": "已确认", "alert_id": alert_id}


@router.post(
    "/alerts/{alert_id}/resolve",
    summary="解决告警",
)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(MonitorAlert).filter(MonitorAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="告警不存在")
    alert.status = "resolved"
    alert.resolved_at = datetime.now()
    db.commit()
    return {"message": "已解决", "alert_id": alert_id}


# ==================== 统计 ====================

@router.get(
    "/stats",
    summary="监控统计",
)
def monitor_stats(db: Session = Depends(get_db)):
    from sqlalchemy import func

    # 规则统计
    total_rules = db.query(MonitorRule).count()
    enabled_rules = db.query(MonitorRule).filter(MonitorRule.enabled == True).count()

    # 告警统计
    total_alerts = db.query(MonitorAlert).count()
    pending_alerts = db.query(MonitorAlert).filter(MonitorAlert.status == "pending").count()
    acknowledged = db.query(MonitorAlert).filter(MonitorAlert.status == "acknowledged").count()
    resolved = db.query(MonitorAlert).filter(MonitorAlert.status == "resolved").count()

    # 按严重程度
    by_severity = dict(
        db.query(MonitorAlert.severity, func.count(MonitorAlert.id))
        .filter(MonitorAlert.status == "pending")
        .group_by(MonitorAlert.severity)
        .all()
    )

    # 按类型
    by_type = dict(
        db.query(MonitorAlert.alert_type, func.count(MonitorAlert.id))
        .filter(MonitorAlert.status == "pending")
        .group_by(MonitorAlert.alert_type)
        .all()
    )

    return {
        "rules": {
            "total": total_rules,
            "enabled": enabled_rules,
            "disabled": total_rules - enabled_rules,
        },
        "alerts": {
            "total": total_alerts,
            "pending": pending_alerts,
            "acknowledged": acknowledged,
            "resolved": resolved,
            "by_severity": by_severity,
            "by_type": by_type,
        },
    }
