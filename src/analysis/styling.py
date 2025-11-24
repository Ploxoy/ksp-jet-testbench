"""Matplotlib styling utilities for the turbojet analysis."""
from __future__ import annotations

import matplotlib.pyplot as plt

DEFAULT_RC = {
    "font.size": 11,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "axes.edgecolor": "#444444",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": True,
    "axes.spines.bottom": True,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "xtick.color": "#333333",
    "ytick.color": "#333333",
    "grid.color": "#DDDDDD",
    "grid.linestyle": "-",
    "grid.alpha": 0.35,
    "figure.facecolor": "white",
    "axes.facecolor": "#FAFAFA",
}

PALETTE = {
    "thrust": "#264653",
    "thrust_filt": "#2A9D8F",
    "throttle": "#EE9B00",
    "rpm": "#D62828",
    "temperature": "#8ECAE6",
    "temperature2": "#005F73",
    "pressure": "#0A9396",
    "pressure2": "#94D2BD",
}


def apply_style() -> None:
    plt.rcParams.update(DEFAULT_RC)
