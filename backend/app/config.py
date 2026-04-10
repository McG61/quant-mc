from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    # 应用
    app_name: str = "QuantMC API"
    debug: bool = False
    environment: str = "development"  # development/production
    
    # 数据库 - 云部署使用 DATA_DIR 环境变量
    database_url: Optional[str] = None
    
    @property
    def effective_database_url(self) -> str:
        """获取有效的数据库 URL"""
        if self.database_url:
            return self.database_url
        
        # 云部署：使用持久化卷
        data_dir = os.environ.get("DATA_DIR", "/app/data")
        os.makedirs(data_dir, exist_ok=True)
        return f"sqlite:///{data_dir}/quant.db"
    
    # 通知配置
    feishu_webhook_url: Optional[str] = None
    wecom_webhook_url: Optional[str] = None
    dingtalk_webhook_url: Optional[str] = None
    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    serverchan_key: Optional[str] = None
    
    # 邮件通知
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    email_from: Optional[str] = None
    email_to: Optional[str] = None
    
    # 调度
    schedule_market_close: str = "15:30"
    
    # API 配置
    api_prefix: str = "/api"
    cors_origins: str = "*"  # 逗号分隔的允许域名
    
    @property
    def cors_origins_list(self) -> list:
        """获取 CORS 允许列表"""
        if self.cors_origins == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",")]
    
    # 外部 API（数据源）
    akshare_token: Optional[str] = None
    tushare_token: Optional[str] = None
    
    # 监控配置
    monitor_enabled: bool = True
    monitor_check_interval: int = 5  # 分钟
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
