from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class StrategyBase(BaseModel):
    name: str
    type: str
    params: Optional[str] = "{}"
    description: Optional[str] = None


class StrategyCreate(StrategyBase):
    pass


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    params: Optional[str] = None
    enabled: Optional[bool] = None


class StrategyResponse(StrategyBase):
    id: int
    enabled: bool = True
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class StockStrategyCreate(BaseModel):
    stock_code: str
    strategy_id: int


class StockStrategyResponse(BaseModel):
    id: int
    stock_code: str
    strategy_id: int
    enabled: bool
    
    class Config:
        from_attributes = True
