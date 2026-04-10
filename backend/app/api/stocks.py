"""
股票管理 API

提供股票池的增删改查和数据同步功能。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app.models import Stock
from app.schemas import StockCreate, StockUpdate, StockResponse
from app.services import DataFetcher
from app.services.data_fetcher import get_exchange_by_code

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get(
    "/",
    response_model=List[StockResponse],
    summary="获取股票池列表",
    description="获取当前监控的所有股票列表，不包括已删除的股票。",
    responses={
        200: {
            "description": "成功返回股票列表",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "code": "000001",
                            "name": "平安银行",
                            "exchange": "SZ",
                            "status": "active",
                            "created_at": "2024-01-01T00:00:00",
                            "updated_at": "2024-01-10T12:00:00"
                        },
                        {
                            "code": "600519",
                            "name": "贵州茅台",
                            "exchange": "SH",
                            "status": "active",
                            "created_at": "2024-01-02T00:00:00",
                            "updated_at": "2024-01-10T12:00:00"
                        }
                    ]
                }
            }
        }
    }
)
def list_stocks(
    status: Optional[str] = Query(None, description="按状态筛选：active, paused, deleted"),
    db: Session = Depends(get_db)
):
    """获取股票池列表"""
    query = db.query(Stock)
    if status:
        query = query.filter(Stock.status == status)
    else:
        query = query.filter(Stock.status != "deleted")
    return query.all()


@router.get(
    "/{code}",
    response_model=StockResponse,
    summary="获取单只股票信息",
    description="根据股票代码获取详细信息。",
    responses={
        200: {
            "description": "成功返回股票信息",
            "content": {
                "application/json": {
                    "example": {
                        "code": "000001",
                        "name": "平安银行",
                        "exchange": "SZ",
                        "status": "active",
                        "created_at": "2024-01-01T00:00:00",
                        "updated_at": "2024-01-10T12:00:00"
                    }
                }
            }
        },
        404: {
            "description": "股票不存在",
            "content": {
                "application/json": {
                    "example": {"detail": "股票不存在"}
                }
            }
        }
    }
)
def get_stock(code: str, db: Session = Depends(get_db)):
    """获取单只股票信息"""
    stock = db.query(Stock).filter(Stock.code == code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    return stock


@router.post(
    "/",
    response_model=StockResponse,
    summary="添加股票到股票池",
    description="""
添加一只股票到监控池。
- 如果未提供股票名称，系统会自动获取
- 股票代码格式：6位数字，如 000001、600519
- 交易所：SZ（深圳）、SH（上海）
    """,
    responses={
        201: {
            "description": "成功添加股票",
            "content": {
                "application/json": {
                    "example": {
                        "code": "000001",
                        "name": "平安银行",
                        "exchange": "SZ",
                        "status": "active",
                        "created_at": "2024-01-10T12:00:00",
                        "updated_at": "2024-01-10T12:00:00"
                    }
                }
            }
        },
        400: {
            "description": "股票已存在",
            "content": {
                "application/json": {
                    "example": {"detail": "股票已存在"}
                }
            }
        }
    }
)
def create_stock(stock: StockCreate, db: Session = Depends(get_db)):
    """添加股票到股票池"""
    # 检查是否已存在
    existing = db.query(Stock).filter(Stock.code == stock.code).first()
    
    if existing:
        # 如果股票已被软删除，恢复它
        if existing.status == "deleted":
            existing.status = "active"
            # 获取股票信息
            try:
                info = DataFetcher.get_stock_info(stock.code)
                existing.name = info.get("name") or existing.name or f"股票{stock.code}"
                existing.exchange = info.get("exchange") or get_exchange_by_code(stock.code)
            except Exception:
                # 获取失败时，根据代码判断交易所
                if not existing.name:
                    existing.name = stock.name or f"股票{stock.code}"
                if not existing.exchange:
                    existing.exchange = get_exchange_by_code(stock.code)
            
            db.commit()
            db.refresh(existing)
            return existing
        else:
            # 股票已存在且未被删除
            raise HTTPException(status_code=400, detail="股票已存在")
    
    # 新股票，自动获取名称和交易所
    stock_name = stock.name
    stock_exchange = stock.exchange
    
    # 如果没有提供名称，尝试获取
    if not stock_name:
        try:
            info = DataFetcher.get_stock_info(stock.code)
            stock_name = info.get("name", "")
            stock_exchange = stock_exchange or info.get("exchange", "")
        except Exception:
            pass
    
    # 确保有名称
    if not stock_name:
        stock_name = f"股票{stock.code}"
    
    # 确保有交易所（根据代码自动判断）
    if not stock_exchange:
        stock_exchange = get_exchange_by_code(stock.code)
    
    # 创建股票
    db_stock = Stock(
        code=stock.code,
        name=stock_name,
        exchange=stock_exchange
    )
    db.add(db_stock)
    db.commit()
    db.refresh(db_stock)
    return db_stock


@router.patch(
    "/{code}",
    response_model=StockResponse,
    summary="更新股票信息",
    description="部分更新股票信息，只更新提供的字段。",
    responses={
        200: {
            "description": "成功更新股票",
            "content": {
                "application/json": {
                    "example": {
                        "code": "000001",
                        "name": "平安银行",
                        "exchange": "SZ",
                        "status": "paused",
                        "created_at": "2024-01-01T00:00:00",
                        "updated_at": "2024-01-10T14:00:00"
                    }
                }
            }
        },
        404: {
            "description": "股票不存在"
        }
    }
)
def update_stock(code: str, stock: StockUpdate, db: Session = Depends(get_db)):
    """更新股票信息"""
    db_stock = db.query(Stock).filter(Stock.code == code).first()
    if not db_stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    for key, value in stock.model_dump(exclude_unset=True).items():
        setattr(db_stock, key, value)
    
    db.commit()
    db.refresh(db_stock)
    return db_stock


@router.delete(
    "/{code}",
    summary="删除股票",
    description="软删除股票，从监控池移除但保留历史数据。",
    responses={
        200: {
            "description": "成功删除",
            "content": {
                "application/json": {
                    "example": {"message": "删除成功"}
                }
            }
        },
        404: {
            "description": "股票不存在"
        }
    }
)
def delete_stock(code: str, db: Session = Depends(get_db)):
    """删除股票（软删除）"""
    db_stock = db.query(Stock).filter(Stock.code == code).first()
    if not db_stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    db_stock.status = "deleted"
    db.commit()
    return {"message": "删除成功", "code": code}


@router.post(
    "/{code}/sync",
    summary="同步单只股票数据",
    description="""
同步股票的最新数据：
- 日K线数据
- 资金流向数据
- 龙虎榜数据（如有）
    """,
    responses={
        200: {
            "description": "同步结果",
            "content": {
                "application/json": {
                    "example": {
                        "code": "000001",
                        "klines": 100,
                        "money_flow": 30,
                        "status": "success"
                    }
                }
            }
        }
    }
)
def sync_stock_data(code: str, db: Session = Depends(get_db)):
    """同步股票数据"""
    stock = db.query(Stock).filter(Stock.code == code).first()
    if not stock:
        # 如果股票不在池中，先添加
        try:
            info = DataFetcher.get_stock_info(code)
            stock = Stock(code=code, name=info.get("name", ""), exchange=info.get("exchange", ""))
        except Exception:
            stock = Stock(code=code, name=f"股票{code}", exchange="")
        db.add(stock)
        db.commit()
    
    result = DataFetcher.sync_stock_data(db, code)
    return {"code": code, **result}


@router.post(
    "/sync-all",
    summary="同步所有股票数据",
    description="批量同步股票池中所有活跃股票的数据。",
    responses={
        200: {
            "description": "批量同步结果",
            "content": {
                "application/json": {
                    "example": {
                        "total": 10,
                        "results": [
                            {"code": "000001", "name": "平安银行", "klines": 100, "status": "success"},
                            {"code": "600519", "name": "贵州茅台", "klines": 100, "status": "success"}
                        ]
                    }
                }
            }
        }
    }
)
def sync_all_stocks(db: Session = Depends(get_db)):
    """同步所有股票数据"""
    stocks = db.query(Stock).filter(Stock.status == "active").all()
    results = []
    
    for stock in stocks:
        result = DataFetcher.sync_stock_data(db, stock.code)
        results.append({"code": stock.code, "name": stock.name, **result})
    
    return {"total": len(stocks), "results": results}
