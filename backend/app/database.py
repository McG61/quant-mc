from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool
from app.config import settings
import os

# 获取数据库 URL
database_url = settings.effective_database_url

# SQLite 特殊配置
is_sqlite = database_url.startswith("sqlite")

engine_kwargs = {}
if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
    engine_kwargs["poolclass"] = StaticPool  # 云部署稳定性

engine = create_engine(database_url, **engine_kwargs)

# SQLite 性能优化
if is_sqlite:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")  # 写前日志，提升并发
        cursor.execute("PRAGMA synchronous=NORMAL")  # 平衡性能和安全
        cursor.execute("PRAGMA cache_size=10000")  # 增大缓存
        cursor.execute("PRAGMA busy_timeout=30000")  # 30秒超时
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """依赖注入：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库表"""
    from app.models import (
        stock, strategy, signal, kline, 
        enhanced, backtest, portfolio, 
        monitor, notification
    )  # noqa: F401
    Base.metadata.create_all(bind=engine)


def ensure_data_dir():
    """确保数据目录存在"""
    data_dir = os.environ.get("DATA_DIR", "/app/data")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir
