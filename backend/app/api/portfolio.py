"""
持仓与仓位管理 API

提供投资组合管理、买入卖出操作、持仓查询、交易记录等功能。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel, Field

from app.database import get_db
from app.services.portfolio import PortfolioService

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


# ==================== Request Models ====================

class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="组合名称")
    description: str = Field("", max_length=200, description="组合描述")
    cash_balance: float = Field(100000.0, gt=0, description="初始资金")
    max_position_pct: float = Field(0.3, gt=0, le=1, description="单只最大仓位占比")
    stop_loss_pct: float = Field(0.08, gt=0, le=1, description="默认止损比例")
    take_profit_pct: float = Field(0.15, gt=0, le=1, description="默认止盈比例")


class PortfolioUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=200)
    cash_balance: Optional[float] = Field(None, gt=0)
    max_position_pct: Optional[float] = Field(None, gt=0, le=1)
    stop_loss_pct: Optional[float] = Field(None, gt=0, le=1)
    take_profit_pct: Optional[float] = Field(None, gt=0, le=1)
    status: Optional[str] = Field(None, pattern="^(active|archived)$")


class BuyRequest(BaseModel):
    stock_code: str = Field(..., min_length=6, max_length=10, description="股票代码")
    quantity: int = Field(..., gt=0, description="买入数量（100的整数倍）")
    price: float = Field(..., gt=0, description="买入价格")
    reason: Optional[str] = Field(None, max_length=200, description="交易原因")
    signal_id: Optional[int] = Field(None, description="关联信号ID")
    tags: Optional[list] = Field(None, description="标签")


class SellRequest(BaseModel):
    stock_code: str = Field(..., min_length=6, max_length=10, description="股票代码")
    quantity: int = Field(..., gt=0, description="卖出数量（100的整数倍）")
    price: float = Field(..., gt=0, description="卖出价格")
    reason: Optional[str] = Field(None, max_length=200, description="交易原因")
    signal_id: Optional[int] = Field(None, description="关联信号ID")
    tags: Optional[list] = Field(None, description="标签")


class PositionUpdate(BaseModel):
    stop_loss_price: Optional[float] = Field(None, gt=0, description="止损价")
    take_profit_price: Optional[float] = Field(None, gt=0, description="止盈价")
    tags: Optional[list] = Field(None, description="标签")


class ClosePositionRequest(BaseModel):
    price: float = Field(..., gt=0, description="平仓价格")
    reason: str = Field("手动平仓", max_length=200, description="平仓原因")


# ==================== 费用试算（放在 {portfolio_id} 路由之前，避免路径冲突）====================

@router.post(
    "/calc-fees",
    summary="交易费用试算",
    description="计算买入或卖出的交易费用，不实际执行交易。",
)
def calc_fees(
    direction: str = Query(..., description="方向: buy/sell"),
    stock_code: str = Query(..., description="股票代码"),
    quantity: int = Query(..., gt=0, description="数量"),
    price: float = Query(..., gt=0, description="价格"),
):
    from app.services.portfolio import calc_buy_fees, calc_sell_fees
    amount = quantity * price
    if direction == "buy":
        fees = calc_buy_fees(amount, stock_code)
        net = amount + fees["total_fee"]
        return {
            "direction": "buy",
            "stock_code": stock_code,
            "quantity": quantity,
            "price": price,
            "amount": round(amount, 2),
            "fees": fees,
            "net_amount": round(net, 2),
            "note": "买入净花费 = 成交金额 + 费用",
        }
    elif direction == "sell":
        fees = calc_sell_fees(amount, stock_code)
        net = amount - fees["total_fee"]
        return {
            "direction": "sell",
            "stock_code": stock_code,
            "quantity": quantity,
            "price": price,
            "amount": round(amount, 2),
            "fees": fees,
            "net_amount": round(net, 2),
            "note": "卖出净到账 = 成交金额 - 费用",
        }
    else:
        raise HTTPException(status_code=400, detail="direction 必须为 buy 或 sell")


# ==================== 组合 CRUD ====================

@router.post(
    "/",
    summary="创建投资组合",
    description="创建新的投资组合，设定初始资金和风控参数。",
)
def create_portfolio(req: PortfolioCreate, db: Session = Depends(get_db)):
    try:
        portfolio = PortfolioService.create_portfolio(
            db, name=req.name, description=req.description,
            cash_balance=req.cash_balance,
            max_position_pct=req.max_position_pct,
            stop_loss_pct=req.stop_loss_pct,
            take_profit_pct=req.take_profit_pct,
        )
        return portfolio.to_dict()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get(
    "/",
    summary="获取组合列表",
    description="列出所有投资组合，支持按状态筛选。",
)
def list_portfolios(
    status: Optional[str] = Query(None, description="状态筛选: active/archived"),
    db: Session = Depends(get_db)
):
    portfolios = PortfolioService.list_portfolios(db, status=status)
    # 每个组合附带持仓汇总
    result = []
    for p in portfolios:
        data = p.to_dict()
        positions = PortfolioService.list_positions(db, p.id, status="open")
        data["position_count"] = len(positions)
        data["market_value"] = round(sum(pos.market_value for pos in positions), 2)
        data["unrealized_pnl"] = round(sum(pos.unrealized_pnl for pos in positions), 2)
        result.append(data)
    return result


@router.get(
    "/{portfolio_id}",
    summary="获取组合详情",
    description="获取组合详情，含持仓汇总和绩效分析。",
)
def get_portfolio(portfolio_id: int, db: Session = Depends(get_db)):
    portfolio = PortfolioService.get_portfolio(db, portfolio_id)
    if not portfolio:
        raise HTTPException(status_code=404, detail="组合不存在")
    return PortfolioService.get_performance(db, portfolio_id)


@router.patch(
    "/{portfolio_id}",
    summary="更新组合",
    description="更新组合信息（名称、风控参数等）。",
)
def update_portfolio(portfolio_id: int, req: PortfolioUpdate, db: Session = Depends(get_db)):
    data = req.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="至少需要一个更新字段")
    portfolio = PortfolioService.update_portfolio(db, portfolio_id, **data)
    if not portfolio:
        raise HTTPException(status_code=404, detail="组合不存在")
    return portfolio.to_dict()


@router.delete(
    "/{portfolio_id}",
    summary="删除组合",
    description="删除投资组合及其所有持仓和交易记录。",
)
def delete_portfolio(portfolio_id: int, db: Session = Depends(get_db)):
    if not PortfolioService.delete_portfolio(db, portfolio_id):
        raise HTTPException(status_code=404, detail="组合不存在")
    return {"message": "删除成功", "portfolio_id": portfolio_id}


# ==================== 买入/卖出 ====================

@router.post(
    "/{portfolio_id}/buy",
    summary="买入股票",
    description="""
买入股票，自动处理：
- 资金扣减（含佣金、过户费）
- 创建/更新持仓（加权平均成本）
- 创建交易记录
- 仓位集中度检查
- 自动设定止损止盈价（新仓）
    """,
)
def buy_stock(portfolio_id: int, req: BuyRequest, db: Session = Depends(get_db)):
    try:
        result = PortfolioService.buy(
            db, portfolio_id=portfolio_id,
            stock_code=req.stock_code, quantity=req.quantity, price=req.price,
            reason=req.reason, signal_id=req.signal_id, tags=req.tags,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post(
    "/{portfolio_id}/sell",
    summary="卖出股票",
    description="""
卖出股票，自动处理：
- 资金回收（扣除佣金、印花税、过户费）
- 更新/关闭持仓
- 创建交易记录
- 清仓时自动标记持仓为 closed
    """,
)
def sell_stock(portfolio_id: int, req: SellRequest, db: Session = Depends(get_db)):
    try:
        result = PortfolioService.sell(
            db, portfolio_id=portfolio_id,
            stock_code=req.stock_code, quantity=req.quantity, price=req.price,
            reason=req.reason, signal_id=req.signal_id, tags=req.tags,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== 持仓管理 ====================

@router.get(
    "/{portfolio_id}/positions",
    summary="获取持仓列表",
    description="列出组合的持仓，含实时浮盈亏。status=open 为当前持仓，status=closed 为历史持仓。",
)
def list_positions(
    portfolio_id: int,
    status: str = Query("open", description="持仓状态: open/closed"),
    db: Session = Depends(get_db)
):
    portfolio = PortfolioService.get_portfolio(db, portfolio_id)
    if not portfolio:
        raise HTTPException(status_code=404, detail="组合不存在")
    positions = PortfolioService.list_positions(db, portfolio_id, status=status)
    return [p.to_dict() for p in positions]


@router.patch(
    "/{portfolio_id}/positions/{position_id}",
    summary="更新持仓",
    description="更新持仓信息（止损止盈价、标签），不涉及交易操作。",
)
def update_position(portfolio_id: int, position_id: int, req: PositionUpdate, db: Session = Depends(get_db)):
    position = PortfolioService.get_position(db, position_id)
    if not position or position.portfolio_id != portfolio_id:
        raise HTTPException(status_code=404, detail="持仓不存在")
    data = req.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="至少需要一个更新字段")
    position = PortfolioService.update_position(db, position_id, **data)
    return position.to_dict()


@router.post(
    "/{portfolio_id}/positions/{position_id}/close",
    summary="平仓",
    description="按指定价格平仓全部可卖数量。",
)
def close_position(
    portfolio_id: int, position_id: int, req: ClosePositionRequest, db: Session = Depends(get_db)
):
    try:
        result = PortfolioService.close_position(db, position_id, req.price, req.reason)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== 交易记录 ====================

@router.get(
    "/{portfolio_id}/trades",
    summary="获取交易记录",
    description="查询组合的交易记录，支持按股票代码和方向筛选。",
)
def list_trades(
    portfolio_id: int,
    stock_code: Optional[str] = Query(None, description="按股票代码筛选"),
    direction: Optional[str] = Query(None, description="按方向筛选: buy/sell"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
    db: Session = Depends(get_db)
):
    portfolio = PortfolioService.get_portfolio(db, portfolio_id)
    if not portfolio:
        raise HTTPException(status_code=404, detail="组合不存在")
    trades = PortfolioService.list_trades(db, portfolio_id, stock_code=stock_code,
                                          direction=direction, limit=limit)
    return [t.to_dict() for t in trades]


# ==================== 快照 & 绩效 ====================

@router.post(
    "/{portfolio_id}/snapshots",
    summary="创建每日快照",
    description="为组合创建当日快照，记录资产、收益率等。如已有当日快照则更新。",
)
def take_snapshot(portfolio_id: int, db: Session = Depends(get_db)):
    snapshot = PortfolioService.take_snapshot(db, portfolio_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="组合不存在")
    return snapshot.to_dict()


@router.get(
    "/{portfolio_id}/snapshots",
    summary="获取快照历史",
    description="获取组合的历史快照，用于绘制净值曲线。",
)
def list_snapshots(
    portfolio_id: int,
    limit: int = Query(30, ge=1, le=365, description="返回天数"),
    db: Session = Depends(get_db)
):
    snapshots = PortfolioService.list_snapshots(db, portfolio_id, limit=limit)
    return [s.to_dict() for s in snapshots]


@router.get(
    "/{portfolio_id}/performance",
    summary="组合绩效分析",
    description="获取组合的绩效分析，含持仓分布、盈亏汇总、止损止盈预警。",
)
def get_performance(portfolio_id: int, db: Session = Depends(get_db)):
    perf = PortfolioService.get_performance(db, portfolio_id)
    if not perf:
        raise HTTPException(status_code=404, detail="组合不存在")
    return perf


# ==================== 费用试算 ====================

@router.post(
    "/calc-fees",
    summary="交易费用试算",
    description="计算买入或卖出的交易费用，不实际执行交易。",
)
def calc_fees(
    direction: str = Query(..., description="方向: buy/sell"),
    stock_code: str = Query(..., description="股票代码"),
    quantity: int = Query(..., gt=0, description="数量"),
    price: float = Query(..., gt=0, description="价格"),
):
    from app.services.portfolio import calc_buy_fees, calc_sell_fees
    amount = quantity * price
    if direction == "buy":
        fees = calc_buy_fees(amount, stock_code)
        net = amount + fees["total_fee"]
        return {
            "direction": "buy",
            "stock_code": stock_code,
            "quantity": quantity,
            "price": price,
            "amount": round(amount, 2),
            "fees": fees,
            "net_amount": round(net, 2),
            "note": "买入净花费 = 成交金额 + 费用",
        }
    elif direction == "sell":
        fees = calc_sell_fees(amount, stock_code)
        net = amount - fees["total_fee"]
        return {
            "direction": "sell",
            "stock_code": stock_code,
            "quantity": quantity,
            "price": price,
            "amount": round(amount, 2),
            "fees": fees,
            "net_amount": round(net, 2),
            "note": "卖出净到账 = 成交金额 - 费用",
        }
    else:
        raise HTTPException(status_code=400, detail="direction 必须为 buy 或 sell")
