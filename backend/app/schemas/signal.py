from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class SignalBase(BaseModel):
    stock_code: str
    strategy_id: int
    signal_type: str
    price: float
    reason: Optional[str] = None


class SignalCreate(SignalBase):
    pass


class SignalResponse(SignalBase):
    id: int
    status: str = "pending"
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
