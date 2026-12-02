from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
import difflib
import json
import math
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Constante gravitacional de la Tierra usada por defecto en NASA GMAT (km^3/s^2)
GMAT_MU_EARTH = 398600.4415

GMAT_PROPAGATORS = [
    "RungeKutta4",
    "RungeKutta56",
    "RungeKutta68",
    "RungeKutta89",
    "PrinceDormand45",
    "PrinceDormand78",
    "PrinceDormand853",
    "AdamsBashforthMoulton",
]

PROPAGATOR_ALIASES = {
    "rk4": "RungeKutta4",
    "rk56": "RungeKutta56",
    "rk68": "RungeKutta68",
    "rk89": "RungeKutta89",
    "dopri45": "PrinceDormand45",
    "dp45": "PrinceDormand45",
    "pd45": "PrinceDormand45",
    "dopri78": "PrinceDormand78",
    "dp78": "PrinceDormand78",
    "pd78": "PrinceDormand78",
    "dopri853": "PrinceDormand853",
    "dp853": "PrinceDormand853",
    "pd853": "PrinceDormand853",
    "abm": "AdamsBashforthMoulton",
}


def resolve_gmat_propagator(name: str, available: list[str] | None = None) -> str:
    """Resuelve nombres aproximados o alias (ej. 'runge kuta 89', 'dopri78') al nombre exacto de GMAT."""
    candidates = available or GMAT_PROPAGATORS
    key = re.sub(r"[^a-z0-9]", "", name.lower())
    if key in PROPAGATOR_ALIASES:
        canonical = PROPAGATOR_ALIASES[key]
        if canonical in candidates:
            return canonical
    norm_map = {c.lower(): c for c in candidates}
    if key in norm_map:
        return norm_map[key]
    matches = difflib.get_close_matches(key, norm_map.keys(), n=1, cutoff=0.7)
    if matches:
        return norm_map[matches[0]]
    raise ValueError(f"Propagador GMAT desconocido: {name!r}. Válidos: {candidates}")


@dataclass
class OrbitSpec:
    """Contrato de entrada mínimo para definir y simular una órbita normal vía MCP JSON."""

    name: str = "Sat"
    epoch: str = "01 Jan 2026 00:00:00.000"
    date_format: str = "UTCGregorian"
    coordinate_system: str = "EarthMJ2000Eq"
    state_type: Literal["Cartesian", "Keplerian"] = "Cartesian"
    # Cartesian: X, Y, Z (km), VX, VY, VZ (km/s)
    # Keplerian: SMA (km), ECC (-), INC, RAAN, AOP, TA (deg)
    state: dict[str, float] = field(default_factory=dict)

    # Modelo de fuerzas
    central_body: str = "Earth"
    point_masses: list[str] = field(default_factory=lambda: ["Earth"])
    drag: str = "None"
    srp: str = "Off"

    # Propagador
    propagator: str = "RungeKutta89"
    initial_step_size: float = 10.0
    accuracy: float = 1e-12
    min_step: float | None = None
    max_step: float | None = None
    error_control: str | None = None  # "RSSStep" | "None"

    # Horizonte de propagación
    duration_s: float = 5400.0
    collect_groundtrack: bool = False


@dataclass
class OrbitResult:
    """Contrato de salida devuelto por GMAT vía MCP."""

    spec: OrbitSpec
    resolved_propagator: str
    run_id: str
    status: str
    native_status: int | None
    elapsed_ms: float
    initial_cartesian: dict[str, float]
    final_cartesian: dict[str, float]
    final_keplerian: dict[str, float]
    sample_count: int
    columns: list[str]
    rows: list[list[float | None]]
    dataset_stats: dict[str, Any]
    mcp_calls: list[dict[str, Any]]


def _parse_tool_result(res: Any) -> Any:
    if getattr(res, "is_error", False) or getattr(res, "isError", False):
        raise RuntimeError(f"Error de herramienta MCP: {res.content}")
    sc = getattr(res, "structured_content", None)
    if sc is None:
        sc = getattr(res, "structuredContent", None)
    if sc is not None:
        return sc
    for item in res.content:
        if getattr(item, "type", None) == "text":
            return json.loads(item.text)
    return None


def _extract_fields(obj_payload: dict[str, Any]) -> dict[str, Any]:
    fields = obj_payload.get("fields", [])
    if isinstance(fields, dict):
        return {k: (v.get("value") if isinstance(v, dict) else v) for k, v in fields.items()}
    return {f["name"]: f.get("value") for f in fields if isinstance(f, dict) and "name" in f}


def _summarize_response(tool_name: str, result: Any) -> Any:
    """Devuelve una copia compacta de la respuesta MCP para inspección en la web sin saturar el navegador."""
    if tool_name == "query_results" and isinstance(result, dict):
        rows = result.get("rows", [])
        if isinstance(rows, list) and len(rows) > 5:
            return {
                **result,
                "rows": rows[:3],
                "_rows_truncated": True,
                "_total_rows_in_page": len(rows),
                "_note": f"Mostrando 3 de {len(rows)} filas de esta página para legibilidad",
            }
    return result


class GmatMcpClient:
    """Cliente MCP 100% JSON: crea objetos, campos y comandos directamente sobre worker.py sin generar .script."""

    def __init__(
        self,
        mcp_repo: Path | None = None,
        config_path: Path | None = None,
        profile_id: str = "nasa-r2026a",
    ) -> None:
        default_repo = Path(__file__).resolve().parents[2] / "MCP-GMAT"
        self.mcp_repo = mcp_repo or default_repo
        self.config_path = config_path or (self.mcp_repo / "profiles.local.toml")
        self.profile_id = profile_id
        self._stack: AsyncExitStack | None = None
        self._mcp: ClientSession | None = None
        self.session_id: str | None = None
        self.engine_info: dict[str, Any] = {}
        self.startup_trace: list[dict[str, Any]] = []
        self._has_run = False

    async def __aenter__(self) -> "GmatMcpClient":
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "gmat_mcp.cli",
                "--config",
                str(self.config_path),
                "serve",
                "--transport",
                "stdio",
            ],
            cwd=str(self.mcp_repo),
        )
        self._stack = AsyncExitStack()
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._mcp = await self._stack.enter_async_context(ClientSession(read, write))
        await self._mcp.initialize()

        self.startup_trace = []
        sess = await self._call(
            "create_session",
            {"profile_id": self.profile_id},
            log=self.startup_trace,
            phase="startup",
            direction="ida",
            summary=f"Abre sesión GMAT con perfil '{self.profile_id}'",
        )
        self.session_id = sess["session_id"]
        self.engine_info = sess.get("engine", {})
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self._mcp is not None and self.session_id is not None:
                await self._call("close_session", {"session_id": self.session_id})
        finally:
            self.session_id = None
            if self._stack is not None:
                await self._stack.aclose()
                self._stack = None

    async def _call(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        log: list[dict[str, Any]] | None = None,
        *,
        phase: str = "mcp",
        direction: Literal["ida", "vuelta"] = "ida",
        summary: str = "",
    ) -> Any:
        assert self._mcp is not None
        t0 = time.perf_counter()
        res = await self._mcp.call_tool(tool_name, arguments)
        parsed = _parse_tool_result(res)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if log is not None:
            log.append(
                {
                    "seq": len(log) + 1,
                    "phase": phase,
                    "direction": direction,
                    "summary": summary or f"Llama a herramienta MCP '{tool_name}'",
                    "tool": tool_name,
                    "arguments": arguments,
                    "response": _summarize_response(tool_name, parsed),
                    "elapsed_ms": elapsed_ms,
                }
            )
        return parsed

    async def get_catalog(self) -> dict[str, Any]:
        """Consulta en vivo a GMAT qué propagadores, cuerpos y sistemas de coordenadas soporta."""
        assert self.session_id is not None
        sid = self.session_id
        catalog_trace: list[dict[str, Any]] = list(self.startup_trace)
        classes_res = await self._call(
            "list_classes",
            {"session_id": sid, "type": "Propagator"},
            log=catalog_trace,
            phase="catalog",
            direction="vuelta",
            summary="Consulta a GMAT las clases de Propagator disponibles",
        )
        all_props = classes_res.get("classes", [])
        # Filtramos los integradores numéricos compatibles con Prop.Type
        propagators = [p for p in GMAT_PROPAGATORS if p in all_props] or GMAT_PROPAGATORS
        bodies_res = await self._call(
            "list_objects",
            {"session_id": sid, "type": "CelestialBody"},
            log=catalog_trace,
            phase="catalog",
            direction="vuelta",
            summary="Consulta a GMAT los cuerpos celestes cargados",
        )
        cs_res = await self._call(
            "list_objects",
            {"session_id": sid, "type": "CoordinateSystem"},
            log=catalog_trace,
            phase="catalog",
            direction="vuelta",
            summary="Consulta a GMAT los sistemas de coordenadas disponibles",
        )
        return {
            "engine": {
                "version": self.engine_info.get("version"),
                "build_date": self.engine_info.get("build_date"),
                "profile_id": self.profile_id,
                "session_id": sid,
            },
            "propagators": propagators,
            "celestial_bodies": bodies_res.get("objects", ["Earth"]),
            "coordinate_systems": cs_res.get("objects", ["EarthMJ2000Eq"]),
            "state_types": ["Cartesian", "Keplerian"],
            "catalog_trace": catalog_trace,
        }

    async def simulate_orbit(self, spec: OrbitSpec) -> OrbitResult:
        """Construye y ejecuta la órbita usando exclusivamente llamadas JSON MCP (create_object/set_field/append_command)."""
        assert self.session_id is not None
        sid = self.session_id

        if spec.state_type == "Cartesian":
            state_keys = ("X", "Y", "Z", "VX", "VY", "VZ")
        elif spec.state_type == "Keplerian":
            state_keys = ("SMA", "ECC", "INC", "RAAN", "AOP", "TA")
        else:
            raise ValueError(f"state_type no soportado: {spec.state_type!r}")
        missing = [k for k in state_keys if k not in spec.state]
        if missing:
            raise ValueError(f"Faltan campos de estado para {spec.state_type}: {missing}")

        resolved_prop = resolve_gmat_propagator(spec.propagator)
        mcp_calls: list[dict[str, Any]] = []

        t0 = time.perf_counter()

        # Si ya ejecutamos otra órbita en esta sesión, limpiamos el worker antes de crear nuevos objetos
        if self._has_run:
            await self._call(
                "reset_session",
                {"session_id": sid},
                mcp_calls,
                phase="setup",
                direction="ida",
                summary="Reinicia la sesión de GMAT para limpiar objetos anteriores",
            )
        self._has_run = True

        # 1) Crear Spacecraft y configurar sus campos por JSON
        await self._call(
            "create_object",
            {"session_id": sid, "type": "Spacecraft", "name": spec.name},
            mcp_calls,
            phase="setup_spacecraft",
            direction="ida",
            summary=f"Crea objeto Spacecraft '{spec.name}' en memoria de GMAT",
        )
        sat_fields: list[tuple[str, Any]] = [
            ("DateFormat", spec.date_format),
            ("Epoch", spec.epoch),
            ("CoordinateSystem", spec.coordinate_system),
            ("DisplayStateType", spec.state_type),
        ] + [(k, float(spec.state[k])) for k in state_keys]
        for field_name, value in sat_fields:
            await self._call(
                "set_field",
                {"session_id": sid, "name": spec.name, "field": field_name, "value": value},
                mcp_calls,
                phase="setup_spacecraft",
                direction="ida",
                summary=f"Asigna {spec.name}.{field_name} = {value}",
            )

        # 2) Crear Propagator y asignar el integrador por JSON
        #    (En GMAT R2026a, PropSetup expone InitialStepSize/Accuracy como read-only en set_field directo
        #     porque pertenecen al integrador interno; el integrador se selecciona via Prop.Type)
        await self._call(
            "create_object",
            {"session_id": sid, "type": "Propagator", "name": "Prop"},
            mcp_calls,
            phase="setup_propagator",
            direction="ida",
            summary="Crea objeto Propagator 'Prop' en GMAT",
        )
        await self._call(
            "set_field",
            {"session_id": sid, "name": "Prop", "field": "Type", "value": resolved_prop},
            mcp_calls,
            phase="setup_propagator",
            direction="ida",
            summary=f"Configura integrador numérico Prop.Type = '{resolved_prop}'",
        )

        # 4) Añadir comando Propagate a la secuencia de misión por JSON
        await self._call(
            "append_command",
            {
                "session_id": sid,
                "type": "Propagate",
                "description": f"Prop({spec.name}) {{{spec.name}.ElapsedSecs = {spec.duration_s!r}}}",
            },
            mcp_calls,
            phase="setup_mission",
            direction="ida",
            summary=f"Añade comando Propagate durante {spec.duration_s} s",
        )

        # 5) Validar misión y leer estado cartesiano inicial
        await self._call(
            "validate_mission",
            {"session_id": sid},
            mcp_calls,
            phase="validate",
            direction="ida",
            summary="Valida consistencia de objetos y secuencia en GMAT",
        )
        init_obj = await self._call(
            "get_object",
            {
                "session_id": sid,
                "name": spec.name,
                "fields": ["X", "Y", "Z", "VX", "VY", "VZ"],
                "view": "configured",
            },
            mcp_calls,
            phase="validate",
            direction="vuelta",
            summary=f"Lee estado cartesiano inicial configurado de '{spec.name}' desde GMAT",
        )
        init_fields = _extract_fields(init_obj)
        initial_cartesian = {k: float(init_fields[k]) for k in ("X", "Y", "Z", "VX", "VY", "VZ")}

        # 6) Configurar captura de datos en JSON
        await self._call(
            "configure_results",
            {
                "session_id": sid,
                "spec": {
                    "datasets": [
                        {
                            "id": "orbit",
                            "spacecraft": spec.name,
                            "frame": spec.coordinate_system,
                            "body": spec.central_body,
                            "cartesian": True,
                            "keplerian": True,
                            "groundtrack": spec.collect_groundtrack,
                        }
                    ]
                },
            },
            mcp_calls,
            phase="configure_results",
            direction="ida",
            summary="Indica a GMAT qué variables registrar en el dataset 'orbit'",
        )

        # 7) Ejecutar simulación y esperar resultado
        run = await self._call(
            "run_mission",
            {"session_id": sid},
            mcp_calls,
            phase="execute",
            direction="ida",
            summary="Dispara la ejecución numérica de la misión en NASA GMAT",
        )
        run_id = run["run_id"]
        poll_count = 0
        while True:
            poll_count += 1
            run_status = await self._call(
                "get_run",
                {"run_id": run_id},
                mcp_calls,
                phase="poll_status",
                direction="vuelta",
                summary=f"Consulta estado de ejecución en GMAT (sondeo #{poll_count})",
            )
            if run_status.get("status") not in ("queued", "running"):
                break
            await asyncio.sleep(0.1)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        status = run_status.get("status", "unknown")
        native_status = run_status.get("native_status")
        if status != "succeeded":
            raise RuntimeError(f"Simulación fallida ({status}): {run_status}")

        # 8) Recuperar estado final en runtime y serie temporal completa en JSON
        final_obj = await self._call(
            "get_object",
            {
                "session_id": sid,
                "name": spec.name,
                "fields": [
                    "X",
                    "Y",
                    "Z",
                    "VX",
                    "VY",
                    "VZ",
                    "SMA",
                    "ECC",
                    "INC",
                    "RAAN",
                    "AOP",
                    "TA",
                ],
                "view": "runtime",
            },
            mcp_calls,
            phase="read_results",
            direction="vuelta",
            summary=f"Recupera estado final (runtime) de '{spec.name}' calculado por GMAT",
        )
        ff = _extract_fields(final_obj)
        final_cartesian = {k: float(ff[k]) for k in ("X", "Y", "Z", "VX", "VY", "VZ")}
        final_keplerian = {k: float(ff[k]) for k in ("SMA", "ECC", "INC", "RAAN", "AOP", "TA")}

        ds_list = await self._call(
            "list_datasets",
            {"run_id": run_id},
            mcp_calls,
            phase="read_results",
            direction="vuelta",
            summary="Lista los datasets generados por GMAT y sus estadísticas",
        )
        ds_meta = next(
            (d for d in ds_list.get("datasets", []) if d.get("id") == "orbit" or d.get("dataset_id") == "orbit"),
            {},
        )
        columns: list[str] = []
        rows: list[list[float | None]] = []
        offset = 0
        page_num = 0
        while True:
            page_num += 1
            page = await self._call(
                "query_results",
                {"run_id": run_id, "dataset_id": "orbit", "offset": offset, "limit": 500},
                mcp_calls,
                phase="read_results",
                direction="vuelta",
                summary=f"Descarga página #{page_num} de muestras orbitales (offset={offset}) desde GMAT",
            )
            if not columns:
                raw_cols = page.get("columns", [])
                columns = [
                    (c.get("expression") or c.get("name") or str(c)) if isinstance(c, dict) else str(c)
                    for c in raw_cols
                ]
            page_rows = page.get("rows", [])
            for r in page_rows:
                rows.append(r["values"] if isinstance(r, dict) and "values" in r else r)
            if not page.get("has_more"):
                break
            offset = page["next_offset"]

        return OrbitResult(
            spec=spec,
            resolved_propagator=resolved_prop,
            run_id=run_id,
            status=status,
            native_status=native_status,
            elapsed_ms=elapsed_ms,
            initial_cartesian=initial_cartesian,
            final_cartesian=final_cartesian,
            final_keplerian=final_keplerian,
            sample_count=len(rows),
            columns=columns,
            rows=rows,
            dataset_stats=ds_meta.get("statistics", {}),
            mcp_calls=mcp_calls,
        )


def orbital_period_s(sma_km: float, mu_km3_s2: float = GMAT_MU_EARTH) -> float:
    """Periodo kepleriano exacto T = 2*pi*sqrt(a^3/mu)."""
    return 2.0 * math.pi * math.sqrt((sma_km**3) / mu_km3_s2)
