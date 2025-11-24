import argparse, yaml, os
from src.krpc_connect import connect
from src.logger import TelemetryLogger

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outfile", default="data/raw/static_steps.csv")
    ap.add_argument("--config", default="config/experiments.yaml")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["static_steps"]
    steps = cfg["step_percent"]
    hold = cfg["hold_sec"]
    warm = cfg.get("warmup", None)

    # Ensure output directory exists
    os.makedirs(os.path.dirname(args.outfile) or '.', exist_ok=True)

    conn = connect()
    sc = conn.space_center
    v = sc.active_vessel

    # Optional safety from config or environment
    safety = cfg.get("safety", {}) if isinstance(cfg, dict) else {}
    # env overrides
    if os.getenv("MAX_TEMP_K"):
        safety["max_temp_K"] = float(os.getenv("MAX_TEMP_K"))
    if os.getenv("MAX_THRUST_N"):
        safety["max_thrust_N"] = float(os.getenv("MAX_THRUST_N"))

    log = TelemetryLogger(conn, safety=safety)

    # прогрев
    if warm:
        v.control.throttle = warm["throttle_percent"] / 100.0
        # Create/overwrite file for the first phase
        log.run_to_csv(args.outfile, seconds=warm["hold_sec"], append=False)

    # ступени
    first_step = not bool(warm)
    for p in steps:
        v.control.throttle = p / 100.0
        # Append subsequent phases to the same CSV
        log.run_to_csv(args.outfile, seconds=hold, append=not first_step)
        first_step = False

    v.control.throttle = 0.0

if __name__ == "__main__":
    main()
