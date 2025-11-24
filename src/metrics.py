from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Iterable


def moving_avg(x: Iterable[float] | pd.Series, window: int) -> pd.Series:
    s = pd.Series(x)
    if window <= 1:
        return s.copy()
    return s.rolling(window, min_periods=1, center=False).mean()


def ensure_min_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure minimal columns expected by the brief exist; fill with NaN if missing.
    Does not overwrite existing columns.
    """
    need = [
        "t_s",
        "phase",
        "thrust_N",
        "fuel_gps",
        "T_K",
        "p_bar",
        "rpm",
        "tsfc_kgps_per_kN",
        "eff_proxy",
    ]
    for c in need:
        if c not in df.columns:
            df[c] = np.nan
    return df


def add_filtered_channels(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Add filtered counterparts expected by acceptance criteria."""
    if "thrust_N" in df:
        df["thrust_filt_N"] = moving_avg(df["thrust_N"], window)
    if "T_K" in df:
        df["T_filt_K"] = moving_avg(df["T_K"], window)
    if "p_bar" in df:
        df["p_filt_bar"] = moving_avg(df["p_bar"], window)
    if "rpm" in df:
        df["rpm_filt"] = moving_avg(df["rpm"], window)
    if "tsfc_kgps_per_kN" in df:
        df["tsfc_filt"] = moving_avg(df["tsfc_kgps_per_kN"], window)
    if "fuel_gps" in df:
        df["fuel_filt_gps"] = moving_avg(df["fuel_gps"], window)
    return df

