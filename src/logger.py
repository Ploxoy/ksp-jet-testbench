import time
import os
import re
import pandas as pd
from typing import Any, Callable, Optional, Sequence


def safe(getter: Callable[[], Any] | Any, default: float = float("nan")) -> Any:
    """Call a getter and return default on exception or if not callable.
    Useful to guard kRPC attribute accesses that may not exist for a part.
    """
    try:
        return getter() if callable(getter) else getter
    except Exception:
        return default


def getattr_chain(obj: Any, names: list[str], default: float = float("nan")) -> Any:
    """Return the first present attribute from names on obj, else default."""
    for n in names:
        if hasattr(obj, n):
            try:
                return getattr(obj, n)
            except Exception:
                pass
    return default


class TelemetryLogger:
    """kRPC telemetry sampler for static tests with optional safety cutoffs.

    - Samples flight/engine channels at `sample_hz`.
    - Computes proxy flows from resource deltas if direct flow not present.
    - Supports optional safety dict with keys like `max_temp_K` and `max_thrust_N`.
    - Emits a richer schema to better align with the project brief (e.g., T_K, p_bar, rpm).
    """

    def __init__(
        self,
        conn,
        sample_hz: int = 10,
        *,
        fuel_resource: str = "LiquidFuel",
        air_resource: str = "IntakeAir",
        kg_per_unit_fuel: float = 5.0,
        kg_per_unit_air: float = 5.0,
        engine_tag: str = "part0",
        fuel_tag: str = "part1",
        intake_tag: str = "part2",
        reference_frame: str = "surface",
        safety: Optional[dict] = None,
        engine_module_fields: Optional[Sequence[dict]] = None,
        rpm_reference: Optional[float] = None,
    ) -> None:
        self.conn = conn
        self.sc = conn.space_center
        self.v = self.sc.active_vessel
        # Reference frame selection
        if reference_frame == "orbit":
            self.flight = self.v.flight(self.v.orbit.body.reference_frame)
        else:
            self.flight = self.v.flight()  # surface frame by default
        self.sample_hz = int(sample_hz)
        self.dt = 1.0 / max(1, self.sample_hz)
        self.rpm_reference = rpm_reference

        # Resource names and conversion to kg/s proxies
        self.fuel_resource = fuel_resource
        self.air_resource = air_resource
        self.kg_per_unit_fuel = kg_per_unit_fuel
        self.kg_per_unit_air = kg_per_unit_air

        parts = self.v.parts
        # Try engine by tag first, else fallback to first active engine
        eng_by_tag = parts.with_tag(engine_tag) if hasattr(parts, "with_tag") else []
        if eng_by_tag:
            try:
                self.engine_part = eng_by_tag[0]
                self.engine = self.engine_part.engine if hasattr(eng_by_tag[0], "engine") else None
            except Exception:
                self.engine_part = None
                self.engine = None
        else:
            # Fallback to the first engine even if it is not yet active
            engines_all = list(getattr(parts, "engines", []))
            self.engine = engines_all[0] if engines_all else None
            try:
                self.engine_part = self.engine.part if (self.engine is not None and hasattr(self.engine, "part")) else None
            except Exception:
                self.engine_part = None
        if self.engine is None:
            raise RuntimeError("No active engines found or engine by tag not available.")

        # Prefer tagged part owners for resources, else fall back to vessel
        fuel_candidates = parts.with_tag(fuel_tag) if hasattr(parts, "with_tag") else []
        self.fuel_owner = fuel_candidates[0] if fuel_candidates else self.v
        intake_candidates = parts.with_tag(intake_tag) if hasattr(parts, "with_tag") else []
        self.intake_owner = intake_candidates[0] if intake_candidates else self.v

        # Timing and state for delta-based flow computation
        self.session_t0_wall = time.time()
        self.phase: Optional[str] = None
        self.phase_t0_wall: Optional[float] = None
        self._prev_abs_time_wall: Optional[float] = None
        self._prev_fuel_amount: Optional[float] = None
        self._prev_air_amount: Optional[float] = None

        # Optional safety thresholds / extra engine field bindings
        self.safety = safety or {}
        self._safety_triggered: Optional[str] = None
        self.extra_engine_fields: list[dict[str, Any]] = []
        self._prepare_engine_fields(engine_module_fields or [])

    def set_phase(self, name: Optional[str]) -> None:
        self.phase = name
        self.phase_t0_wall = time.time() if name is not None else None

    def set_safety(self, safety: Optional[dict]) -> None:
        self.safety = safety or {}

    def _amount(self, owner, res_name: str) -> float:
        try:
            res = getattr(owner, "resources", None)
            if res is None:
                return float("nan")
            if hasattr(res, "amount"):
                return float(res.amount(res_name))
        except Exception:
            pass
        return float("nan")

    def sample(self, t0_wall: float) -> dict:
        v = self.v
        f = self.flight
        e = self.engine
        now_wall = time.time()
        t = now_wall - t0_wall
        t_abs = now_wall - self.session_t0_wall
        t_phase = (now_wall - self.phase_t0_wall) if self.phase_t0_wall else float("nan")

        # Engine part temperatures as a simple "hotness" proxy
        eng_temp = safe(lambda: getattr(self.engine_part, "temperature")) if self.engine_part is not None else float("nan")
        eng_skin_temp = safe(lambda: getattr(self.engine_part, "skin_temperature")) if self.engine_part is not None else float("nan")

        # Engine
        thrust = safe(lambda: e.thrust)
        max_thrust = safe(lambda: e.max_thrust)
        isp = safe(lambda: e.specific_impulse)
        rpm = safe(lambda: getattr(e, "rpm"))
        thr = v.control.throttle

        # Fuel flow from engine, if available
        fuel_flow = safe(lambda: e.fuel_flow)

        # Alternative flows using resource deltas
        fuel_amt = self._amount(self.fuel_owner, self.fuel_resource)
        fuel_flow_units = float("nan")
        if self._prev_abs_time_wall is not None and self._prev_fuel_amount is not None:
            dt_flow = max(1e-6, now_wall - self._prev_abs_time_wall)
            if fuel_amt == fuel_amt and self._prev_fuel_amount == self._prev_fuel_amount:
                fuel_flow_units = max(0.0, (self._prev_fuel_amount - fuel_amt) / dt_flow)
        self._prev_abs_time_wall = now_wall
        self._prev_fuel_amount = fuel_amt
        self._prev_air_amount = self._amount(self.intake_owner, self.air_resource)

        fuel_flow_kg_s_alt = fuel_flow_units * self.kg_per_unit_fuel if fuel_flow_units == fuel_flow_units else float("nan")

        row = {
            "t_s": t,
            "t_abs_s": t_abs,
            "phase_time_s": t_phase,
            "phase": self.phase,
            "throttle": thr,
            "thrust_N": thrust,
            "fuel_flow_kg_s": fuel_flow,
            "fuel_flow_kg_s_alt": fuel_flow_kg_s_alt,
            "eng_part_temp_K": eng_temp,
            "eng_part_skin_temp_K": eng_skin_temp,
        }
        for extra in self.extra_engine_fields:
            row[extra["column"]] = safe(extra["getter"])

        return row

    def _safety_check_and_mitigate(self, row: dict) -> Optional[str]:
        """Check safety thresholds; if violated try to throttle down and return reason."""
        if not self.safety:
            return None
        max_temp = self.safety.get("max_temp_K")
        max_skin_temp = self.safety.get("max_skin_temp_K")
        max_thrust = self.safety.get("max_thrust_N")
        max_internal = self.safety.get("max_engine_internal_temp_K")
        max_mass_flow = self.safety.get("max_mass_flow_kg_s")

        reason: Optional[str] = None
        if isinstance(max_temp, (int, float)):
            temp_val = row.get("engine_internal_temp_K")
            if not isinstance(temp_val, (int, float)):
                temp_val = row.get("eng_part_temp_K")
            if isinstance(temp_val, (int, float)) and temp_val > max_temp:
                reason = f"engine_temp {temp_val:.1f} > {max_temp}"
        if reason is None and isinstance(max_skin_temp, (int, float)) and isinstance(row.get("eng_part_skin_temp_K"), (int, float)) and row["eng_part_skin_temp_K"] > max_skin_temp:
            reason = f"skin_T {row['eng_part_skin_temp_K']:.1f} > {max_skin_temp}"
        if reason is None and isinstance(max_thrust, (int, float)) and isinstance(row.get("thrust_N"), (int, float)) and row["thrust_N"] > max_thrust:
            reason = f"thrust {row['thrust_N']:.1f} > {max_thrust}"
        if reason is None and isinstance(max_internal, (int, float)):
            val = row.get("engine_internal_temp_K")
            if isinstance(val, (int, float)) and val > max_internal:
                reason = f"engine_internal_temp {val:.1f} > {max_internal}"
        if reason is None and isinstance(max_mass_flow, (int, float)):
            val = row.get("engine_mass_flow_kg_s")
            if isinstance(val, (int, float)) and val > max_mass_flow:
                reason = f"engine_mass_flow {val:.3f} > {max_mass_flow}"

        if reason is not None:
            self._safety_triggered = reason
            try:
                self.v.control.throttle = 0.0
            except Exception:
                pass
        return reason

    def run_to_csv(self, outfile: str, seconds: Optional[float] = None, on_step: Optional[Callable[[float], None]] = None, append: bool = False) -> None:
        rows: list[dict] = []
        t0_wall = time.time()
        t0_mono = time.perf_counter()
        next_tick = t0_mono
        try:
            while True:
                now_mono = time.perf_counter()
                if now_mono >= next_tick:
                    row = self.sample(t0_wall)
                    rows.append(row)
                    # Safety handling
                    reason = self._safety_check_and_mitigate(row)
                    if reason is not None:
                        print(f"Safety cutoff triggered: {reason}. Throttle set to 0.0; stopping logging.")
                        break
                    next_tick += self.dt
                if seconds is not None and (time.perf_counter() - t0_mono) >= seconds:
                    break
                if on_step:
                    on_step(time.perf_counter() - t0_mono)
                # sleep until next tick, but guard against negative
                sleep_for = max(0.0, next_tick - time.perf_counter())
                # cap to avoid long sleeps if the loop drifts
                time.sleep(min(sleep_for, 0.05))
        finally:
            df = pd.DataFrame(rows)
            if append:
                exists = os.path.exists(outfile) and os.path.getsize(outfile) > 0
                df.to_csv(outfile, index=False, mode="a", header=not exists)
            else:
                df.to_csv(outfile, index=False)
            print(f"Saved: {outfile} ({len(rows)} rows)")

    # --- Engine module field helpers -------------------------------------------------

    def _prepare_engine_fields(self, specs: Sequence[dict]) -> None:
        if not specs or self.engine_part is None:
            return
        modules = getattr(self.engine_part, "modules", []) or []
        for spec in specs:
            column = spec.get("name")
            if not column:
                continue
            module = self._find_module_for_spec(modules, spec)
            getter = self._build_field_getter(module, spec)
            self.extra_engine_fields.append(
                {
                    "column": column,
                    "getter": getter,
                    "module": getattr(module, "name", None),
                    "field": spec.get("field") or spec.get("attr"),
                }
            )

    @staticmethod
    def _find_module_for_spec(modules: Sequence[Any], spec: dict) -> Optional[Any]:
        if not modules:
            return None
        exact = spec.get("module")
        contains = spec.get("module_contains")
        contains_lower = contains.lower() if isinstance(contains, str) else None
        for mod in modules:
            name = getattr(mod, "name", "")
            if exact and name == exact:
                return mod
            if contains_lower and contains_lower in name.lower():
                return mod
        if spec.get("fallback_first"):
            return modules[0]
        return None

    @staticmethod
    def _extract_field_object(mod: Any, field_name: str) -> Optional[Any]:
        if mod is None or not field_name:
            return None
        # kRPC may throw when enumerating fields (duplicate keys).
        # Catch and give get_field() a chance at runtime.
        try:
            fields = getattr(mod, "fields", None)
        except Exception:
            fields = None
        if isinstance(fields, dict):
            fld = fields.get(field_name)
            if fld is not None:
                return fld
        if isinstance(fields, (list, tuple)):
            for fld in fields:
                name = getattr(fld, "name", str(fld))
                if name == field_name:
                    return fld
        getter = getattr(mod, "get_field", None)
        if callable(getter):
            try:
                return getter(field_name)
            except Exception:
                # last resort: try normalized match across available fields
                try:
                    fields = getattr(mod, "fields", None)
                except Exception:
                    fields = None
                def norm(s: str) -> str:
                    return "".join(ch for ch in s.lower() if ch.isalnum())
                key = norm(field_name)
                if isinstance(fields, dict):
                    for k, fld in fields.items():
                        if norm(k) == key:
                            return fld
                if isinstance(fields, (list, tuple)):
                    for fld in fields:
                        k = getattr(fld, "name", str(fld))
                        if isinstance(k, str) and norm(k) == key:
                            return fld
                return None
        return None

    def _build_field_getter(self, mod: Optional[Any], spec: dict) -> Callable[[], Any]:
        if mod is None:
            return lambda: float("nan")
        attr_name = spec.get("attr")
        field_name = spec.get("field")
        field_obj = self._extract_field_object(mod, field_name) if field_name else None
        scale = spec.get("scale", 1.0)

        def _to_float(val: Any) -> float:
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                m = re.search(r"[-+]?\d+(?:[\.,]\d+)?", val)
                if m:
                    try:
                        return float(m.group(0).replace(',', '.'))
                    except Exception:
                        return float('nan')
                return float('nan')
            try:
                return float(val)
            except Exception:
                return float('nan')

        def _getter(
            mod_ref=mod,
            attr=attr_name,
            fld=field_obj,
            fld_name=field_name,
        ):
            try:
                if attr and hasattr(mod_ref, attr):
                    return _to_float(getattr(mod_ref, attr)) * scale
                live_field = fld if hasattr(fld, "value") else None
                if live_field is not None:
                    return _to_float(live_field.value) * scale
                # If the cached field was a static value (str/float), read via get_field on every sample.
                if fld_name and hasattr(mod_ref, "get_field"):
                    dyn_field = mod_ref.get_field(fld_name)
                    return _to_float(getattr(dyn_field, "value", dyn_field)) * scale
                # If a GUI name was not found, try a few common variants
                if fld_name and hasattr(mod_ref, "get_field"):
                    for alt in (fld_name.replace('.', ''), fld_name.replace('.', ' ')):
                        try:
                            dyn_field = mod_ref.get_field(alt)
                            return _to_float(getattr(dyn_field, "value", dyn_field)) * scale
                        except Exception:
                            pass
                if fld_name and hasattr(mod_ref, fld_name):
                    return _to_float(getattr(mod_ref, fld_name)) * scale
            except Exception:
                return float("nan")
            return float("nan")

        return _getter
