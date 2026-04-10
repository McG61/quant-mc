from fastapi import APIRouter
from app.api.stocks import router as stocks_router
from app.api.strategies import router as strategies_router
from app.api.signals import router as signals_router
from app.api.klines import router as klines_router
from app.api.enhanced import router as enhanced_router
from app.api.enhanced_signals import router as enhanced_signals_router
from app.api.backtest import router as backtest_router
from app.api.notifications import router as notifications_router
from app.api.portfolio import router as portfolio_router
from app.api.signal_actions import router as signal_actions_router
from app.api.monitor import router as monitor_router

api_router = APIRouter()
api_router.include_router(stocks_router)
api_router.include_router(strategies_router)
api_router.include_router(signals_router)
api_router.include_router(klines_router)
api_router.include_router(enhanced_router)
api_router.include_router(enhanced_signals_router)
api_router.include_router(backtest_router)
api_router.include_router(notifications_router)
api_router.include_router(portfolio_router)
api_router.include_router(signal_actions_router)
api_router.include_router(monitor_router)
