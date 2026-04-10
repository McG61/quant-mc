"""
K线数据 API
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, timedelta
from app.database import get_db
from app.models import DailyKline, Stock

router = APIRouter(prefix="/klines", tags=["klines"])


@router.get("/{stock_code}")
def get_klines(
    stock_code: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    """
    获取股票K线数据
    
    Args:
        stock_code: 股票代码
        start_date: 起始日期
        end_date: 结束日期
        limit: 返回条数限制
    """
    # 检查股票是否存在
    stock = db.query(Stock).filter(Stock.code == stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    # 构建查询
    query = db.query(DailyKline).filter(DailyKline.stock_code == stock_code)
    
    if start_date:
        query = query.filter(DailyKline.trade_date >= start_date)
    if end_date:
        query = query.filter(DailyKline.trade_date <= end_date)
    
    klines = query.order_by(DailyKline.trade_date.desc()).limit(limit).all()
    
    if not klines:
        return {
            "stock_code": stock_code,
            "stock_name": stock.name,
            "count": 0,
            "data": []
        }
    
    # 按日期升序排列（图表需要）
    klines = list(reversed(klines))
    
    return {
        "stock_code": stock_code,
        "stock_name": stock.name,
        "count": len(klines),
        "data": [{
            "date": k.trade_date.strftime("%Y-%m-%d"),
            "open": k.open,
            "high": k.high,
            "low": k.low,
            "close": k.close,
            "volume": k.volume,
            "amount": k.amount,
            "turnover_rate": k.turnover_rate
        } for k in klines]
    }


@router.get("/{stock_code}/indicators")
def get_indicators(
    stock_code: str,
    ma: Optional[str] = Query(None, description="均线周期，如 '5,10,20'"),
    macd: bool = Query(False, description="是否计算MACD"),
    rsi: Optional[int] = Query(None, description="RSI周期"),
    limit: int = Query(100, ge=30, le=500),
    db: Session = Depends(get_db)
):
    """
    获取K线数据 + 技术指标
    """
    import pandas as pd
    import numpy as np
    
    # 获取K线数据（先取最新的N条，再按日期升序排列用于计算指标）
    klines = db.query(DailyKline).filter(
        DailyKline.stock_code == stock_code
    ).order_by(DailyKline.trade_date.desc()).limit(limit).all()
    
    if not klines:
        raise HTTPException(status_code=404, detail="无K线数据")
    
    # 按日期升序排列（技术指标计算需要时间顺序）
    klines = list(reversed(klines))
    
    # 转为DataFrame计算指标
    df = pd.DataFrame([{
        "date": k.trade_date,
        "open": k.open,
        "high": k.high,
        "low": k.low,
        "close": k.close,
        "volume": k.volume
    } for k in klines])
    
    result_data = []
    
    for idx, row in df.iterrows():
        item = {
            "date": row["date"].strftime("%Y-%m-%d"),
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"]
        }
        
        # 计算均线
        if ma:
            ma_periods = [int(p) for p in ma.split(",")]
            for period in ma_periods:
                if idx >= period - 1:
                    ma_values = df["close"].iloc[idx-period+1:idx+1]
                    item[f"ma{period}"] = round(ma_values.mean(), 2)
        
        result_data.append(item)
    
    # 计算MACD
    if macd:
        ema12 = df["close"].ewm(span=12, adjust=False).mean()
        ema26 = df["close"].ewm(span=26, adjust=False).mean()
        dif = ema12 - ema26
        dea = dif.ewm(span=9, adjust=False).mean()
        macd_val = 2 * (dif - dea)
        
        for idx, item in enumerate(result_data):
            item["dif"] = round(dif.iloc[idx], 3)
            item["dea"] = round(dea.iloc[idx], 3)
            item["macd"] = round(macd_val.iloc[idx], 3)
    
    # 计算RSI
    if rsi:
        delta = df["close"].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=rsi).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=rsi).mean()
        rs = gain / loss
        rsi_values = 100 - (100 / (1 + rs))
        
        for idx, item in enumerate(result_data):
            if idx >= rsi:
                item["rsi"] = round(rsi_values.iloc[idx], 2)
    
    return {
        "stock_code": stock_code,
        "count": len(result_data),
        "data": result_data
    }
