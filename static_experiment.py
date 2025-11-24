"""Standalone static experiment runner for the KSP turbojet testbench."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from src.krpc_connect import connect
from src.logger import TelemetryLogger


@dataclass
class StaticExperimentConfig:
    engine_tag: str = "engine"
    fuel_tag: str = "part1"
    intake_tag: str = "part2"
    rpm_reference: float = 13820.0
    sample_hz: int = 10
    write_hz: int = 2
    pre_start_seconds: float = 2.0
    phases: dict[str, float] = None
    targets: dict[str, float] = None
    safety: Optional[dict] = None
    engine_module_fields: Optional[list[dict]] = None
    output_csv: Path = Path("data/static_test.csv")

    def __post_init__(self) -> None:
        if self.phases is None:
            self.phases = {"idle": 30.0, "ramp": 90.0, "dither": 180.0, "steady": 300.0}
        if self.targets is None:
            self.targets = {"idle_throttle": 0.05, "steady_throttle": 0.8, "dither_amp": 0.05, "dither_rate_hz": 0.1}
        self.output_csv = Path(self.output_csv)


def _ensure_engine_state(vessel, throttle: float) -> None:
    engines = vessel.parts.engines
    if not engines:
        raise RuntimeError("No engines on vessel")
    # Turn off everything
    for eng in engines:
        try:
            if eng.active:
                eng.active = False
        except Exception:
            pass
    time.sleep(0.5)
    vessel.control.throttle = 0.0
    time.sleep(0.2)
    vessel.control.throttle = throttle
    time.sleep(0.2)
    try:
        engines[0].active = True
    except Exception:
        pass


def run_static_experiment(cfg: StaticExperimentConfig) -> pd.DataFrame:
    conn = connect()
    sc = conn.space_center
    vessel = sc.active_vessel

    logger = TelemetryLogger(
        conn,
        sample_hz=cfg.sample_hz,
        engine_tag=cfg.engine_tag,
        fuel_tag=cfg.fuel_tag,
        intake_tag=cfg.intake_tag,
        engine_module_fields=cfg.engine_module_fields,
        rpm_reference=cfg.rpm_reference,
        safety=cfg.safety,
    )

    def run_phase(name: str, throttle: float, seconds: float, append: bool) -> None:
        logger.set_phase(name)
        vessel.control.throttle = float(throttle)
        Path(cfg.output_csv).parent.mkdir(parents=True, exist_ok=True)
        logger.run_to_csv(str(cfg.output_csv), seconds=seconds, append=append)

    _ensure_engine_state(vessel, cfg.targets["idle_throttle"])

    # Stabilize at zero throttle to clear stale module readings
    # Stabilize at zero throttle to clear stale module readings (not logged)
    run_phase("pre_zero", 0.0, max(0.5, float(cfg.pre_start_seconds)), append=False)

    # Optional max-throttle start "force_start"
    log_started = False
    force_start = cfg.phases.get("force_start", 0)
    if force_start and force_start > 0:
        force_start_thr = cfg.targets.get(
            "force_start_throttle",
            cfg.targets.get("force_throttle", cfg.targets.get("steady_throttle", 1.0)),
        )
        run_phase("force_start", force_start_thr, float(force_start), append=False)
        log_started = True

    # from this point we log main phases
    run_phase("idle", cfg.targets["idle_throttle"], min(cfg.phases.get("idle", 0), 60), append=log_started)

    steps = max(1, int(cfg.phases.get("ramp", 0) * cfg.write_hz / 10))
    thr0, thr1 = cfg.targets["idle_throttle"], cfg.targets["steady_throttle"]
    for i in range(steps):
        thr = thr0 + (thr1 - thr0) * (i + 1) / steps
        run_phase(f"ramp_{i+1:02d}", thr, max(1, cfg.phases.get("ramp", 0) / steps), append=True)

    dither_cycles = max(1, int(cfg.phases.get("dither", 0) * cfg.targets.get("dither_rate_hz", 0.1)))
    for i in range(dither_cycles):
        run_phase(f"dither_hi_{i+1:02d}", thr1 + cfg.targets["dither_amp"], 1.0, append=True)
        run_phase(f"dither_lo_{i+1:02d}", thr1 - cfg.targets["dither_amp"], 1.0, append=True)

    run_phase("steady", thr1, min(cfg.phases.get("steady", 0), 180), append=True)

    # Optional max-thrust hold if specified in config (phase "force")
    force_duration = cfg.phases.get("force", 0)
    if force_duration and force_duration > 0:
        force_thr = cfg.targets.get("force_throttle", cfg.targets.get("steady_throttle", 1.0))
        run_phase("force", force_thr, float(force_duration), append=True)

    # Cooldown: throttle back to zero and deactivate engine (not logged)
    try:
        logger.set_phase(None)
        vessel.control.throttle = 0.0
        time.sleep(1.0)
        engines = vessel.parts.engines
        if engines:
            engines[0].active = False
    except Exception:
        pass

    return pd.read_csv(cfg.output_csv)


def _load_config(path: Optional[str]) -> StaticExperimentConfig:
    if not path:
        return StaticExperimentConfig()
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(f"Config file not found: {cfg_path}")
    raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    return StaticExperimentConfig(
        engine_tag=raw.get('engine_tag', 'engine'),
        fuel_tag=raw.get('fuel_tag', 'part1'),
        intake_tag=raw.get('intake_tag', 'part2'),
        rpm_reference=raw.get('rpm_reference', 13820.0),
        sample_hz=raw.get('sample_hz', 10),
        write_hz=raw.get('write_hz', 2),
        phases=raw.get('phases'),
        targets=raw.get('targets'),
        safety=raw.get('safety'),
        engine_module_fields=raw.get('engine_module_fields'),
        output_csv=Path(raw.get('output_csv', 'data/static_test.csv')),
        pre_start_seconds=float(raw.get('pre_start_seconds', 2.0)),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='Run KSP turbojet static experiment via kRPC')
    parser.add_argument('--config', type=str, default="config/static_test.json", help='Path to JSON config file')
    parser.add_argument('--output', type=str, help='Override CSV output')
    args = parser.parse_args()

    cfg = _load_config(args.config)
    if args.output:
        cfg.output_csv = Path(args.output)

    print(f"Using config: {Path(args.config).resolve()}")
    print(f"Output CSV: {cfg.output_csv.resolve()}")

    df = run_static_experiment(cfg)
    print(f"Saved {len(df)} samples -> {cfg.output_csv}")


if __name__ == '__main__':
    main()
