"""
QuantMC API - A股量化交易助手

提供股票监控、策略信号、回测分析等功能。
"""
import os
import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from sentry_sdk.integrations.fastapi import FastApiIntegration

from app.config import settings
from app.database import init_db
from app.api import api_router
from app.scheduler import init_scheduler, shutdown_scheduler

# API 元数据
API_VERSION = "1.0.0"
API_DESCRIPTION = """
## QuantMC API

A股量化交易助手，提供以下核心功能：

### 📊 股票管理
- 股票池增删改查
- K线数据同步
- 资金流向追踪

### 📈 策略分析
- MA均线策略
- MACD策略
- RSI策略
- 自定义策略支持

### 🔔 信号通知
- 实时交易信号
- 多渠道通知（飞书、企业微信、钉钉）
- 信号确认管理

### 🧪 回测分析
- 历史数据回测
- 多策略对比
- 组合回测
- 收益风险评估

### 🐉 龙虎榜
- 龙虎榜数据追踪
- 主力资金分析
- 异动股票监控
"""

# 初始化 Sentry（如果配置了 DSN）
SENTRY_DSN = os.getenv("SENTRY_DSN")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.getenv("ENVIRONMENT", "development"),
        traces_sample_rate=0.1,  # 10% 的请求追踪
        profiles_sample_rate=0.1,
        integrations=[FastApiIntegration()],
    )
    print("✅ Sentry 初始化完成")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期"""
    # 启动时初始化数据库
    init_db()
    print("✅ 数据库初始化完成")
    
    # 启动调度器
    init_scheduler()
    
    # 初始化默认策略
    from app.database import SessionLocal
    from app.models import Strategy
    
    db = SessionLocal()
    try:
        # 检查是否有策略
        count = db.query(Strategy).count()
        if count == 0:
            # 添加默认策略
            default_strategies = [
                Strategy(
                    name="MA均线金叉(5/20)",
                    type="ma_cross",
                    params='{"fast_period": 5, "slow_period": 20}',
                    description="5日均线上穿20日均线买入，下穿卖出"
                ),
                Strategy(
                    name="MACD金叉死叉",
                    type="macd",
                    params='{"fast": 12, "slow": 26, "signal": 9}',
                    description="DIF上穿DEA买入，下穿卖出"
                ),
                Strategy(
                    name="RSI超买超卖",
                    type="rsi",
                    params='{"period": 14, "oversold": 30, "overbought": 70}',
                    description="RSI低于30超卖反弹买入，高于70超买回落卖出"
                ),
                Strategy(
                    name="布林带突破",
                    type="bollinger",
                    params='{"period": 20, "std_dev": 2.0}',
                    description="价格突破布林带上轨卖出，跌破下轨买入"
                ),
                Strategy(
                    name="KDJ随机指标",
                    type="kdj",
                    params='{"n": 9, "m1": 3, "m2": 3}',
                    description="KDJ金叉买入，死叉卖出；J值超买超卖预警"
                ),
                Strategy(
                    name="量价分析",
                    type="volume",
                    params='{"volume_period": 20, "volume_ratio_threshold": 2.0}',
                    description="放量上涨买入，放量下跌卖出"
                ),
            ]
            db.add_all(default_strategies)
            db.commit()
            print("✅ 默认策略初始化完成")
    finally:
        db.close()
    
    yield
    
    # 关闭时清理
    shutdown_scheduler()
    print("👋 QuantMC API 关闭")


app = FastAPI(
    title="QuantMC API",
    description=API_DESCRIPTION,
    version=API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "QuantMC Team",
        "email": "support@quantmc.example.com",
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT",
    },
    servers=[
        {
            "url": "http://localhost:8000",
            "description": "开发环境",
        },
        {
            "url": "https://api.quantmc.example.com",
            "description": "生产环境",
        },
    ],
    openapi_tags=[
        {
            "name": "stocks",
            "description": "股票管理 - 股票池的增删改查和数据同步",
        },
        {
            "name": "strategies",
            "description": "策略管理 - 交易策略的配置和订阅",
        },
        {
            "name": "signals",
            "description": "信号管理 - 交易信号的生成和通知",
        },
        {
            "name": "backtest",
            "description": "回测分析 - 历史数据策略回测",
        },
        {
            "name": "klines",
            "description": "K线数据 - 历史行情数据查询",
        },
        {
            "name": "enhanced",
            "description": "增强数据 - 资金流向、龙虎榜、板块数据",
        },
    ],
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_router, prefix="/api")


@app.get(
    "/",
    summary="API 根路径",
    description="返回 API 基本信息",
    tags=["root"]
)
def root():
    """API 基本信息"""
    return {
        "name": "QuantMC API",
        "version": API_VERSION,
        "description": "A股量化交易助手",
        "docs": "/docs",
        "redoc": "/redoc",
        "status": "running"
    }


@app.get(
    "/health",
    summary="健康检查",
    description="检查服务是否正常运行",
    tags=["root"],
    responses={
        200: {
            "description": "服务正常",
            "content": {
                "application/json": {
                    "example": {
                        "status": "ok",
                        "version": "1.0.0",
                        "timestamp": "2024-01-10T12:00:00Z"
                    }
                }
            }
        }
    }
)
def health():
    """健康检查"""
    from datetime import datetime
    return {
        "status": "ok",
        "version": API_VERSION,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@app.get(
    "/api",
    summary="API 端点列表",
    description="返回所有可用的 API 端点",
    tags=["root"]
)
def api_endpoints():
    """API 端点列表"""
    return {
        "endpoints": {
            "stocks": "/api/stocks - 股票管理",
            "strategies": "/api/strategies - 策略管理",
            "signals": "/api/signals - 信号管理",
            "backtest": "/api/backtest - 回测分析",
            "klines": "/api/klines - K线数据",
            "enhanced": "/api/enhanced - 增强数据",
            "notifications": "/api/notifications - 通知配置",
        },
        "docs": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json",
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
