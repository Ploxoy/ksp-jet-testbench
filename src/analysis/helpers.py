"""Reusable helper utilities for KSP turbojet analysis notebooks."""
from __future__ import annotations

from typing import Iterable, Mapping, Optional

import numpy as np
import pandas as pd


def ensure_series_numeric(values: Iterable) -> pd.Series:
    """Convert iterable to pandas Series of numeric dtype (coerce errors to NaN)."""
    return pd.to_numeric(pd.Series(values), errors="coerce")


def moving_avg(values: Iterable, window: int, *, min_fraction: float = 0.5) -> np.ndarray:
    """Rolling mean with sensible defaults.

    Args:
        values: Iterable of numeric values.
        window: Window size (>=1).
        min_fraction: Fraction of window required before returning a value.

    Returns:
        numpy array of the same length as values.
    """
    window = max(1, int(window))
    min_periods = max(1, int(window * min_fraction))
    return ensure_series_numeric(values).rolling(window=window, min_periods=min_periods).mean().to_numpy()


def nanstats(values: Iterable) -> Mapping[str, float]:
    """Basic statistics ignoring NaNs (n, min, median, max)."""
    series = ensure_series_numeric(values).dropna()
    if series.empty:
        return {"n": 0, "min": float("nan"), "med": float("nan"), "max": float("nan")}
    return {
        "n": int(series.size),
        "min": float(series.min()),
        "med": float(series.median()),
        "max": float(series.max()),
    }


def add_phase_markers(
    ax,
    time_values: Iterable,
    phase_series: Optional[pd.Series],
    *,
    label: bool = True,
) -> None:
    """Draw vertical lines/labels for phase transitions on a Matplotlib axis."""
    if phase_series is None:
        return
    phases = phase_series.astype(str).fillna("unknown")
    if phases.empty:
        return
    t = ensure_series_numeric(time_values)
    changes = phases.ne(phases.shift())
    xs = t[changes].to_numpy()
    labs = phases[changes].to_numpy()
    for x in xs:
        ax.axvline(float(x), color="k", alpha=0.15, linewidth=1)
    if not label or len(xs) == 0:
        return
    xs_end = list(xs[1:]) + [float(t.iloc[-1])]
    ymin, ymax = ax.get_ylim()
    for x0, x1, lab in zip(xs, xs_end, labs):
        xc = (float(x0) + float(x1)) / 2.0
        y = ymax - 0.05 * (ymax - ymin)
        ax.text(xc, y, lab, ha="center", va="top", fontsize=8, alpha=0.65)
