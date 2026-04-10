"""
数据增强 API - 资金流向、板块、龙虎榜、财务数据
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import date, timedelta
from app.database import get_db
from app.models import Stock
from app.models.enhanced import MoneyFlow, StockSector, DragonTigerList
from app.services.enhanced_fetcher import EnhancedDataFetcher

router = APIRouter(prefix="/enhanced", tags=["enhanced"])


# ==================== 资金流向 ====================

@router.get("/money-flow/{stock_code}")
def get_money_flow(
    stock_code: str,
    days: int = Query(30, ge=1, le=120),
    db: Session = Depends(get_db)
):
    """
    获取个股资金流向数据
    
    Args:
        stock_code: 股票代码
        days: 查询天数
    """
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    # 从数据库获取
    flows = db.query(MoneyFlow).filter(
        MoneyFlow.stock_code == stock_code
    ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()
    
    # 如果数据库没有，实时获取
    if not flows:
        df = EnhancedDataFetcher.fetch_money_flow(stock_code, days)
        if not df.empty:
            EnhancedDataFetcher.save_money_flow_to_db(db, stock_code, df)
            flows = db.query(MoneyFlow).filter(
                MoneyFlow.stock_code == stock_code
            ).order_by(MoneyFlow.trade_date.desc()).limit(days).all()
    
    return {
        "stock_code": stock_code,
        "stock_name": stock.name,
        "count": len(flows),
        "data": [{
            "date": f.trade_date.strftime("%Y-%m-%d"),
            "main_net_inflow": f.main_net_inflow,
            "main_net_inflow_pct": f.main_net_inflow_pct,
            "super_large_net_inflow": f.super_large_net_inflow,
            "large_net_inflow": f.large_net_inflow,
            "medium_net_inflow": f.medium_net_inflow,
            "small_net_inflow": f.small_net_inflow,
        } for f in reversed(flows)]
    }


@router.post("/money-flow/{stock_code}/sync")
def sync_money_flow(stock_code: str, days: int = 30, db: Session = Depends(get_db)):
    """同步资金流向数据"""
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    df = EnhancedDataFetcher.fetch_money_flow(stock_code, days)
    if df.empty:
        return {"success": False, "message": "获取数据失败"}
    
    count = EnhancedDataFetcher.save_money_flow_to_db(db, stock_code, df)
    return {"success": True, "count": count, "message": f"同步 {count} 条数据"}


# ==================== 板块数据 ====================

@router.get("/sectors/{stock_code}")
def get_stock_sectors(stock_code: str, db: Session = Depends(get_db)):
    """获取股票所属板块"""
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    sectors = db.query(StockSector).filter(
        StockSector.stock_code == stock_code
    ).all()
    
    # 如果没有，实时获取
    if not sectors:
        sector_data = EnhancedDataFetcher.fetch_stock_sectors(stock_code)
        count = EnhancedDataFetcher.save_stock_sectors_to_db(db, stock_code, sector_data)
        sectors = db.query(StockSector).filter(
            StockSector.stock_code == stock_code
        ).all()
    
    # 按类型分组
    result = {"industry": [], "concept": []}
    for s in sectors:
        if s.sector_type == "industry":
            result["industry"].append(s.sector_name)
        elif s.sector_type == "concept":
            result["concept"].append(s.sector_name)
    
    return {
        "stock_code": stock_code,
        "stock_name": stock.name,
        "sectors": result
    }


@router.post("/sectors/{stock_code}/sync")
def sync_stock_sectors(stock_code: str, db: Session = Depends(get_db)):
    """同步股票板块数据"""
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    sectors = EnhancedDataFetcher.fetch_stock_sectors(stock_code)
    count = EnhancedDataFetcher.save_stock_sectors_to_db(db, stock_code, sectors)
    return {"success": True, "count": count, "message": f"同步 {count} 个板块"}


# ==================== 龙虎榜 ====================

@router.get("/dragon-tiger")
def get_dragon_tiger(
    stock_code: Optional[str] = None,
    days: int = Query(5, ge=1, le=30),
    db: Session = Depends(get_db)
):
    """
    获取龙虎榜数据
    
    Args:
        stock_code: 股票代码（可选，不传则返回全部）
        days: 查询天数
    """
    query = db.query(DragonTigerList)
    
    if stock_code:
        query = query.filter(DragonTigerList.stock_code == stock_code)
    
    start_date = date.today() - timedelta(days=days)
    query = query.filter(DragonTigerList.trade_date >= start_date)
    
    records = query.order_by(DragonTigerList.trade_date.desc()).limit(100).all()
    
    return {
        "count": len(records),
        "data": [{
            "stock_code": r.stock_code,
            "stock_name": r.stock_name,
            "date": r.trade_date.strftime("%Y-%m-%d"),
            "change_pct": r.change_pct,
            "reason": r.reason,
            "net_buy_value": r.net_buy_value,
            "buy_value": r.buy_value,
            "sell_value": r.sell_value,
            "buyer1_name": r.buyer1_name,
            "buyer1_value": r.buyer1_value,
            "seller1_name": r.seller1_name,
            "seller1_value": r.seller1_value,
        } for r in records]
    }


@router.post("/dragon-tiger/sync")
def sync_dragon_tiger(days: int = 5, db: Session = Depends(get_db)):
    """同步龙虎榜数据"""
    df = EnhancedDataFetcher.fetch_dragon_tiger(days=days)
    if df.empty:
        return {"success": False, "message": "获取数据失败"}
    
    count = EnhancedDataFetcher.save_dragon_tiger_to_db(db, df)
    return {"success": True, "count": count, "message": f"同步 {count} 条龙虎榜数据"}


# ==================== 综合同步 ====================

@router.post("/sync/{stock_code}")
def sync_all_enhanced(stock_code: str, db: Session = Depends(get_db)):
    """同步某只股票的所有增强数据"""
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    result = EnhancedDataFetcher.sync_enhanced_data(db, stock_code)
    return {
        "success": True,
        "stock_code": stock_code,
        "money_flow": result["money_flow"],
        "sectors": result["sectors"],
        "financial": result["financial"],
        "quote": result["quote"],
        "message": f"资金流向: {result['money_flow']}条, 板块: {result['sectors']}个"
    }


@router.post("/sync-all")
def sync_all_stocks_enhanced(db: Session = Depends(get_db)):
    """同步所有股票的增强数据"""
    stocks = db.query(Stock).filter(Stock.status == "active").all()
    results = []
    
    for stock in stocks:
        result = EnhancedDataFetcher.sync_enhanced_data(db, stock.code)
        results.append({
            "stock_code": stock.code,
            "stock_name": stock.name,
            **result
        })
    
    return {
        "total": len(stocks),
        "results": results
    }


# ==================== 实时行情 ====================

@router.get("/quote/{stock_code}")
def get_realtime_quote(stock_code: str):
    """获取实时行情"""
    quote = EnhancedDataFetcher.fetch_realtime_quote(stock_code)
    if not quote:
        raise HTTPException(status_code=404, detail="获取行情失败")
    return quote


# ==================== 财务指标 ====================

@router.get("/financial/{stock_code}")
def get_financial(stock_code: str):
    """获取财务指标"""
    financial = EnhancedDataFetcher.fetch_financial_indicator(stock_code)
    if not financial:
        raise HTTPException(status_code=404, detail="获取财务数据失败")
    return {
        "stock_code": stock_code,
        **financial
    }
