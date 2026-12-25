"""Free, locally calculated technical indicators for the AI Crypto Signals scanner.

All calculations use pandas and public OHLCV data; no paid indicator API is required.
Indicator values are descriptive inputs, not standalone trading recommendations.
"""
import math

import pandas as pd


INDICATOR_REGISTRY = [
    {"id": "sma", "name": "Simple Moving Average", "category": "Trend", "free": True},
    {"id": "ema", "name": "Exponential Moving Average", "category": "Trend", "free": True},
    {"id": "rsi", "name": "Relative Strength Index", "category": "Momentum", "free": True},
    {"id": "macd", "name": "MACD", "category": "Momentum", "free": True},
    {"id": "bollinger", "name": "Bollinger Bands", "category": "Volatility", "free": True},
    {"id": "atr", "name": "Average True Range", "category": "Volatility", "free": True},
    {"id": "stochastic", "name": "Stochastic Oscillator", "category": "Momentum", "free": True},
    {"id": "adx", "name": "Average Directional Index", "category": "Trend", "free": True},
    {"id": "vwap", "name": "Volume Weighted Average Price", "category": "Volume", "free": True},
    {"id": "obv", "name": "On Balance Volume", "category": "Volume", "free": True},
    {"id": "ichimoku", "name": "Ichimoku Cloud", "category": "Trend", "free": True},
]


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def calculate_indicators(candles):
    """Calculate a snapshot of common indicators from closed OHLCV candles."""
    required = {"open", "high", "low", "close", "volume"}
    if candles is None or not required.issubset(candles.columns):
        raise ValueError("OHLCV data must include open, high, low, close and volume")
    if len(candles) < 2:
        raise ValueError("At least two candles are required")

    df = candles.copy()
    for col in required:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    values = df[list(required)]
    if values.isna().any().any() or not all(math.isfinite(float(x)) for x in values.to_numpy().ravel()):
        raise ValueError("OHLCV data contains invalid numeric values")
    if (df[["open", "high", "low", "close"]] <= 0).any().any() or (df["volume"] < 0).any():
        raise ValueError("OHLCV prices must be positive and volume cannot be negative")
    if (df["high"] < df[["open", "low", "close"]].max(axis=1)).any():
        raise ValueError("OHLCV high values are inconsistent")
    if (df["low"] > df[["open", "high", "close"]].min(axis=1)).any():
        raise ValueError("OHLCV low values are inconsistent")

    high, low, close, volume = df["high"], df["low"], df["close"], df["volume"]
    prev_close = close.shift(1)
    change = close.diff()
    gain = change.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    relative_strength = gain / loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + relative_strength))
    rsi = rsi.mask((loss == 0) & (gain > 0), 100.0)
    rsi = rsi.mask((loss == 0) & (gain == 0), 50.0)

    ema12, ema26 = close.ewm(span=12, adjust=False).mean(), close.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    macd_signal = macd_line.ewm(span=9, adjust=False).mean()
    middle = close.rolling(20).mean()
    std = close.rolling(20).std(ddof=0)
    tr = pd.concat([(high-low), (high-prev_close).abs(), (low-prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14, adjust=False).mean()

    lowest = low.rolling(14).min()
    highest = high.rolling(14).max()
    stoch_k = 100 * (close-lowest) / (highest-lowest).replace(0, float("nan"))
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    smooth_tr = tr.ewm(alpha=1/14, adjust=False).mean().replace(0, float("nan"))
    plus_di = 100 * plus_dm.ewm(alpha=1/14, adjust=False).mean() / smooth_tr
    minus_di = 100 * minus_dm.ewm(alpha=1/14, adjust=False).mean() / smooth_tr
    dx = 100 * (plus_di-minus_di).abs() / (plus_di+minus_di).replace(0, float("nan"))
    adx = dx.ewm(alpha=1/14, adjust=False).mean()
    typical = (high+low+close)/3
    cumulative_volume = volume.cumsum()
    vwap = (typical*volume).cumsum() / cumulative_volume.replace(0, float("nan"))
    obv = (volume * change.fillna(0).apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))).cumsum()

    tenkan = (high.rolling(9).max()+low.rolling(9).min())/2
    kijun = (high.rolling(26).max()+low.rolling(26).min())/2
    span_a = (tenkan+kijun)/2
    span_b = (high.rolling(52).max()+low.rolling(52).min())/2

    last = len(df)-1
    snapshot = {
        "sma_20": _number(close.rolling(20).mean().iloc[last]),
        "sma_50": _number(close.rolling(50).mean().iloc[last]),
        "ema_20": _number(close.ewm(span=20, adjust=False).mean().iloc[last]),
        "ema_50": _number(close.ewm(span=50, adjust=False).mean().iloc[last]),
        "rsi_14": _number(rsi.iloc[last]),
        "macd": _number(macd_line.iloc[last]),
        "macd_signal": _number(macd_signal.iloc[last]),
        "macd_histogram": _number((macd_line-macd_signal).iloc[last]),
        "bollinger_upper": _number((middle+2*std).iloc[last]),
        "bollinger_middle": _number(middle.iloc[last]),
        "bollinger_lower": _number((middle-2*std).iloc[last]),
        "atr_14": _number(atr.iloc[last]),
        "stochastic_k": _number(stoch_k.iloc[last]),
        "stochastic_d": _number(stoch_k.rolling(3).mean().iloc[last]),
        "adx_14": _number(adx.iloc[last]),
        "plus_di": _number(plus_di.iloc[last]),
        "minus_di": _number(minus_di.iloc[last]),
        "vwap": _number(vwap.iloc[last]),
        "obv": _number(obv.iloc[last]),
        "ichimoku_tenkan": _number(tenkan.iloc[last]),
        "ichimoku_kijun": _number(kijun.iloc[last]),
        "ichimoku_span_a": _number(span_a.iloc[last]),
        "ichimoku_span_b": _number(span_b.iloc[last]),
        "calculated_from": "closed OHLCV candles",
    }
    return snapshot
