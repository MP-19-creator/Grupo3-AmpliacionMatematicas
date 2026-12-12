"""Cliente mínimo para generar scripts .script y ejecutarlos mediante MCP-GMAT."""

import asyncio
import sys
import tempfile
import time
from pathlib import Path

MCP_GMAT_SRC = Path(__file__).resolve().parent.parent / "MCP-GMAT" / "src"
if MCP_GMAT_SRC.is_dir() and str(MCP_GMAT_SRC) not in sys.path:
    sys.path.insert(0, str(MCP_GMAT_SRC))

from gmat_mcp.config import load_config  # noqa: E402
from gmat_mcp.core import Manager  # noqa: E402
from gmat_mcp.errors import GmatError  # noqa: E402

DEFAULTS = {
    "sma": 7191.9388,
    "ecc": 0.0245,
    "inc": 12.85,
    "raan": 306.61,
    "aop": 314.19,
    "ta": 99.89,
    "propagator": "RungeKutta89",
    "duration_sec": 12000.0,
    "epoch": "01 Jan 2026 11:59:28.000",
}


def build_script(report_path, **params):
    """Construye un archivo .script de GMAT a partir de parámetros orbitales."""
    p = {**DEFAULTS, **params}
    report_posix = Path(report_path).resolve().as_posix()
    return f"""% Script generado automaticamente desde 02_interfaz
Create Spacecraft Sat;
Sat.DateFormat = UTCGregorian;
Sat.Epoch = '{p["epoch"]}';
Sat.CoordinateSystem = EarthMJ2000Eq;
Sat.DisplayStateType = Keplerian;
Sat.SMA = {p["sma"]};
Sat.ECC = {p["ecc"]};
Sat.INC = {p["inc"]};
Sat.RAAN = {p["raan"]};
Sat.AOP = {p["aop"]};
Sat.TA = {p["ta"]};

Create ForceModel FM;
FM.CentralBody = Earth;
FM.PrimaryBodies = {{Earth}};
FM.PointMasses = {{}};
FM.Drag = None;
FM.SRP = Off;

Create Propagator Prop;
Prop.FM = FM;
Prop.Type = {p["propagator"]};
Prop.InitialStepSize = 60;
Prop.Accuracy = 1e-11;
Prop.MinStep = 0.001;
Prop.MaxStep = 2700;
Prop.MaxStepAttempts = 50;

Create ReportFile OrbitReport;
OrbitReport.Filename = '{report_posix}';
OrbitReport.Add = {{Sat.ElapsedSecs, Sat.EarthMJ2000Eq.X, Sat.EarthMJ2000Eq.Y, Sat.EarthMJ2000Eq.Z, Sat.EarthMJ2000Eq.VX, Sat.EarthMJ2000Eq.VY, Sat.EarthMJ2000Eq.VZ, Sat.Earth.SMA, Sat.Earth.ECC}};
OrbitReport.WriteHeaders = true;
OrbitReport.LeftJustify = On;
OrbitReport.FixedWidth = false;
OrbitReport.Delimiter = ' ';

BeginMissionSequence;
Propagate Prop(Sat) {{Sat.ElapsedSecs = {p["duration_sec"]}}};
"""


def parse_report(report_path, max_rows=40):
    """Lee un ReportFile de GMAT y devuelve columnas, total y una muestra de filas."""
    path = Path(report_path)
    if not path.is_file():
        return {"ok": False, "error": "GMAT no generó el reporte.", "columns": [], "total_rows": 0, "rows": []}
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lines:
        return {"ok": False, "error": "El archivo de reporte está vacío.", "columns": [], "total_rows": 0, "rows": []}

    cols = lines[0].split()
    rows = []
    for line in lines[1:]:
        parts = line.split()
        if len(parts) == len(cols):
            rows.append({c: float(v) if _is_float(v) else v for c, v in zip(cols, parts)})

    half = max(1, max_rows // 2)
    sample = rows if len(rows) <= max_rows else rows[:half] + rows[-half:]
    return {
        "ok": True,
        "columns": cols,
        "total_rows": len(rows),
        "first_row": rows[0] if rows else None,
        "last_row": rows[-1] if rows else None,
        "rows": sample,
    }


def _is_float(val):
    try:
        float(val)
        return True
    except ValueError:
        return False


async def _run_via_mcp_gmat(profile_id=None, max_rows=40, **params):
    config = load_config()
    if not config.profiles:
        return {"ok": False, "error": "No hay perfiles configurados en MCP-GMAT. Ejecuta: python -m gmat_mcp.cli init"}

    profile = profile_id or next(iter(config.profiles))
    manager, session_id = Manager(config), None

    with tempfile.TemporaryDirectory(prefix="gmat_sim_") as tmp_dir:
        report_path = Path(tmp_dir) / "orbit_report.txt"
        script = build_script(report_path, **params)
        t0 = time.perf_counter()
        try:
            session_id = (await manager.create_session(profile))["session_id"]
            await manager.load_script(session_id, text=script)
            await manager.call(session_id, "validate")
            run = await manager.run_mission(session_id)
            while run["status"] in ("queued", "running"):
                await asyncio.sleep(0.1)
                run = manager.get_run(run["run_id"])

            elapsed = round(time.perf_counter() - t0, 3)
            if run["status"] != "succeeded":
                return {"ok": False, "profile": profile, "elapsed_sec": elapsed, "script_content": script,
                        "error": f"Estado '{run['status']}': {run.get('error')}"}

            report = parse_report(report_path, max_rows=max_rows)
            return {"ok": bool(report["ok"]), "profile": profile, "elapsed_sec": elapsed,
                    "script_content": script, "report": report, "error": report.get("error")}
        except GmatError as exc:
            return {"ok": False, "profile": profile, "elapsed_sec": round(time.perf_counter() - t0, 3),
                    "script_content": script, "error": f"[{exc.code}] {exc.message}"}
        finally:
            if session_id:
                try:
                    await manager.close_session(session_id)
                except Exception:
                    pass
            await manager.shutdown()


def run_simulation(profile_id=None, max_rows=40, **params):
    """Ejecuta una simulación orbital completa usando el motor de MCP-GMAT."""
    return asyncio.run(_run_via_mcp_gmat(profile_id=profile_id, max_rows=max_rows, **params))


if __name__ == "__main__":
    res = run_simulation()
    print(f"OK: {res['ok']} | Perfil: {res.get('profile')} | Tiempo: {res.get('elapsed_sec')} s")
    print(f"Filas: {res['report']['total_rows']} | Final: {res['report']['last_row']}" if res["ok"] else f"Error: {res.get('error')}")
