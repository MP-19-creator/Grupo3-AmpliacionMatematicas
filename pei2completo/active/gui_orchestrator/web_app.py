from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import math
import sys
import time
from pathlib import Path
from typing import Any

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from active.gui_orchestrator.gmat_client import (
    GMAT_MU_EARTH,
    GmatMcpClient,
    OrbitSpec,
    orbital_period_s,
)
from active.gui_orchestrator.verify_orbits import evaluate_invariants

HERE = Path(__file__).resolve().parent
INDEX_HTML = HERE / "index.html"

_client: GmatMcpClient | None = None
_catalog_cache: dict[str, Any] | None = None
_sim_lock = asyncio.Lock()


PRESETS: dict[str, dict[str, Any]] = {
    "leo_circular": {
        "label": "LEO circular (7000 km, 1 periodo, Cartesian)",
        "name": "SatLEO",
        "coordinate_system": "EarthMJ2000Eq",
        "propagator": "RungeKutta89",
        "state_type": "Cartesian",
        "state": {
            "X": 7000.0,
            "Y": 0.0,
            "Z": 0.0,
            "VX": 0.0,
            "VY": round(math.sqrt(GMAT_MU_EARTH / 7000.0), 9),
            "VZ": 0.0,
        },
        "duration_s": round(orbital_period_s(7000.0), 3),
    },
    "gto_elliptical": {
        "label": "GTO eliptica (a=24364 km, e=0.73, 1 periodo, Keplerian)",
        "name": "SatGTO",
        "coordinate_system": "EarthMJ2000Eq",
        "propagator": "PrinceDormand78",
        "state_type": "Keplerian",
        "state": {
            "SMA": 24364.0,
            "ECC": 0.73,
            "INC": 28.5,
            "RAAN": 45.0,
            "AOP": 180.0,
            "TA": 0.0,
        },
        "duration_s": round(orbital_period_s(24364.0), 3),
    },
    "geo_circular": {
        "label": "GEO (a=42164.17 km, 1 periodo, Keplerian)",
        "name": "SatGEO",
        "coordinate_system": "EarthMJ2000Eq",
        "propagator": "RungeKutta4",
        "state_type": "Keplerian",
        "state": {
            "SMA": 42164.17,
            "ECC": 0.001,
            "INC": 0.1,
            "RAAN": 0.0,
            "AOP": 0.0,
            "TA": 0.0,
        },
        "duration_s": round(orbital_period_s(42164.17), 3),
    },
}


@asynccontextmanager
async def lifespan(app: Starlette):
    global _client, _catalog_cache
    _client = GmatMcpClient()
    await _client.__aenter__()
    _catalog_cache = await _client.get_catalog()
    try:
        yield
    finally:
        if _client is not None:
            await _client.__aexit__(None, None, None)
            _client = None
            _catalog_cache = None


async def index(request: Request) -> HTMLResponse:
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))


async def api_catalog(request: Request) -> JSONResponse:
    if _catalog_cache is None:
        return JSONResponse({"error": "Cliente GMAT MCP no inicializado"}, status_code=503)
    return JSONResponse({**_catalog_cache, "presets": PRESETS})


async def api_simulate(request: Request) -> JSONResponse:
    if _client is None:
        return JSONResponse({"error": "Cliente GMAT MCP no inicializado"}, status_code=503)
    try:
        body = await request.json()
        spec = OrbitSpec(
            name=str(body.get("name") or "Sat").strip(),
            epoch=str(body.get("epoch") or "01 Jan 2026 00:00:00.000"),
            coordinate_system=str(body.get("coordinate_system") or "EarthMJ2000Eq"),
            state_type=body.get("state_type", "Cartesian"),
            state={k: float(v) for k, v in (body.get("state") or {}).items()},
            propagator=str(body.get("propagator") or "RungeKutta89"),
            duration_s=float(body.get("duration_s", 5400.0)),
            collect_groundtrack=bool(body.get("collect_groundtrack", False)),
        )
    except Exception as exc:
        return JSONResponse({"error": f"Payload invalido: {exc}"}, status_code=400)

    try:
        t_http_start = time.perf_counter()
        async with _sim_lock:
            res = await _client.simulate_orbit(spec)
        t_inv_start = time.perf_counter()
        invariants = evaluate_invariants(res)
        invariants_ms = round((time.perf_counter() - t_inv_start) * 1000.0, 2)
        backend_total_ms = round((time.perf_counter() - t_http_start) * 1000.0, 2)
        ida_calls = sum(1 for c in res.mcp_calls if c.get("direction") == "ida")
        vuelta_calls = sum(1 for c in res.mcp_calls if c.get("direction") == "vuelta")
        return JSONResponse(
            {
                "run_id": res.run_id,
                "status": res.status,
                "native_status": res.native_status,
                "resolved_propagator": res.resolved_propagator,
                "elapsed_ms": round(res.elapsed_ms, 2),
                "initial_cartesian": res.initial_cartesian,
                "final_cartesian": res.final_cartesian,
                "final_keplerian": res.final_keplerian,
                "invariants": invariants,
                "sample_count": res.sample_count,
                "columns": res.columns,
                "rows_preview": res.rows[:10],
                "rows_tail": res.rows[-3:] if len(res.rows) > 10 else [],
                "dataset_stats": res.dataset_stats,
                "mcp_calls": res.mcp_calls,
                "flow_summary": {
                    "ida_calls": ida_calls,
                    "vuelta_calls": vuelta_calls,
                    "total_mcp_calls": len(res.mcp_calls),
                    "gmat_elapsed_ms": round(res.elapsed_ms, 2),
                    "invariants_ms": invariants_ms,
                    "backend_total_ms": backend_total_ms,
                    "transport_web_backend": "HTTP POST /api/simulate (JSON)",
                    "transport_backend_mcp": "MCP JSON-RPC 2.0 sobre stdio",
                    "transport_mcp_gmat": "worker.py -> NASA GMAT C++ API (en memoria)",
                },
            }
        )
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


app = Starlette(
    routes=[
        Route("/", index, methods=["GET"]),
        Route("/api/catalog", api_catalog, methods=["GET"]),
        Route("/api/simulate", api_simulate, methods=["POST"]),
    ],
    lifespan=lifespan,
)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8050, log_level="info")
