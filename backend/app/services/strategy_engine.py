"""
策略引擎 - 技术分析策略实现
支持多种技术指标策略：MA、MACD、RSI、布林带、KDJ等
"""
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional
from abc import ABC, abstractmethod


class BaseStrategy(ABC):
    """策略基类"""
    
    name: str = "base"
    
    @abstractmethod
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        分析数据，返回信号
        
        Returns:
            {
                "signal": "buy" | "sell" | "hold",
                "price": float,
                "reason": str,
                "indicators": dict  # 指标值
            }
        """
        pass


class MAStrategy(BaseStrategy):
    """均线交叉策略"""
    
    name = "ma_cross"
    
    def __init__(self, fast_period: int = 5, slow_period: int = 20):
        self.fast_period = fast_period
        self.slow_period = slow_period
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析均线交叉信号"""
        if len(df) < self.slow_period + 2:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        # 计算均线
        df = df.copy()
        df['ma_fast'] = df['close'].rolling(self.fast_period).mean()
        df['ma_slow'] = df['close'].rolling(self.slow_period).mean()
        
        # 昨天和今天的数据
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        signal = "hold"
        reason = ""
        
        # 金叉：快线从下穿上慢线
        if yesterday['ma_fast'] <= yesterday['ma_slow'] and today['ma_fast'] > today['ma_slow']:
            signal = "buy"
            reason = f"MA金叉：MA{self.fast_period}({today['ma_fast']:.2f}) 上穿 MA{self.slow_period}({today['ma_slow']:.2f})"
        
        # 死叉：快线从上穿下慢线
        elif yesterday['ma_fast'] >= yesterday['ma_slow'] and today['ma_fast'] < today['ma_slow']:
            signal = "sell"
            reason = f"MA死叉：MA{self.fast_period}({today['ma_fast']:.2f}) 下穿 MA{self.slow_period}({today['ma_slow']:.2f})"
        
        return {
            "signal": signal,
            "price": today['close'],
            "reason": reason,
            "indicators": {
                "ma_fast": round(today['ma_fast'], 2),
                "ma_slow": round(today['ma_slow'], 2)
            }
        }


class MACDStrategy(BaseStrategy):
    """MACD策略"""
    
    name = "macd"
    
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        self.fast = fast
        self.slow = slow
        self.signal_period = signal
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析MACD信号"""
        if len(df) < self.slow + self.signal_period + 2:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        df = df.copy()
        
        # 计算MACD
        ema_fast = df['close'].ewm(span=self.fast, adjust=False).mean()
        ema_slow = df['close'].ewm(span=self.slow, adjust=False).mean()
        df['dif'] = ema_fast - ema_slow
        df['dea'] = df['dif'].ewm(span=self.signal_period, adjust=False).mean()
        df['macd'] = 2 * (df['dif'] - df['dea'])
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        signal = "hold"
        reason = ""
        
        # DIF上穿DEA（金叉）
        if yesterday['dif'] <= yesterday['dea'] and today['dif'] > today['dea']:
            if today['macd'] > 0:
                signal = "buy"
                reason = f"MACD金叉（零轴上）：DIF({today['dif']:.3f}) 上穿 DEA({today['dea']:.3f})"
            else:
                signal = "buy"
                reason = f"MACD金叉（零轴下）：DIF({today['dif']:.3f}) 上穿 DEA({today['dea']:.3f})，注意趋势"
        
        # DIF下穿DEA（死叉）
        elif yesterday['dif'] >= yesterday['dea'] and today['dif'] < today['dea']:
            signal = "sell"
            reason = f"MACD死叉：DIF({today['dif']:.3f}) 下穿 DEA({today['dea']:.3f})"
        
        return {
            "signal": signal,
            "price": today['close'],
            "reason": reason,
            "indicators": {
                "dif": round(today['dif'], 3),
                "dea": round(today['dea'], 3),
                "macd": round(today['macd'], 3)
            }
        }


class RSIStrategy(BaseStrategy):
    """RSI超买超卖策略"""
    
    name = "rsi"
    
    def __init__(self, period: int = 14, oversold: float = 30, overbought: float = 70):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析RSI信号"""
        if len(df) < self.period + 2:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        df = df.copy()
        
        # 计算RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.period).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        rsi_value = today['rsi']
        
        signal = "hold"
        reason = ""
        
        # 超卖区反弹
        if yesterday['rsi'] < self.oversold and rsi_value >= self.oversold:
            signal = "buy"
            reason = f"RSI超卖反弹：RSI从 {yesterday['rsi']:.1f} 反弹至 {rsi_value:.1f}"
        
        # 超买区回落
        elif yesterday['rsi'] > self.overbought and rsi_value <= self.overbought:
            signal = "sell"
            reason = f"RSI超买回落：RSI从 {yesterday['rsi']:.1f} 回落至 {rsi_value:.1f}"
        
        return {
            "signal": signal,
            "price": today['close'],
            "reason": reason,
            "indicators": {
                "rsi": round(rsi_value, 2)
            }
        }


class BollingerBandsStrategy(BaseStrategy):
    """
    布林带策略
    
    策略逻辑：
    1. 价格跌破下轨，可能超卖，买入信号
    2. 价格突破上轨，可能超买，卖出信号
    3. 价格从中轨下方突破中轨，买入信号
    4. 价格从中轨上方跌破中轨，卖出信号
    5. 布林带收窄（带宽变小），预示变盘
    """
    
    name = "bollinger"
    
    def __init__(
        self, 
        period: int = 20, 
        std_dev: float = 2.0,
        bandwidth_threshold: float = 0.1  # 布林带收窄阈值（带宽/价格 < 该值）
    ):
        self.period = period
        self.std_dev = std_dev
        self.bandwidth_threshold = bandwidth_threshold
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析布林带信号"""
        if len(df) < self.period + 2:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        df = df.copy()
        
        # 计算布林带
        df['middle'] = df['close'].rolling(window=self.period).mean()
        df['std'] = df['close'].rolling(window=self.period).std()
        df['upper'] = df['middle'] + self.std_dev * df['std']
        df['lower'] = df['middle'] - self.std_dev * df['std']
        df['bandwidth'] = (df['upper'] - df['lower']) / df['middle']  # 布林带带宽
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        signal = "hold"
        reason = ""
        
        close = today['close']
        upper = today['upper']
        lower = today['lower']
        middle = today['middle']
        bandwidth = today['bandwidth']
        
        prev_close = yesterday['close']
        prev_upper = yesterday['upper']
        prev_lower = yesterday['lower']
        prev_middle = yesterday['middle']
        prev_bandwidth = yesterday['bandwidth']
        
        # 信号判断
        # 1. 价格跌破下轨后反弹
        if prev_close <= prev_lower and close > lower:
            signal = "buy"
            reason = f"布林带下轨反弹：价格从 {prev_close:.2f} 反弹至 {close:.2f}，下轨 {lower:.2f}"
        
        # 2. 价格突破上轨后回落
        elif prev_close >= prev_upper and close < upper:
            signal = "sell"
            reason = f"布林带上轨回落：价格从 {prev_close:.2f} 回落至 {close:.2f}，上轨 {upper:.2f}"
        
        # 3. 价格从中轨下方突破中轨
        elif prev_close <= prev_middle and close > middle:
            signal = "buy"
            reason = f"突破布林带中轨：价格 {close:.2f} 上穿中轨 {middle:.2f}"
        
        # 4. 价格从中轨上方跌破中轨
        elif prev_close >= prev_middle and close < middle:
            signal = "sell"
            reason = f"跌破布林带中轨：价格 {close:.2f} 下穿中轨 {middle:.2f}"
        
        # 5. 布林带收窄（带宽变小），提示变盘
        elif bandwidth < self.bandwidth_threshold and prev_bandwidth < self.bandwidth_threshold:
            # 连续两天带宽都很窄，提示变盘
            reason = f"布林带收窄：带宽 {bandwidth:.2%}，注意变盘信号"
        
        return {
            "signal": signal,
            "price": close,
            "reason": reason,
            "indicators": {
                "upper": round(upper, 2),
                "middle": round(middle, 2),
                "lower": round(lower, 2),
                "bandwidth": round(bandwidth, 4),
                "percent_b": round((close - lower) / (upper - lower), 4) if upper != lower else 0  # %B指标
            }
        }


class KDJStrategy(BaseStrategy):
    """
    KDJ 随机指标策略
    
    策略逻辑：
    1. K线从下向上穿过D线，且J线也向上，金叉买入信号
    2. K线从上向下穿过D线，且J线也向下，死叉卖出信号
    3. J值 < 10 超卖区，买入信号
    4. J值 > 100 超买区，卖出信号
    5. KDJ 在低位（< 20）金叉，强烈买入
    6. KDJ 在高位（> 80）死叉，强烈卖出
    """
    
    name = "kdj"
    
    def __init__(
        self, 
        n: int = 9, 
        m1: int = 3, 
        m2: int = 3,
        oversold: float = 20,
        overbought: float = 80,
        j_oversold: float = 10,
        j_overbought: float = 100
    ):
        """
        Args:
            n: RSV 计算周期
            m1: K 值平滑周期
            m2: D 值平滑周期
            oversold: K/D 超卖阈值
            overbought: K/D 超买阈值
            j_oversold: J 值超卖阈值
            j_overbought: J 值超买阈值
        """
        self.n = n
        self.m1 = m1
        self.m2 = m2
        self.oversold = oversold
        self.overbought = overbought
        self.j_oversold = j_oversold
        self.j_overbought = j_overbought
    
    def _calculate_kdj(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算 KDJ 指标"""
        # 计算 RSV（未成熟随机值）
        low_n = df['low'].rolling(window=self.n, min_periods=1).min()
        high_n = df['high'].rolling(window=self.n, min_periods=1).max()
        
        rsv = (df['close'] - low_n) / (high_n - low_n) * 100
        rsv = rsv.fillna(50)  # 处理除零情况
        
        # 计算 K、D、J
        # K = (2/3) * 前一日K + (1/3) * 今日RSV
        # D = (2/3) * 前一日D + (1/3) * 今日K
        # J = 3 * K - 2 * D
        
        df['k'] = rsv.ewm(alpha=1/self.m1, adjust=False).mean()
        df['d'] = df['k'].ewm(alpha=1/self.m2, adjust=False).mean()
        df['j'] = 3 * df['k'] - 2 * df['d']
        
        return df
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析 KDJ 信号"""
        if len(df) < self.n + 5:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        df = df.copy()
        df = self._calculate_kdj(df)
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        k = today['k']
        d = today['d']
        j = today['j']
        
        prev_k = yesterday['k']
        prev_d = yesterday['d']
        prev_j = yesterday['j']
        
        signal = "hold"
        reason = ""
        strength = 1  # 信号强度
        
        # 1. K线从下向上穿过D线（金叉）
        if prev_k <= prev_d and k > d:
            if j > prev_j:  # J线也向上
                if k < self.oversold and d < self.oversold:
                    # 低位金叉，强烈买入
                    signal = "buy"
                    strength = 2
                    reason = f"KDJ低位金叉：K({k:.1f}) 上穿 D({d:.1f})，J={j:.1f}，强烈买入信号"
                else:
                    signal = "buy"
                    reason = f"KDJ金叉：K({k:.1f}) 上穿 D({d:.1f})，J={j:.1f}"
        
        # 2. K线从上向下穿过D线（死叉）
        elif prev_k >= prev_d and k < d:
            if j < prev_j:  # J线也向下
                if k > self.overbought and d > self.overbought:
                    # 高位死叉，强烈卖出
                    signal = "sell"
                    strength = 2
                    reason = f"KDJ高位死叉：K({k:.1f}) 下穿 D({d:.1f})，J={j:.1f}，强烈卖出信号"
                else:
                    signal = "sell"
                    reason = f"KDJ死叉：K({k:.1f}) 下穿 D({d:.1f})，J={j:.1f}"
        
        # 3. J值超卖区（< 10）
        elif j < self.j_oversold and prev_j >= self.j_oversold:
            signal = "buy"
            reason = f"J值进入超卖区：J={j:.1f}，关注反弹机会"
        
        # 4. J值超买区（> 100）
        elif j > self.j_overbought and prev_j <= self.j_overbought:
            signal = "sell"
            reason = f"J值进入超买区：J={j:.1f}，注意回调风险"
        
        # 5. J值从超卖区反弹
        elif prev_j < self.j_oversold and j >= self.j_oversold:
            signal = "buy"
            reason = f"J值超卖反弹：J从 {prev_j:.1f} 反弹至 {j:.1f}"
        
        # 6. J值从超买区回落
        elif prev_j > self.j_overbought and j <= self.j_overbought:
            signal = "sell"
            reason = f"J值超买回落：J从 {prev_j:.1f} 回落至 {j:.1f}"
        
        return {
            "signal": signal,
            "price": today['close'],
            "reason": reason,
            "indicators": {
                "k": round(k, 2),
                "d": round(d, 2),
                "j": round(j, 2),
                "strength": strength
            }
        }


class VolumeStrategy(BaseStrategy):
    """
    量价策略
    
    策略逻辑：
    1. 放量上涨：成交量放大 + 价格上涨，买入信号
    2. 放量下跌：成交量放大 + 价格下跌，卖出信号
    3. 缩量上涨：成交量萎缩 + 价格上涨，趋势可能反转
    4. 缩量下跌：成交量萎缩 + 价格下跌，可能见底
    """
    
    name = "volume"
    
    def __init__(
        self, 
        volume_period: int = 20,
        volume_ratio_threshold: float = 2.0,  # 量比阈值
        shrink_ratio: float = 0.5  # 缩量阈值
    ):
        self.volume_period = volume_period
        self.volume_ratio_threshold = volume_ratio_threshold
        self.shrink_ratio = shrink_ratio
    
    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """分析量价信号"""
        if len(df) < self.volume_period + 2:
            return {"signal": "hold", "price": None, "reason": "数据不足", "indicators": {}}
        
        df = df.copy()
        
        # 计算均量
        df['volume_ma'] = df['volume'].rolling(window=self.volume_period).mean()
        df['volume_ratio'] = df['volume'] / df['volume_ma']  # 量比
        df['price_change'] = df['close'].pct_change() * 100  # 涨跌幅
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        volume_ratio = today['volume_ratio']
        price_change = today['price_change']
        close = today['close']
        volume = today['volume']
        
        signal = "hold"
        reason = ""
        
        # 放量上涨
        if volume_ratio >= self.volume_ratio_threshold and price_change > 0:
            signal = "buy"
            reason = f"放量上涨：量比 {volume_ratio:.2f}，涨幅 {price_change:.2f}%，主力资金流入"
        
        # 放量下跌
        elif volume_ratio >= self.volume_ratio_threshold and price_change < 0:
            signal = "sell"
            reason = f"放量下跌：量比 {volume_ratio:.2f}，跌幅 {abs(price_change):.2f}%，主力资金流出"
        
        # 缩量上涨
        elif volume_ratio < self.shrink_ratio and price_change > 0:
            reason = f"缩量上涨：量比 {volume_ratio:.2f}，涨幅 {price_change:.2f}%，上涨动能减弱"
        
        # 缩量下跌
        elif volume_ratio < self.shrink_ratio and price_change < 0:
            reason = f"缩量下跌：量比 {volume_ratio:.2f}，跌幅 {abs(price_change):.2f}%，可能见底"
        
        return {
            "signal": signal,
            "price": close,
            "reason": reason,
            "indicators": {
                "volume": int(volume),
                "volume_ma": int(today['volume_ma']),
                "volume_ratio": round(volume_ratio, 2),
                "price_change": round(price_change, 2)
            }
        }


# 策略注册表
STRATEGIES = {
    "ma_cross": MAStrategy,
    "macd": MACDStrategy,
    "rsi": RSIStrategy,
    "bollinger": BollingerBandsStrategy,
    "kdj": KDJStrategy,
    "volume": VolumeStrategy
}


def get_strategy(strategy_type: str, params: dict = None) -> Optional[BaseStrategy]:
    """
    获取策略实例
    
    Args:
        strategy_type: 策略类型
        params: 策略参数
    
    Returns:
        策略实例
    """
    strategy_cls = STRATEGIES.get(strategy_type)
    if not strategy_cls:
        return None
    
    params = params or {}
    return strategy_cls(**params)


def list_strategies() -> list:
    """列出所有可用策略"""
    return [
        {
            "type": "ma_cross",
            "name": "MA均线交叉",
            "description": "快慢均线交叉产生买卖信号",
            "params": {
                "fast_period": {"type": "int", "default": 5, "description": "快线周期"},
                "slow_period": {"type": "int", "default": 20, "description": "慢线周期"}
            }
        },
        {
            "type": "macd",
            "name": "MACD策略",
            "description": "MACD金叉死叉产生买卖信号",
            "params": {
                "fast": {"type": "int", "default": 12, "description": "快线周期"},
                "slow": {"type": "int", "default": 26, "description": "慢线周期"},
                "signal": {"type": "int", "default": 9, "description": "信号线周期"}
            }
        },
        {
            "type": "rsi",
            "name": "RSI超买超卖",
            "description": "RSI指标超买超卖区域产生买卖信号",
            "params": {
                "period": {"type": "int", "default": 14, "description": "RSI周期"},
                "oversold": {"type": "float", "default": 30, "description": "超卖阈值"},
                "overbought": {"type": "float", "default": 70, "description": "超买阈值"}
            }
        },
        {
            "type": "bollinger",
            "name": "布林带策略",
            "description": "布林带上下轨突破产生买卖信号",
            "params": {
                "period": {"type": "int", "default": 20, "description": "计算周期"},
                "std_dev": {"type": "float", "default": 2.0, "description": "标准差倍数"},
                "bandwidth_threshold": {"type": "float", "default": 0.1, "description": "带宽收窄阈值"}
            }
        },
        {
            "type": "kdj",
            "name": "KDJ随机指标",
            "description": "KDJ金叉死叉和超买超卖产生买卖信号",
            "params": {
                "n": {"type": "int", "default": 9, "description": "RSV周期"},
                "m1": {"type": "int", "default": 3, "description": "K值平滑周期"},
                "m2": {"type": "int", "default": 3, "description": "D值平滑周期"},
                "oversold": {"type": "float", "default": 20, "description": "K/D超卖阈值"},
                "overbought": {"type": "float", "default": 80, "description": "K/D超买阈值"}
            }
        },
        {
            "type": "volume",
            "name": "量价策略",
            "description": "量价关系分析产生买卖信号",
            "params": {
                "volume_period": {"type": "int", "default": 20, "description": "均量周期"},
                "volume_ratio_threshold": {"type": "float", "default": 2.0, "description": "放量阈值"},
                "shrink_ratio": {"type": "float", "default": 0.5, "description": "缩量阈值"}
            }
        }
    ]
