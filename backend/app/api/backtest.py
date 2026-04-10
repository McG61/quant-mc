"""
回测 API
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import List, Optional
from app.database import get_db
from app.models import Stock, Strategy
from app.models.backtest import BacktestResult as BacktestResultModel
from app.services.backtest import BacktestEngine, BacktestResult
from pydantic import BaseModel

router = APIRouter(prefix="/backtest", tags=["backtest"])


class BacktestRequest(BaseModel):
    stock_code: str
    strategy_type: str
    params: dict = {}
    start_date: Optional[str] = None  # YYYY-MM-DD
    end_date: Optional[str] = None
    initial_capital: float = 100000
    strategy_name: Optional[str] = None
    save_result: bool = True  # 是否保存结果


class CompareRequest(BaseModel):
    stock_code: str
    strategies: List[dict]  # [{"name": "策略名", "type": "类型", "params": {...}}]
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class PortfolioRequest(BaseModel):
    stock_codes: List[str]
    strategy_type: str
    params: dict = {}
    start_date: Optional[str] = None
    end_date: Optional[str] = None


def save_backtest_result(db: Session, result: BacktestResult, request: BacktestRequest, start_date: date, end_date: date):
    """保存回测结果到数据库"""
    db_result = BacktestResultModel(
        stock_code=result.stock_code,
        stock_name=result.stock_name,
        strategy_type=request.strategy_type,
        strategy_params=request.params,
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        total_return=result.total_return,
        annual_return=result.annual_return,
        max_drawdown=result.max_drawdown,
        sharpe_ratio=result.sharpe_ratio,
        win_rate=result.win_rate,
        profit_loss_ratio=result.profit_loss_ratio,
        total_trades=result.total_trades,
        win_trades=result.win_trades,
        loss_trades=result.lose_trades,
        trades=result.trades[:500],  # 保存最近500条交易记录
        equity_curve=result.equity_curve
    )
    db.add(db_result)
    db.commit()
    db.refresh(db_result)
    return db_result


@router.post("/run")
def run_backtest(
    request: BacktestRequest,
    db: Session = Depends(get_db)
):
    """
    运行单只股票的回测
    
    返回详细的回测报告，包括收益指标、风险指标、交易记录和净值曲线
    """
    # 验证股票
    stock = db.query(Stock).filter(Stock.code == request.stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    # 解析日期
    end_date = date.today() if not request.end_date else date.fromisoformat(request.end_date)
    start_date = end_date - timedelta(days=365) if not request.start_date else date.fromisoformat(request.start_date)
    
    strategy_name = request.strategy_name or f"{request.strategy_type}策略"
    
    # 创建回测引擎
    engine = BacktestEngine(initial_capital=request.initial_capital)
    
    try:
        result = engine.run_backtest(
            db,
            request.stock_code,
            request.strategy_type,
            request.params,
            start_date,
            end_date,
            strategy_name
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回测失败: {str(e)}")
    
    # 保存结果
    saved_id = None
    if request.save_result:
        try:
            db_result = save_backtest_result(db, result, request, start_date, end_date)
            saved_id = db_result.id
        except Exception as e:
            print(f"⚠️ 保存回测结果失败: {e}")
    
    return {
        "success": True,
        "id": saved_id,
        "stock_code": result.stock_code,
        "stock_name": result.stock_name,
        "strategy_name": result.strategy_name,
        "period": {
            "start": start_date.strftime("%Y-%m-%d"),
            "end": end_date.strftime("%Y-%m-%d"),
            "days": (end_date - start_date).days
        },
        "initial_capital": request.initial_capital,
        "final_equity": result.equity_curve[-1]['equity'] if result.equity_curve else request.initial_capital,
        "metrics": {
            "total_return": result.total_return,
            "annual_return": result.annual_return,
            "benchmark_return": result.benchmark_return,
            "max_drawdown": result.max_drawdown,
            "volatility": result.volatility,
            "sharpe_ratio": result.sharpe_ratio,
            "sortino_ratio": result.sortino_ratio
        },
        "trading": {
            "total_trades": result.total_trades,
            "win_trades": result.win_trades,
            "lose_trades": result.lose_trades,
            "win_rate": result.win_rate,
            "profit_loss_ratio": result.profit_loss_ratio
        },
        "trades": result.trades[:100],  # 最多返回100条交易记录
        "equity_curve": result.equity_curve
    }


@router.post("/compare")
def compare_strategies(
    request: CompareRequest,
    db: Session = Depends(get_db)
):
    """
    比较多个策略在同一股票上的表现
    """
    # 验证股票
    stock = db.query(Stock).filter(Stock.code == request.stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="股票不存在")
    
    # 解析日期
    end_date = date.today() if not request.end_date else date.fromisoformat(request.end_date)
    start_date = end_date - timedelta(days=365) if not request.start_date else date.fromisoformat(request.start_date)
    
    # 运行比较
    engine = BacktestEngine()
    
    try:
        results = engine.compare_strategies(
            db,
            request.stock_code,
            request.strategies,
            start_date,
            end_date
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回测失败: {str(e)}")
    
    return {
        "success": True,
        "stock_code": request.stock_code,
        "stock_name": stock.name,
        "period": {
            "start": start_date.strftime("%Y-%m-%d"),
            "end": end_date.strftime("%Y-%m-%d")
        },
        "comparison": [{
            "strategy_name": r.strategy_name,
            "total_return": r.total_return,
            "annual_return": r.annual_return,
            "max_drawdown": r.max_drawdown,
            "sharpe_ratio": r.sharpe_ratio,
            "win_rate": r.win_rate,
            "total_trades": r.total_trades
        } for r in results]
    }


@router.post("/portfolio")
def backtest_portfolio(
    request: PortfolioRequest,
    db: Session = Depends(get_db)
):
    """
    组合回测 - 多只股票用同一策略
    """
    if not request.stock_codes:
        raise HTTPException(status_code=400, detail="股票列表不能为空")
    
    # 解析日期
    end_date = date.today() if not request.end_date else date.fromisoformat(request.end_date)
    start_date = end_date - timedelta(days=365) if not request.start_date else date.fromisoformat(request.start_date)
    
    # 运行回测
    engine = BacktestEngine()
    
    try:
        result = engine.backtest_portfolio(
            db,
            request.stock_codes,
            request.strategy_type,
            request.params,
            start_date,
            end_date
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回测失败: {str(e)}")
    
    return {
        "success": True,
        "period": {
            "start": start_date.strftime("%Y-%m-%d"),
            "end": end_date.strftime("%Y-%m-%d")
        },
        **result
    }


@router.get("/strategies")
def get_available_strategies():
    """
    获取可用的策略类型和参数说明
    """
    return {
        "strategies": [
            {
                "type": "ma_cross",
                "name": "均线金叉策略",
                "description": "短期均线上穿长期均线买入，下穿卖出",
                "params": {
                    "fast_period": {"type": "int", "default": 5, "description": "短期均线周期"},
                    "slow_period": {"type": "int", "default": 20, "description": "长期均线周期"}
                }
            },
            {
                "type": "macd",
                "name": "MACD策略",
                "description": "MACD金叉买入，死叉卖出",
                "params": {
                    "fast": {"type": "int", "default": 12, "description": "快线周期"},
                    "slow": {"type": "int", "default": 26, "description": "慢线周期"},
                    "signal": {"type": "int", "default": 9, "description": "信号线周期"}
                }
            },
            {
                "type": "rsi",
                "name": "RSI策略",
                "description": "RSI超卖买入，超买卖出",
                "params": {
                    "period": {"type": "int", "default": 14, "description": "RSI周期"},
                    "oversold": {"type": "int", "default": 30, "description": "超卖阈值"},
                    "overbought": {"type": "int", "default": 70, "description": "超买阈值"}
                }
            },
            {
                "type": "bollinger",
                "name": "布林带策略",
                "description": "价格突破上轨卖出，跌破下轨买入",
                "params": {
                    "period": {"type": "int", "default": 20, "description": "计算周期"},
                    "std_dev": {"type": "float", "default": 2.0, "description": "标准差倍数"},
                    "bandwidth_threshold": {"type": "float", "default": 0.1, "description": "带宽收窄阈值"}
                }
            },
            {
                "type": "kdj",
                "name": "KDJ随机指标",
                "description": "KDJ金叉买入，死叉卖出；J值超买超卖预警",
                "params": {
                    "n": {"type": "int", "default": 9, "description": "RSV周期"},
                    "m1": {"type": "int", "default": 3, "description": "K值平滑周期"},
                    "m2": {"type": "int", "default": 3, "description": "D值平滑周期"}
                }
            },
            {
                "type": "volume",
                "name": "量价策略",
                "description": "放量上涨买入，放量下跌卖出",
                "params": {
                    "volume_period": {"type": "int", "default": 20, "description": "均量周期"},
                    "volume_ratio_threshold": {"type": "float", "default": 2.0, "description": "放量阈值"},
                    "shrink_ratio": {"type": "float", "default": 0.5, "description": "缩量阈值"}
                }
            }
        ]
    }


@router.get("/history/{stock_code}")
def get_backtest_history(
    stock_code: str,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """
    获取回测历史记录
    """
    results = db.query(BacktestResultModel).filter(
        BacktestResultModel.stock_code == stock_code
    ).order_by(BacktestResultModel.created_at.desc()).limit(limit).all()
    
    return {
        "stock_code": stock_code,
        "history": [r.to_dict() for r in results]
    }


@router.get("/history")
def list_backtest_history(
    limit: int = Query(20, ge=1, le=100),
    strategy_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    获取所有回测历史记录
    """
    query = db.query(BacktestResultModel)
    
    if strategy_type:
        query = query.filter(BacktestResultModel.strategy_type == strategy_type)
    
    results = query.order_by(BacktestResultModel.created_at.desc()).limit(limit).all()
    
    return {
        "total": query.count(),
        "results": [r.to_dict() for r in results]
    }


@router.delete("/history/{result_id}")
def delete_backtest_result(
    result_id: int,
    db: Session = Depends(get_db)
):
    """
    删除回测结果
    """
    result = db.query(BacktestResultModel).filter(BacktestResultModel.id == result_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    
    db.delete(result)
    db.commit()
    
    return {"success": True, "message": "已删除"}
