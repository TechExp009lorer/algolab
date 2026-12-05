"""Independent vectorized reference implementations (pandas/NumPy) used to cross-check the incremental
indicators that drive trading decisions. Same documented conventions, different code paths."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma_ref(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x, dtype="float64").rolling(n).mean().to_numpy()


def ema_ref(x: np.ndarray, n: int) -> np.ndarray:
    """EMA seeded with the SMA of the first n values, via pandas ewm(adjust=False)."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    seeded = np.r_[x[:n].mean(), x[n:]]
    out[n - 1 :] = pd.Series(seeded).ewm(alpha=2.0 / (n + 1.0), adjust=False).mean().to_numpy()
    return out


def wilder_rma_ref(values: np.ndarray, n: int) -> np.ndarray:
    """Wilder smoothing (RMA) seeded with the simple mean of the first n values."""
    out = np.full(len(values), np.nan)
    if len(values) < n:
        return out
    seeded = np.r_[values[:n].mean(), values[n:]]
    out[n - 1 :] = pd.Series(seeded).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()
    return out


def rsi_ref(close: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(close), np.nan)
    if len(close) < n + 1:
        return out
    delta = np.diff(close)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    avg_gain = wilder_rma_ref(gains, n)
    avg_loss = wilder_rma_ref(losses, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = avg_gain / avg_loss
        rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = np.where(avg_loss == 0, np.where(avg_gain > 0, 100.0, 50.0), rsi)
    out[1:] = rsi
    return out


def macd_ref(close: np.ndarray, fast: int, slow: int, signal: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    macd = ema_ref(close, fast) - ema_ref(close, slow)
    sig = np.full(len(close), np.nan)
    first = slow - 1
    if len(close) > first:
        sig[first:] = ema_ref(macd[first:], signal)
    return macd, sig, macd - sig
