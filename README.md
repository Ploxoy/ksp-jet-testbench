# ksp-jet-testbench

Turbojet virtual testbench using KSP + kRPC + AJE. The repo now focuses on three artifacts:
- **Experiment runner:** `static_experiment.py` — executes the static test scenario (kRPC/AJE) and writes telemetry to `data/run.csv`.
- **Analysis/report:** `notebooks/jet_static_test_analysis.ipynb` — consumes `run.csv`, builds plots/metrics/TSFC proxy, and documents phases (supports kRPC logs and mock/demo data).
- **Synthetic demo:** `notebooks/Demo_Turbojet_Test_Analysis.ipynb` — a lightweight, mock-only walkthrough for sharing without KSP.

![KSP test rig](docs/ksp_test_rig.png)

## Prerequisites
- Python 3.11+ and `pip install -r requirements.txt`.
- Kerbal Space Program 1.12.5 with mods (see `config/*.ckan`):
  - Core: kRPC, MechJeb2, Kerbal Engineer Redux (`config/ksp-jet-core.ckan`).
  - Realism: Advanced Jet Engine, SolverEngines, RealFuels (+ Stock), FAR + MFI (`config/ksp-jet-realism.ckan`).
- Copy the **recompiled AJE plugin** into your KSP install:
  - Source: `AJE-2.20.1/GameData/AJE/Plugins/AJE.dll` (from this repo).
  - Destination: `<KSP>/GameData/AJE/Plugins/AJE.dll` (replace existing).

## Running the live experiment
```bash
python -m static_experiment --config config/static_test.json --output data/run.csv
```
- Config phases/targets live in `config/static_test.json` (supports `force_start`, `ramp`, `dither`, `steady`, `force`).
- kRPC endpoints (env overrides): `KRPC_HOST` (127.0.0.1), `KRPC_RPC_PORT` (50000), `KRPC_STREAM_PORT` (50001).

## Analyzing results
Open `notebooks/jet_static_test_analysis.ipynb` and run cells 1–4 to load `data/run.csv`, render phase descriptions from config, and build plots:
- Hot-path temperatures (textbook style with phase markers).
- Pressure taps Pt1–Pt4 vs time.
- Thrust vs time.
- TSFC proxy vs time (using fuel flow/core mass flow fallback).
- Fuel flow vs thrust scatter.

For a no-KSP demo, use `notebooks/Demo_Turbojet_Test_Analysis.ipynb` (mock data only).

