"""
信号→交易联动 API

将交易信号与投资组合打通，支持：
- 待执行信号列表（含仓位建议、信心分）
- 执行信号（一键买入/卖出）
- 忽略信号
- 批量操作
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime

from app.database import get_db
from app.models import Signal, Stock
from app.models.portfolio import Portfolio, Position, Trade
from app.services.portfolio import PortfolioService

router = APIRouter(prefix="/signal-actions", tags=["signal-actions"])


# ==================== Request Models ====================

class ExecuteSignalRequest(BaseModel):
    portfolio_id: int = Field(..., description="目标组合ID")
    quantity: Optional[int] = Field(None, description="交易数量，不填则按仓位建议自动计算")
    price: Optional[float] = Field(None, description="执行价格，不填则使用信号触发价")
    reason: Optional[str] = Field(None, description="执行原因（默认使用信号原因）")


class BatchExecuteRequest(BaseModel):
    signal_ids: List[int] = Field(..., min_length=1, description="信号ID列表")
    portfolio_id: int = Field(..., description="目标组合ID")


class BatchDismissRequest(BaseModel):
    signal_ids: List[int] = Field(..., min_length=1, description="信号ID列表")
    reason: Optional[str] = Field(None, description="忽略原因")


# ==================== Helper ====================

def _signal_to_dict(signal: Signal, db: Session) -> dict:
    """信号转字典，含股票名称和关联信息"""
    stock = db.query(Stock).filter(Stock.code == signal.stock_code).first()
    # 查找是否已有关联持仓
    related_position = None
    if signal.related_position_id:
        pos = db.query(Position).filter(Position.id == signal.related_position_id).first()
        if pos:
            related_position = {
                "id": pos.id,
                "quantity": pos.quantity,
                "avg_cost": pos.avg_cost,
                "current_price": pos.current_price,
                "unrealized_pnl": round(pos.unrealized_pnl, 2),
                "pnl_pct": round(pos.pnl_pct * 100, 2),
            }

    return {
        **signal.to_dict(),
        "stock_name": stock.name if stock else signal.stock_code,
        "related_position": related_position,
    }


def _calc_suggested_quantity(portfolio: Portfolio, signal: Signal, db: Session) -> int:
    """根据仓位建议计算建议买入数量"""
    if not signal.position_advice or signal.price <= 0:
        return 100  # 默认1手

    target_value = portfolio.total_value * signal.position_advice
    # 检查是否已有持仓
    existing = db.query(Position).filter(
        and_(Position.portfolio_id == portfolio.id,
             Position.stock_code == signal.stock_code,
             Position.status == "open")
    ).first()
    existing_value = existing.market_value if existing else 0

    # 还需要买多少
    remain_value = target_value - existing_value
    if remain_value <= 0:
        return 0

    quantity = int(remain_value / signal.price / 100) * 100  # 向下取整到100的整数倍
    return max(quantity, 100)


# ==================== 待执行信号 ====================

@router.get(
    "/pending",
    summary="获取待执行信号",
    description="""
获取所有待执行信号，含：
- 信号详情（方向、强度、信心分、建议仓位）
- 关联持仓信息
- 建议交易数量

可按方向、信心分范围筛选。
    """,
)
def list_pending_signals(
    direction: Optional[str] = Query(None, description="方向筛选: buy/sell"),
    min_confidence: Optional[int] = Query(None, ge=0, le=100, description="最低信心分"),
    suggested_action: Optional[str] = Query(None, description="建议操作: strong_buy/buy/hold/sell/strong_sell"),
    limit: int = Query(50, ge=1, le=200, description="返回数量"),
    db: Session = Depends(get_db)
):
    query = db.query(Signal).filter(Signal.status == "pending")

    if direction:
        query = query.filter(Signal.signal_type == direction)
    if min_confidence is not None:
        query = query.filter(Signal.confidence >= min_confidence)
    if suggested_action:
        query = query.filter(Signal.suggested_action == suggested_action)

    signals = query.order_by(Signal.created_at.desc()).limit(limit).all()

    result = []
    for s in signals:
        data = _signal_to_dict(s, db)
        # 计算建议数量
        data["suggested_quantity"] = None
        if s.suggested_action in ("strong_buy", "buy") and s.price and s.price > 0:
            # 简单估算：用默认组合
            default_portfolio = db.query(Portfolio).filter(Portfolio.status == "active").first()
            if default_portfolio:
                qty = _calc_suggested_quantity(default_portfolio, s, db)
                data["suggested_quantity"] = qty
        result.append(data)

    return {
        "count": len(result),
        "data": result,
    }


# ==================== 执行信号 ====================

@router.post(
    "/{signal_id}/execute",
    summary="执行信号",
    description="""
将信号转化为实际交易：
- 买入信号 → 调用组合买入
- 卖出信号 → 调用组合卖出（需有持仓）
- 自动关联信号与交易
- 更新信号状态为 executed
    """,
)
def execute_signal(
    signal_id: int,
    req: ExecuteSignalRequest,
    db: Session = Depends(get_db)
):
    signal = db.query(Signal).filter(Signal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="信号不存在")
    if signal.status != "pending":
        raise HTTPException(status_code=400, detail=f"信号状态为 {signal.status}，无法执行")

    # 确定交易参数
    price = req.price or signal.price
    if not price or price <= 0:
        raise HTTPException(status_code=400, detail="无法确定交易价格，请手动指定")

    reason = req.reason or f"执行信号#{signal.id}: {signal.reason or signal.signal_type}"

    try:
        if signal.signal_type == "buy":
            # 计算数量
            quantity = req.quantity
            if not quantity:
                portfolio = db.query(Portfolio).filter(Portfolio.id == req.portfolio_id).first()
                if not portfolio:
                    raise HTTPException(status_code=404, detail="组合不存在")
                quantity = _calc_suggested_quantity(portfolio, signal, db)
                if quantity <= 0:
                    raise HTTPException(status_code=400, detail="建议数量为0，可能已达到目标仓位")

            result = PortfolioService.buy(
                db, portfolio_id=req.portfolio_id,
                stock_code=signal.stock_code,
                quantity=quantity, price=price,
                reason=reason, signal_id=signal.id,
            )
            # 关联持仓
            if result.get("position"):
                signal.related_position_id = result["position"]["id"]

        elif signal.signal_type == "sell":
            # 卖出：查找持仓
            position = db.query(Position).filter(
                and_(Position.portfolio_id == req.portfolio_id,
                     Position.stock_code == signal.stock_code,
                     Position.status == "open")
            ).first()
            if not position:
                raise HTTPException(status_code=400, detail=f"组合中未持有 {signal.stock_code}，无法卖出")

            quantity = req.quantity or position.available_quantity
            # 如果有 position_advice，按建议比例卖出
            if signal.position_advice and signal.position_advice < 1:
                quantity = int(position.available_quantity * signal.position_advice / 100) * 100
                quantity = max(quantity, 100) if quantity > 0 else position.available_quantity

            result = PortfolioService.sell(
                db, portfolio_id=req.portfolio_id,
                stock_code=signal.stock_code,
                quantity=quantity, price=price,
                reason=reason, signal_id=signal.id,
            )

        else:
            raise HTTPException(status_code=400, detail=f"不支持的信号类型: {signal.signal_type}")

        # 更新信号状态
        signal.status = "executed"
        signal.is_read = True
        db.commit()

        return {
            "message": "信号执行成功",
            "signal_id": signal_id,
            "signal_type": signal.signal_type,
            "stock_code": signal.stock_code,
            "trade": result.get("trade"),
            "position": result.get("position"),
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== 忽略信号 ====================

@router.post(
    "/{signal_id}/dismiss",
    summary="忽略信号",
    description="将信号标记为已忽略（dismissed），不执行交易。",
)
def dismiss_signal(
    signal_id: int,
    reason: Optional[str] = Query(None, description="忽略原因"),
    db: Session = Depends(get_db)
):
    signal = db.query(Signal).filter(Signal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="信号不存在")
    if signal.status != "pending":
        raise HTTPException(status_code=400, detail=f"信号状态为 {signal.status}，无法忽略")

    signal.status = "dismissed"
    signal.is_read = True
    if reason:
        # 追加忽略原因到 details
        import json
        details = json.loads(signal.details) if signal.details else {}
        details["dismiss_reason"] = reason
        details["dismissed_at"] = datetime.now().isoformat()
        signal.details = json.dumps(details, ensure_ascii=False)
    db.commit()

    return {
        "message": "信号已忽略",
        "signal_id": signal_id,
        "status": "dismissed",
    }


# ==================== 批量操作 ====================

@router.post(
    "/batch-execute",
    summary="批量执行信号",
    description="""
批量执行多个信号，统一使用同一个组合。
返回每个信号的执行结果（成功/失败）。
    """,
)
def batch_execute_signals(req: BatchExecuteRequest, db: Session = Depends(get_db)):
    portfolio = db.query(Portfolio).filter(Portfolio.id == req.portfolio_id).first()
    if not portfolio:
        raise HTTPException(status_code=404, detail="组合不存在")

    results = []
    for signal_id in req.signal_ids:
        signal = db.query(Signal).filter(Signal.id == signal_id).first()
        if not signal:
            results.append({"signal_id": signal_id, "status": "error", "detail": "信号不存在"})
            continue
        if signal.status != "pending":
            results.append({"signal_id": signal_id, "status": "skipped", "detail": f"信号状态为 {signal.status}"})
            continue

        try:
            price = signal.price
            if not price or price <= 0:
                results.append({"signal_id": signal_id, "status": "error", "detail": "无有效价格"})
                continue

            reason = f"批量执行信号#{signal.id}: {signal.reason or signal.signal_type}"

            if signal.signal_type == "buy":
                quantity = _calc_suggested_quantity(portfolio, signal, db)
                if quantity <= 0:
                    results.append({"signal_id": signal_id, "status": "skipped", "detail": "建议数量为0"})
                    continue
                trade_result = PortfolioService.buy(
                    db, portfolio_id=req.portfolio_id,
                    stock_code=signal.stock_code,
                    quantity=quantity, price=price,
                    reason=reason, signal_id=signal.id,
                )
                if trade_result.get("position"):
                    signal.related_position_id = trade_result["position"]["id"]

            elif signal.signal_type == "sell":
                position = db.query(Position).filter(
                    and_(Position.portfolio_id == req.portfolio_id,
                         Position.stock_code == signal.stock_code,
                         Position.status == "open")
                ).first()
                if not position:
                    results.append({"signal_id": signal_id, "status": "skipped", "detail": f"未持有 {signal.stock_code}"})
                    continue
                trade_result = PortfolioService.sell(
                    db, portfolio_id=req.portfolio_id,
                    stock_code=signal.stock_code,
                    quantity=position.available_quantity, price=price,
                    reason=reason, signal_id=signal.id,
                )
            else:
                results.append({"signal_id": signal_id, "status": "error", "detail": f"不支持类型: {signal.signal_type}"})
                continue

            signal.status = "executed"
            signal.is_read = True
            db.commit()
            results.append({"signal_id": signal_id, "status": "success", "stock_code": signal.stock_code})

        except ValueError as e:
            results.append({"signal_id": signal_id, "status": "error", "detail": str(e)})
        except Exception as e:
            results.append({"signal_id": signal_id, "status": "error", "detail": str(e)})

    success = sum(1 for r in results if r["status"] == "success")
    return {
        "total": len(req.signal_ids),
        "success": success,
        "failed": len(results) - success,
        "results": results,
    }


@router.post(
    "/batch-dismiss",
    summary="批量忽略信号",
    description="批量将信号标记为已忽略。",
)
def batch_dismiss_signals(req: BatchDismissRequest, db: Session = Depends(get_db)):
    updated = 0
    results = []
    for signal_id in req.signal_ids:
        signal = db.query(Signal).filter(Signal.id == signal_id).first()
        if not signal:
            results.append({"signal_id": signal_id, "status": "not_found"})
            continue
        if signal.status != "pending":
            results.append({"signal_id": signal_id, "status": "skipped", "detail": f"状态为 {signal.status}"})
            continue

        signal.status = "dismissed"
        signal.is_read = True
        if req.reason:
            import json
            details = json.loads(signal.details) if signal.details else {}
            details["dismiss_reason"] = req.reason
            details["dismissed_at"] = datetime.now().isoformat()
            signal.details = json.dumps(details, ensure_ascii=False)
        updated += 1
        results.append({"signal_id": signal_id, "status": "dismissed"})

    db.commit()
    return {
        "total": len(req.signal_ids),
        "dismissed": updated,
        "results": results,
    }


# ==================== 信号统计 ====================

@router.get(
    "/stats",
    summary="信号统计",
    description="信号执行统计：待执行数、已执行、已忽略、胜率等。",
)
def signal_stats(db: Session = Depends(get_db)):
    from sqlalchemy import func

    # 按状态统计
    status_counts = dict(
        db.query(Signal.status, func.count(Signal.id))
        .group_by(Signal.status)
        .all()
    )

    # 按方向统计待执行
    pending_by_direction = dict(
        db.query(Signal.signal_type, func.count(Signal.id))
        .filter(Signal.status == "pending")
        .group_by(Signal.signal_type)
        .all()
    )

    # 平均信心分
    avg_confidence = db.query(func.avg(Signal.confidence)).filter(
        Signal.confidence.isnot(None)
    ).scalar()

    # 已执行信号的交易结果
    executed_signals = db.query(Signal).filter(
        Signal.status == "executed",
        Signal.related_position_id.isnot(None)
    ).all()

    profitable = 0
    total_pnl = 0.0
    for sig in executed_signals:
        pos = db.query(Position).filter(Position.id == sig.related_position_id).first()
        if pos and pos.status == "closed":
            # 简单判断：通过关联交易记录计算
            trades = db.query(Trade).filter(
                Trade.position_id == pos.id
            ).all()
            buy_total = sum(t.net_amount for t in trades if t.direction == "buy")
            sell_total = sum(t.net_amount for t in trades if t.direction == "sell")
            pnl = sell_total - buy_total
            total_pnl += pnl
            if pnl > 0:
                profitable += 1

    closed_count = len(executed_signals)
    win_rate = round(profitable / closed_count * 100, 1) if closed_count > 0 else 0

    return {
        "by_status": status_counts,
        "pending_by_direction": pending_by_direction,
        "avg_confidence": round(avg_confidence, 1) if avg_confidence else None,
        "execution_stats": {
            "executed_with_position": closed_count,
            "profitable": profitable,
            "win_rate": f"{win_rate}%",
            "total_realized_pnl": round(total_pnl, 2),
        },
    }


# ==================== 信号详情 ====================

@router.get(
    "/{signal_id}",
    summary="获取信号详情",
    description="获取信号详情，含关联持仓和交易记录。",
)
def get_signal_detail(signal_id: int, db: Session = Depends(get_db)):
    signal = db.query(Signal).filter(Signal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="信号不存在")

    data = _signal_to_dict(signal, db)

    # 关联交易
    trades = db.query(Trade).filter(Trade.signal_id == signal_id).all()
    data["trades"] = [t.to_dict() for t in trades]

    return data
