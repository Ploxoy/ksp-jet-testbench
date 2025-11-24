from __future__ import annotations

from dataclasses import dataclass
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


@dataclass
class Summary:
    rows: int
    tsfc_min: float | None
    tsfc_mean: float | None
    eff_mean: float | None


def save_four_plots(df: pd.DataFrame, prefix: str) -> list[str]:
    paths = []
    # 1) Thrust
    fig, ax = plt.subplots(1, 1, figsize=(8, 3))
    ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["thrust_N"], label="Thrust [N]")
    if "thrust_filt_N" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["thrust_filt_N"], label="Thrust (filt) [N]")
    ax.set_xlabel("time [s]"); ax.legend(); fig.tight_layout()
    p = f"{prefix}thrust.png"; fig.savefig(p, dpi=150); paths.append(p)

    # 2) T & p
    fig, ax = plt.subplots(1, 1, figsize=(8, 3))
    if "T_K" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["T_K"], label="T [K]")
    if "T_filt_K" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["T_filt_K"], label="T (filt) [K]")
    if "p_bar" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["p_bar"], label="p [bar]")
    if "p_filt_bar" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["p_filt_bar"], label="p (filt) [bar]")
    ax.set_xlabel("time [s]"); ax.legend(); fig.tight_layout()
    p = f"{prefix}tp.png"; fig.savefig(p, dpi=150); paths.append(p)

    # 3) TSFC
    fig, ax = plt.subplots(1, 1, figsize=(8, 3))
    if "tsfc_kgps_per_kN" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["tsfc_kgps_per_kN"], label="TSFC [kg/s per kN]")
    if "tsfc_filt" in df:
        ax.plot(df.get("t_abs_s", df.get("t_s", np.arange(len(df)))), df["tsfc_filt"], label="TSFC (filt)")
    ax.set_xlabel("time [s]"); ax.legend(); fig.tight_layout()
    p = f"{prefix}tsfc.png"; fig.savefig(p, dpi=150); paths.append(p)

    # 4) Operating map (p vs T, color=eff)
    fig, ax = plt.subplots(1, 1, figsize=(4, 4))
    x = df.get("p_filt_bar", df.get("p_bar"))
    y = df.get("T_filt_K", df.get("T_K"))
    c = df.get("eff_proxy")
    ax.scatter(x, y, c=c, s=6, cmap="viridis")
    ax.set_xlabel("p [bar]"); ax.set_ylabel("T [K]"); fig.tight_layout()
    p = f"{prefix}operating_map.png"; fig.savefig(p, dpi=150); paths.append(p)
    return paths


def write_one_page_pdf(df: pd.DataFrame, pdf_path: str, summary: Summary) -> None:
    with PdfPages(pdf_path) as pdf:
        fig, axs = plt.subplots(2, 2, figsize=(11.69, 8.27))  # A4 landscape-ish
        axs = axs.ravel()
        # Thrust
        axs[0].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df.get("thrust_N", 0), label="Thrust [N]")
        if "thrust_filt_N" in df:
            axs[0].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["thrust_filt_N"], label="Thrust (filt)")
        axs[0].legend(); axs[0].set_title("Thrust")
        # T & p
        if "T_K" in df:
            axs[1].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["T_K"], label="T [K]")
        if "T_filt_K" in df:
            axs[1].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["T_filt_K"], label="T (filt)")
        if "p_bar" in df:
            axs[1].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["p_bar"], label="p [bar]")
        if "p_filt_bar" in df:
            axs[1].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["p_filt_bar"], label="p (filt)")
        axs[1].legend(); axs[1].set_title("T & p")
        # TSFC
        if "tsfc_kgps_per_kN" in df:
            axs[2].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["tsfc_kgps_per_kN"], label="TSFC")
        if "tsfc_filt" in df:
            axs[2].plot(df.get("t_abs_s", df.get("t_s", range(len(df)))), df["tsfc_filt"], label="TSFC (filt)")
        axs[2].legend(); axs[2].set_title("TSFC")
        # Operating map
        x = df.get("p_filt_bar", df.get("p_bar"))
        y = df.get("T_filt_K", df.get("T_K"))
        c = df.get("eff_proxy")
        axs[3].scatter(x, y, c=c, s=6, cmap="viridis")
        axs[3].set_xlabel("p [bar]"); axs[3].set_ylabel("T [K]"); axs[3].set_title("Operating map")

        fig.suptitle("Turbojet Static Test — Summary", fontsize=14)
        fig.tight_layout(rect=[0, 0.03, 1, 0.95])
        pdf.savefig(fig, dpi=200)

