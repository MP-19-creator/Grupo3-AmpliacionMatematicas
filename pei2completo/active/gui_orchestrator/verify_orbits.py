from __future__ import annotations

import asyncio
import math
import sys
from pathlib import Path

# Permite ejecutar directamente como script: python pei2completo/active/gui_orchestrator/verify_orbits.py
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from active.gui_orchestrator.gmat_client import (
    GMAT_MU_EARTH,
    GmatMcpClient,
    OrbitResult,
    OrbitSpec,
    orbital_period_s,
)


def _norm(v: tuple[float, float, float]) -> float:
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def evaluate_invariants(res: OrbitResult, mu: float = GMAT_MU_EARTH) -> dict[str, float]:
    ic = res.initial_cartesian
    fc = res.final_cartesian

    r0 = (ic["X"], ic["Y"], ic["Z"])
    v0 = (ic["VX"], ic["VY"], ic["VZ"])
    rf = (fc["X"], fc["Y"], fc["Z"])
    vf = (fc["VX"], fc["VY"], fc["VZ"])

    dr_m = _norm((rf[0] - r0[0], rf[1] - r0[1], rf[2] - r0[2])) * 1000.0
    dv_mms = _norm((vf[0] - v0[0], vf[1] - v0[1], vf[2] - v0[2])) * 1e6

    eps0 = 0.5 * (_norm(v0) ** 2) - mu / _norm(r0)
    epsf = 0.5 * (_norm(vf) ** 2) - mu / _norm(rf)
    rel_d_eps = abs(epsf - eps0) / abs(eps0)

    h0 = _norm(_cross(r0, v0))
    hf = _norm(_cross(rf, vf))
    rel_d_h = abs(hf - h0) / h0

    # Deriva máxima de SMA y ECC a lo largo de toda la serie temporal
    sma_col = next((i for i, c in enumerate(res.columns) if c.endswith(".SMA")), None)
    ecc_col = next((i for i, c in enumerate(res.columns) if c.endswith(".ECC")), None)
    max_dsma_m = float("nan")
    max_decc = float("nan")
    if sma_col is not None and res.rows:
        smas = [float(row[sma_col]) for row in res.rows if row[sma_col] is not None]
        if smas:
            max_dsma_m = (max(smas) - min(smas)) * 1000.0
    if ecc_col is not None and res.rows:
        eccs = [float(row[ecc_col]) for row in res.rows if row[ecc_col] is not None]
        if eccs:
            max_decc = max(eccs) - min(eccs)

    return {
        "closure_pos_m": dr_m,
        "closure_vel_mms": dv_mms,
        "rel_energy_err": rel_d_eps,
        "rel_angmom_err": rel_d_h,
        "max_dsma_m": max_dsma_m,
        "max_decc": max_decc,
    }


async def main() -> None:
    r_leo = 7000.0
    v_leo = math.sqrt(GMAT_MU_EARTH / r_leo)
    t_leo = orbital_period_s(r_leo)

    a_gto = 24364.0
    t_gto = orbital_period_s(a_gto)

    a_geo = 42164.17
    t_geo = orbital_period_s(a_geo)

    cases = [
        (
            "1) LEO circular (Cartesian, 1 periodo, input='runge kuta 89')",
            OrbitSpec(
                name="SatLEO",
                state_type="Cartesian",
                state={"X": r_leo, "Y": 0.0, "Z": 0.0, "VX": 0.0, "VY": v_leo, "VZ": 0.0},
                propagator="runge kuta 89",  # Prueba el resolver difuso
                initial_step_size=30.0,
                accuracy=1e-12,
                duration_s=t_leo,
            ),
        ),
        (
            "2) GTO eliptica (Keplerian, e=0.73, 1 periodo, input='dopri 78')",
            OrbitSpec(
                name="SatGTO",
                state_type="Keplerian",
                state={
                    "SMA": a_gto,
                    "ECC": 0.73,
                    "INC": 28.5,
                    "RAAN": 45.0,
                    "AOP": 180.0,
                    "TA": 0.0,
                },
                propagator="dopri 78",  # Prueba alias
                initial_step_size=30.0,
                accuracy=1e-12,
                duration_s=t_gto,
            ),
        ),
        (
            "3) GEO casi circular (Keplerian, 1 periodo, input='rk4' paso fijo 60s)",
            OrbitSpec(
                name="SatGEO",
                state_type="Keplerian",
                state={
                    "SMA": a_geo,
                    "ECC": 0.001,
                    "INC": 0.1,
                    "RAAN": 0.0,
                    "AOP": 0.0,
                    "TA": 0.0,
                },
                propagator="rk4",
                initial_step_size=60.0,
                min_step=60.0,
                max_step=60.0,
                error_control="None",
                duration_s=t_geo,
            ),
        ),
    ]

    async with GmatMcpClient() as client:
        ver = client.engine_info.get("version", "?")
        bdate = client.engine_info.get("build_date", "?")
        print(f"Conectado a NASA GMAT {ver} ({bdate}) | Sesion: {client.session_id}\n")

        for title, spec in cases:
            res = await client.simulate_orbit(spec)
            inv = evaluate_invariants(res)
            print(f"=== {title} ===")
            print(f"  Propagador resuelto : {res.resolved_propagator}")
            print(f"  Periodo propagado   : {spec.duration_s:.3f} s ({spec.duration_s / 3600.0:.2f} h)")
            print(f"  Muestras devueltas  : {res.sample_count} | Tiempo MCP+GMAT: {res.elapsed_ms:.1f} ms")
            print(
                f"  Keplerianas finales : SMA={res.final_keplerian['SMA']:.6f} km, "
                f"ECC={res.final_keplerian['ECC']:.8f}, INC={res.final_keplerian['INC']:.6f} deg, "
                f"TA={res.final_keplerian['TA']:.4f} deg"
            )
            print(f"  Cierre 1 periodo    : |dr| = {inv['closure_pos_m']:.4e} m | |dv| = {inv['closure_vel_mms']:.4e} mm/s")
            print(
                f"  Invariantes         : |dE/E| = {inv['rel_energy_err']:.3e} | "
                f"|dh/h| = {inv['rel_angmom_err']:.3e} | "
                f"rango SMA = {inv['max_dsma_m']:.3e} m | rango ECC = {inv['max_decc']:.3e}"
            )
            print()


if __name__ == "__main__":
    asyncio.run(main())
