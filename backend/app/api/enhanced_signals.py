"""
增强信号 API - 基于资金流向、龙虎榜等生成信号
支持批量操作多只股票
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from typing import Optional, List
from app.database import get_db
from app.models import Stock, Signal
from app.models.strategy import Strategy, StockStrategy
from app.services.enhanced_strategy import EnhancedStrategyEngine

router = APIRouter(prefix="/enhanced-signals", tags=["enhanced-signals"])


@router.get("/check/{stock_code}")
def check_stock_signal(
    stock_code: str,
    db: Session = Depends(get_db)
):
    """
    检测单只股票的增强信号
    
    返回买入/卖出信号列表和综合建议
    """
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    result = EnhancedStrategyEngine.check_combined_signal(db, stock_code)
    
    return {
        "stock_code": stock_code,
        "stock_name": stock.name,
        **result
    }


@router.post("/check-batch")
def check_batch_signals(
    stock_codes: List[str] = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """
    批量检测多只股票的增强信号
    
    Body: {"stock_codes": ["000001", "000002", ...]}
    """
    stocks = db.query(Stock).filter(
        Stock.code.in_(stock_codes),
        Stock.status == "active"
    ).all()
    
    if not stocks:
        raise HTTPException(status_code=404, detail="未找到有效股票")
    
    results = []
    for stock in stocks:
        result = EnhancedStrategyEngine.check_combined_signal(db, stock.code)
        result["stock_name"] = stock.name
        results.append(result)
    
    # 按信号强度排序
    results.sort(key=lambda x: len(x["buy"]) + len(x["sell"]), reverse=True)
    
    return {
        "total": len(results),
        "buy_signals": [r for r in results if r["recommendation"] == "buy"],
        "sell_signals": [r for r in results if r["recommendation"] == "sell"],
        "hold_signals": [r for r in results if r["recommendation"] == "hold"],
        "all": results
    }


@router.post("/generate")
def generate_signals(
    stock_codes: Optional[List[str]] = Body(None, embed=True),
    db: Session = Depends(get_db)
):
    """
    生成增强信号并保存
    
    - 不传 stock_codes 则处理所有活跃股票
    - 传 stock_codes 则只处理指定股票
    """
    signals = EnhancedStrategyEngine.generate_enhanced_signals(db, stock_codes)
    
    return {
        "success": True,
        "total_stocks": len(signals),
        "signals": signals
    }


@router.get("/latest")
def get_latest_enhanced_signals(
    limit: int = Query(20, ge=1, le=100),
    direction: Optional[str] = Query(None, regex="^(buy|sell)$"),
    db: Session = Depends(get_db)
):
    """
    获取最新的增强信号
    """
    query = db.query(Signal).filter(
        Signal.strategy_id == None  # 增强信号没有策略ID
    )
    
    if direction:
        query = query.filter(Signal.signal_type == direction)
    
    signals = query.order_by(Signal.created_at.desc()).limit(limit).all()
    
    return {
        "count": len(signals),
        "data": [{
            "id": s.id,
            "stock_code": s.stock_code,
            "stock_name": db.query(Stock).filter(Stock.code == s.stock_code).first().name if db.query(Stock).filter(Stock.code == s.stock_code).first() else s.stock_code,
            "signal_type": s.signal_type,
            "direction": s.signal_type,
            "strength": s.strength or 0,
            "details": s.details or "{}",
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else "",
            "is_read": s.is_read or False
        } for s in signals]
    }


# ==================== 批量策略订阅 ====================

@router.post("/subscribe-batch")
def subscribe_batch_strategies(
    data: dict = Body(...),
    db: Session = Depends(get_db)
):
    """
    批量订阅策略到多只股票
    
    Body: {
        "stock_codes": ["000001", "000002"],
        "strategy_ids": [1, 2, 3]
    }
    """
    stock_codes = data.get("stock_codes", [])
    strategy_ids = data.get("strategy_ids", [])
    
    if not stock_codes or not strategy_ids:
        raise HTTPException(status_code=400, detail="股票代码和策略ID不能为空")
    
    # 验证股票
    stocks = db.query(Stock).filter(
        Stock.code.in_(stock_codes),
        Stock.status == "active"
    ).all()
    valid_codes = [s.code for s in stocks]
    
    # 验证策略
    strategies = db.query(Strategy).filter(Strategy.id.in_(strategy_ids)).all()
    valid_strategy_ids = [s.id for s in strategies]
    
    # 批量创建订阅
    created = 0
    for code in valid_codes:
        for sid in valid_strategy_ids:
            # 检查是否已存在
            existing = db.query(StockStrategy).filter(
                StockStrategy.stock_code == code,
                StockStrategy.strategy_id == sid
            ).first()
            
            if not existing:
                subscription = StockStrategy(
                    stock_code=code,
                    strategy_id=sid
                )
                db.add(subscription)
                created += 1
    
    db.commit()
    
    return {
        "success": True,
        "created": created,
        "valid_stocks": len(valid_codes),
        "valid_strategies": len(valid_strategy_ids),
        "message": f"成功创建 {created} 个订阅关系"
    }


@router.post("/unsubscribe-batch")
def unsubscribe_batch_strategies(
    data: dict = Body(...),
    db: Session = Depends(get_db)
):
    """
    批量取消订阅
    
    Body: {
        "stock_codes": ["000001"],
        "strategy_ids": [1, 2]
    }
    """
    stock_codes = data.get("stock_codes", [])
    strategy_ids = data.get("strategy_ids", [])
    
    deleted = db.query(StockStrategy).filter(
        StockStrategy.stock_code.in_(stock_codes),
        StockStrategy.strategy_id.in_(strategy_ids)
    ).delete(synchronize_session=False)
    
    db.commit()
    
    return {
        "success": True,
        "deleted": deleted,
        "message": f"取消 {deleted} 个订阅"
    }


@router.get("/subscriptions")
def get_batch_subscriptions(
    stock_codes: str = Query(..., description="逗号分隔的股票代码"),
    db: Session = Depends(get_db)
):
    """
    查询多只股票的策略订阅情况
    """
    codes = [c.strip() for c in stock_codes.split(",")]
    
    subscriptions = db.query(StockStrategy).filter(
        StockStrategy.stock_code.in_(codes)
    ).all()
    
    # 按股票分组
    result = {}
    for sub in subscriptions:
        if sub.stock_code not in result:
            result[sub.stock_code] = []
        strategy = db.query(Strategy).filter(Strategy.id == sub.strategy_id).first()
        if strategy:
            result[sub.stock_code].append({
                "id": strategy.id,
                "name": strategy.name,
                "type": strategy.type
            })
    
    return result


# ==================== 批量数据同步 ====================

@router.post("/sync-batch")
def sync_batch_data(
    stock_codes: List[str] = Body(..., embed=True),
    sync_types: List[str] = Body(["kline", "money_flow", "sectors"], embed=True),
    db: Session = Depends(get_db)
):
    """
    批量同步数据
    
    Body: {
        "stock_codes": ["000001", "000002"],
        "sync_types": ["kline", "money_flow", "sectors", "quote"]
    }
    """
    from app.services.data_fetcher import DataFetcher
    from app.services.enhanced_fetcher import EnhancedDataFetcher
    
    results = []
    
    for code in stock_codes:
        stock = db.query(Stock).filter(Stock.code == code).first()
        if not stock:
            results.append({"stock_code": code, "status": "not_found"})
            continue
        
        result = {"stock_code": code, "synced": {}}
        
        # K线数据
        if "kline" in sync_types:
            try:
                df = DataFetcher.fetch_daily_kline(code, days=120)
                if not df.empty:
                    count = DataFetcher.save_to_db(db, code, df)
                    result["synced"]["kline"] = count
            except Exception as e:
                result["synced"]["kline"] = f"error: {str(e)}"
        
        # 资金流向
        if "money_flow" in sync_types:
            try:
                enhanced = EnhancedDataFetcher.sync_enhanced_data(db, code)
                result["synced"]["money_flow"] = enhanced.get("money_flow", 0)
            except Exception as e:
                result["synced"]["money_flow"] = f"error: {str(e)}"
        
        # 板块
        if "sectors" in sync_types:
            try:
                enhanced = EnhancedDataFetcher.sync_enhanced_data(db, code)
                result["synced"]["sectors"] = enhanced.get("sectors", 0)
            except Exception as e:
                result["synced"]["sectors"] = f"error: {str(e)}"
        
        # 行情
        if "quote" in sync_types:
            try:
                quote = EnhancedDataFetcher.fetch_realtime_quote(code)
                result["synced"]["quote"] = "ok" if quote else "failed"
            except Exception as e:
                result["synced"]["quote"] = f"error: {str(e)}"
        
        result["status"] = "success"
        results.append(result)
    
    return {
        "total": len(results),
        "results": results
    }
