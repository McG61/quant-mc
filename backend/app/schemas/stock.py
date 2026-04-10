from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class StockBase(BaseModel):
    code: str
    name: Optional[str] = None
    exchange: Optional[str] = None


class StockCreate(StockBase):
    pass


class StockUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None


class StockResponse(StockBase):
    status: str = "active"
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
