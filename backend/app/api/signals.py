"""
信号管理 API

提供交易信号的生成、查询和确认功能。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import json
import pandas as pd
from app.database import get_db
from app.models import Stock, Strategy, StockStrategy, Signal, DailyKline
from app.schemas import SignalCreate, SignalResponse
from app.services import get_strategy, notify_signal

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get(
    "/",
    response_model=List[SignalResponse],
    summary="获取信号列表",
    description="查询历史交易信号，支持多条件筛选。",
    responses={
        200: {
            "description": "信号列表",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": 1,
                            "stock_code": "000001",
                            "stock_name": "平安银行",
                            "strategy_id": 1,
                            "signal_type": "buy",
                            "price": 12.50,
                            "reason": "MA5上穿MA20形成金叉",
                            "status": "pending",
                            "created_at": "2024-01-10T09:30:00"
                        }
                    ]
                }
            }
        }
    }
)
def list_signals(
    stock_code: Optional[str] = Query(None, description="股票代码筛选"),
    signal_type: Optional[str] = Query(None, description="信号类型：buy, sell"),
    status: Optional[str] = Query(None, description="状态：pending, acked"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制"),
    db: Session = Depends(get_db)
):
    """获取信号列表"""
    query = db.query(Signal)
    
    if stock_code:
        query = query.filter(Signal.stock_code == stock_code)
    if signal_type:
        query = query.filter(Signal.signal_type == signal_type)
    if status:
        query = query.filter(Signal.status == status)
    
    return query.order_by(Signal.created_at.desc()).limit(limit).all()


@router.get(
    "/latest",
    summary="获取最新信号",
    description="获取最近的交易信号，按时间倒序排列。",
    responses={
        200: {
            "description": "最新信号列表",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": 10,
                            "stock_code": "600519",
                            "stock_name": "贵州茅台",
                            "strategy_name": "MA均线金叉",
                            "signal_type": "sell",
                            "price": 1850.00,
                            "reason": "MA5下穿MA20形成死叉",
                            "status": "pending",
                            "created_at": "2024-01-10T15:00:00"
                        }
                    ]
                }
            }
        }
    }
)
def get_latest_signals(
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    db: Session = Depends(get_db)
):
    """获取最新信号"""
    signals = db.query(Signal).order_by(Signal.created_at.desc()).limit(limit).all()
    
    if not signals:
        return []
    
    # 批量预加载关联数据，避免 N+1 查询
    stock_codes = {s.stock_code for s in signals}
    strategy_ids = {s.strategy_id for s in signals if s.strategy_id is not None}
    
    stocks_map = {}
    if stock_codes:
        stocks = db.query(Stock).filter(Stock.code.in_(stock_codes)).all()
        stocks_map = {s.code: s for s in stocks}
    
    strategies_map = {}
    if strategy_ids:
        strategies = db.query(Strategy).filter(Strategy.id.in_(strategy_ids)).all()
        strategies_map = {s.id: s for s in strategies}
    
    result = []
    for s in signals:
        stock = stocks_map.get(s.stock_code)
        strategy = strategies_map.get(s.strategy_id) if s.strategy_id else None
        result.append({
            "id": s.id,
            "stock_code": s.stock_code,
            "stock_name": stock.name if stock else "",
            "strategy_name": strategy.name if strategy else "",
            "signal_type": s.signal_type,
            "price": s.price,
            "reason": s.reason,
            "status": s.status,
            "created_at": s.created_at.isoformat() if s.created_at else None
        })
    
    return result


@router.post(
    "/generate",
    summary="生成交易信号",
    description="""
遍历所有激活的股票-策略组合，运行策略分析并生成信号。

信号生成逻辑：
1. 获取股票的历史K线数据（至少30天）
2. 运行绑定的策略进行分析
3. 如果产生买入/卖出信号，保存并发送通知

支持的信号类型：
- buy: 买入信号
- sell: 卖出信号
- hold: 持有/观望（不生成信号记录）
    """,
    responses={
        200: {
            "description": "信号生成结果",
            "content": {
                "application/json": {
                    "example": {
                        "total": 5,
                        "results": [
                            {
                                "stock_code": "000001",
                                "stock_name": "平安银行",
                                "strategy": "MA均线金叉",
                                "status": "signal_generated",
                                "signal_type": "buy",
                                "price": 12.50,
                                "reason": "MA5上穿MA20形成金叉"
                            },
                            {
                                "stock_code": "600519",
                                "strategy": "MACD策略",
                                "status": "no_signal",
                                "reason": "无交易信号"
                            }
                        ]
                    }
                }
            }
        }
    }
)
async def generate_signals(db: Session = Depends(get_db)):
    """为所有订阅的策略生成信号"""
    # 获取所有激活的股票-策略订阅
    subscriptions = db.query(StockStrategy).filter(
        StockStrategy.enabled == True
    ).all()
    
    if not subscriptions:
        return {"total": 0, "results": []}
    
    # 批量预加载关联数据，避免 N+1 查询
    stock_codes = {sub.stock_code for sub in subscriptions}
    strategy_ids = {sub.strategy_id for sub in subscriptions}
    
    stocks_map = {}
    if stock_codes:
        stocks = db.query(Stock).filter(Stock.code.in_(stock_codes)).all()
        stocks_map = {s.code: s for s in stocks}
    
    strategies_map = {}
    if strategy_ids:
        strategies = db.query(Strategy).filter(Strategy.id.in_(strategy_ids)).all()
        strategies_map = {s.id: s for s in strategies}
    
    # 批量预加载 K 线数据需要的 stock codes（只取有效订阅的）
    valid_stock_codes = set()
    for sub in subscriptions:
        stock = stocks_map.get(sub.stock_code)
        strategy = strategies_map.get(sub.strategy_id)
        if stock and strategy and strategy.enabled:
            valid_stock_codes.add(sub.stock_code)
    
    # 批量加载所有需要的 K 线数据
    klines_map = {}
    if valid_stock_codes:
        all_klines = db.query(DailyKline).filter(
            DailyKline.stock_code.in_(valid_stock_codes)
        ).order_by(DailyKline.stock_code, DailyKline.trade_date.asc()).all()
        for k in all_klines:
            klines_map.setdefault(k.stock_code, []).append(k)
    
    results = []
    
    for sub in subscriptions:
        stock = stocks_map.get(sub.stock_code)
        strategy = strategies_map.get(sub.strategy_id)
        
        if not stock or not strategy or not strategy.enabled:
            continue
        
        # 获取K线数据（从预加载的 map 中取）
        klines = klines_map.get(stock.code, [])
        
        if len(klines) < 30:  # 数据不足
            results.append({
                "stock_code": stock.code,
                "strategy": strategy.name,
                "status": "skipped",
                "reason": "数据不足"
            })
            continue
        
        # 转为DataFrame
        df = pd.DataFrame([{
            "date": k.trade_date,
            "open": k.open,
            "high": k.high,
            "low": k.low,
            "close": k.close,
            "volume": k.volume
        } for k in klines])
        
        # 解析策略参数
        try:
            params = json.loads(strategy.params) if strategy.params else {}
        except:
            params = {}
        
        # 运行策略
        strategy_instance = get_strategy(strategy.type, params)
        if not strategy_instance:
            results.append({
                "stock_code": stock.code,
                "strategy": strategy.name,
                "status": "error",
                "reason": f"未知策略类型: {strategy.type}"
            })
            continue
        
        analysis = strategy_instance.analyze(df)
        
        # 如果有信号，保存并发送通知
        if analysis["signal"] in ["buy", "sell"]:
            signal = Signal(
                stock_code=stock.code,
                strategy_id=strategy.id,
                signal_type=analysis["signal"],
                price=analysis["price"],
                reason=analysis["reason"]
            )
            db.add(signal)
            db.commit()
            db.refresh(signal)
            
            # 发送通知
            await notify_signal(
                stock.code,
                stock.name,
                analysis["signal"],
                analysis["price"],
                analysis["reason"],
                strategy.name
            )
            
            results.append({
                "stock_code": stock.code,
                "stock_name": stock.name,
                "strategy": strategy.name,
                "status": "signal_generated",
                "signal_type": analysis["signal"],
                "price": analysis["price"],
                "reason": analysis["reason"]
            })
        else:
            results.append({
                "stock_code": stock.code,
                "strategy": strategy.name,
                "status": "no_signal",
                "reason": "无交易信号"
            })
    
    return {
        "total": len(subscriptions),
        "results": results
    }


@router.patch(
    "/{signal_id}/ack",
    summary="确认信号",
    description="将信号标记为已确认（已读）。",
    responses={
        200: {
            "description": "确认成功",
            "content": {
                "application/json": {
                    "example": {"message": "已确认", "signal_id": 1}
                }
            }
        },
        404: {
            "description": "信号不存在",
            "content": {
                "application/json": {
                    "example": {"detail": "信号不存在"}
                }
            }
        }
    }
)
def ack_signal(signal_id: int, db: Session = Depends(get_db)):
    """确认信号（标记为已读）"""
    signal = db.query(Signal).filter(Signal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="信号不存在")
    
    signal.status = "acked"
    db.commit()
    return {"message": "已确认", "signal_id": signal_id}


@router.delete(
    "/{signal_id}",
    summary="删除信号",
    description="删除指定的信号记录。",
    responses={
        200: {
            "description": "删除成功",
            "content": {
                "application/json": {
                    "example": {"message": "删除成功"}
                }
            }
        },
        404: {
            "description": "信号不存在"
        }
    }
)
def delete_signal(signal_id: int, db: Session = Depends(get_db)):
    """删除信号"""
    signal = db.query(Signal).filter(Signal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="信号不存在")
    
    db.delete(signal)
    db.commit()
    return {"message": "删除成功", "signal_id": signal_id}
