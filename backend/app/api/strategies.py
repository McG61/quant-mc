"""
策略管理 API
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import json
from app.database import get_db
from app.models import Strategy, StockStrategy
from app.schemas import (
    StrategyCreate, StrategyUpdate, StrategyResponse,
    StockStrategyCreate, StockStrategyResponse
)

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("/", response_model=List[StrategyResponse])
def list_strategies(db: Session = Depends(get_db)):
    """获取所有策略"""
    return db.query(Strategy).all()


@router.get("/{strategy_id}", response_model=StrategyResponse)
def get_strategy(strategy_id: int, db: Session = Depends(get_db)):
    """获取单个策略详情"""
    strategy = db.query(Strategy).filter(Strategy.id == strategy_id).first()
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")
    return strategy


@router.post("/", response_model=StrategyResponse)
def create_strategy(strategy: StrategyCreate, db: Session = Depends(get_db)):
    """创建策略"""
    db_strategy = Strategy(**strategy.model_dump())
    db.add(db_strategy)
    db.commit()
    db.refresh(db_strategy)
    return db_strategy


@router.patch("/{strategy_id}", response_model=StrategyResponse)
def update_strategy(strategy_id: int, strategy: StrategyUpdate, db: Session = Depends(get_db)):
    """更新策略"""
    db_strategy = db.query(Strategy).filter(Strategy.id == strategy_id).first()
    if not db_strategy:
        raise HTTPException(status_code=404, detail="策略不存在")
    
    for key, value in strategy.model_dump(exclude_unset=True).items():
        setattr(db_strategy, key, value)
    
    db.commit()
    db.refresh(db_strategy)
    return db_strategy


@router.delete("/{strategy_id}")
def delete_strategy(strategy_id: int, db: Session = Depends(get_db)):
    """删除策略"""
    db_strategy = db.query(Strategy).filter(Strategy.id == strategy_id).first()
    if not db_strategy:
        raise HTTPException(status_code=404, detail="策略不存在")
    
    db.delete(db_strategy)
    db.commit()
    return {"message": "删除成功"}


# === 股票-策略订阅关系 ===

@router.post("/subscribe", response_model=StockStrategyResponse)
def subscribe_strategy(sub: StockStrategyCreate, db: Session = Depends(get_db)):
    """为股票订阅策略"""
    # 检查是否已订阅
    existing = db.query(StockStrategy).filter(
        StockStrategy.stock_code == sub.stock_code,
        StockStrategy.strategy_id == sub.strategy_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="已订阅该策略")
    
    db_sub = StockStrategy(**sub.model_dump())
    db.add(db_sub)
    db.commit()
    db.refresh(db_sub)
    return db_sub


@router.delete("/subscribe")
def unsubscribe_strategy(stock_code: str, strategy_id: int, db: Session = Depends(get_db)):
    """取消股票的策略订阅"""
    db_sub = db.query(StockStrategy).filter(
        StockStrategy.stock_code == stock_code,
        StockStrategy.strategy_id == strategy_id
    ).first()
    
    if not db_sub:
        raise HTTPException(status_code=404, detail="订阅关系不存在")
    
    db.delete(db_sub)
    db.commit()
    return {"message": "取消订阅成功"}


@router.get("/stock/{stock_code}/subscriptions", response_model=List[StockStrategyResponse])
def get_stock_subscriptions(stock_code: str, db: Session = Depends(get_db)):
    """获取股票订阅的所有策略"""
    return db.query(StockStrategy).filter(
        StockStrategy.stock_code == stock_code,
        StockStrategy.enabled == True
    ).all()
