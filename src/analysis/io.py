"""I/O helpers for testbench analysis."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

def load_run(path: Path | str) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    if 't_s' not in df.columns:
        if 't_abs_s' in df:
            df['t_s'] = df['t_abs_s']
        else:
            df['t_s'] = df.index / max(1, df.get('sample_hz', 10))
    return df
