"""Utility script to inspect kRPC engine module fields.

Helps verify which PartModule exposes live telemetry (e.g., exhaust temperature).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from src.krpc_connect import connect


def _load_config(path: Path | None) -> dict:
    if path is None:
        return {}
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    return json.loads(path.read_text())


def _pick_engine_part(vessel, engine_tag: str | None):
    parts = vessel.parts
    if engine_tag:
        tagged = parts.with_tag(engine_tag)
        if tagged:
            return tagged[0]
    # fall back to first engine
    engines = list(parts.engines)
    if not engines:
        raise RuntimeError("No engines detected on the active vessel")
    return engines[0].part


def _iter_fields(mod) -> Iterable[tuple[str, Any]]:
    try:
        fields = getattr(mod, "fields", None)
    except Exception:
        fields = None
    if isinstance(fields, dict):
        return fields.items()
    if isinstance(fields, (list, tuple)):
        return [(getattr(f, "name", str(f)), f) for f in fields]
    return []


def _field_value(fld: Any) -> Any:
    if hasattr(fld, "value"):
        try:
            return fld.value
        except Exception as exc:  # pragma: no cover - defensive
            return f"<error: {exc}>"
    return fld


def main() -> None:
    parser = argparse.ArgumentParser(description="Dump engine module field names/values for debugging")
    parser.add_argument(
        "--config",
        default="config/static_test.json",
        help="Path to static test JSON config (for engine_tag reference)",
    )
    parser.add_argument("--engine-tag", help="Override engine tag from config")
    args = parser.parse_args()

    cfg_path = Path(args.config) if args.config else None
    cfg = _load_config(cfg_path)
    engine_tag = args.engine_tag or cfg.get("engine_tag")

    conn = connect()
    vessel = conn.space_center.active_vessel
    part = _pick_engine_part(vessel, engine_tag)
    print(f"Inspecting part: {part.title} (tagged as '{engine_tag}')")

    modules = getattr(part, "modules", []) or []
    if not modules:
        print("No PartModules found on the selected part.")
        return

    for idx, mod in enumerate(modules):
        name = getattr(mod, "name", f"module_{idx}")
        print(f"\n[{idx}] Module: {name}")
        for field_name, fld in _iter_fields(mod):
            val = _field_value(fld)
            print(f"  - {field_name}: {val}")


if __name__ == "__main__":
    main()
