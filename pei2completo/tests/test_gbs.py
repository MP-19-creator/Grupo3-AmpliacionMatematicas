"""Validacion rapida de GBS.py en una orbita de Kepler 3D (mu = 1, e = 0.5).

La fisica (EDO, energia, condiciones iniciales) esta en active/space_physics/kepler.py y el
integrador en active/numerical_engine/GBS.py; este test solo los junta, fija el caso y comprueba
la convergencia de GBS.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ACTIVE = Path(__file__).resolve().parents[1] / "active"
for _d in (ACTIVE / "space_physics", ACTIVE / "numerical_engine"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from GBS import integrate_gbs  # noqa: E402
from kepler import MU, kepler_rhs, orbital_period, periapsis_state, specific_energy  # noqa: E402


def propagar_kepler(U0, t_grid, mu: float = MU, **opciones_gbs):
    """Propaga Kepler con GBS. opciones_gbs van tal cual a integrate_gbs (tol, nl_fixed, nl_max, scheme)."""
    F = lambda U, t: kepler_rhs(U, t, mu)  # noqa: E731
    return integrate_gbs(F, t_grid, U0, **opciones_gbs)


def main() -> None:
    # Orbita eliptica con a = 1, e = 0.5, periodo exacto T = 2*pi
    a, e = 1.0, 0.5
    U0 = periapsis_state(a, e)
    E0 = specific_energy(U0)
    t_grid = np.linspace(0.0, orbital_period(a), 41)  # 40 pasos en 1 periodo

    print("=== 1) GBS modo niveles fijos (NL) tras 1 periodo ===")
    print(f"{'NL':>4} | {'Error cierre':>14} | {'Error energia':>14} | {'Esfuerzo (evals F)':>18}")
    print("-" * 60)
    fixed_errors = []
    for nl in (1, 2, 3, 4, 6):
        U, effort = propagar_kepler(U0, t_grid, nl_fixed=nl)
        err_close = float(np.linalg.norm(U[-1] - U0))
        err_energy = abs(specific_energy(U[-1]) - E0)
        fixed_errors.append(err_close)
        print(f"{nl:>4} | {err_close:>14.3e} | {err_energy:>14.3e} | {effort:>18d}")

    print("\n=== 2) GBS modo adaptativo (tol) tras 1 periodo ===")
    print(f"{'tol':>8} | {'Error cierre':>14} | {'Error energia':>14} | {'Esfuerzo (evals F)':>18}")
    print("-" * 64)
    last_err = float("inf")
    last_energy_err = float("inf")
    for tol in (1e-4, 1e-7, 1e-10, 1e-12):
        U, effort = propagar_kepler(U0, t_grid, tol=tol)
        last_err = float(np.linalg.norm(U[-1] - U0))
        last_energy_err = abs(specific_energy(U[-1]) - E0)
        print(f"{tol:>8.0e} | {last_err:>14.3e} | {last_energy_err:>14.3e} | {effort:>18d}")

    # Comprobaciones basicas de convergencia y conservacion
    assert fixed_errors[-1] < fixed_errors[0], "El error deberia disminuir al subir NL"
    assert last_err < 1e-10, f"Error de cierre demasiado alto: {last_err}"
    assert last_energy_err < 1e-11, f"Deriva de energia demasiado alta: {last_energy_err}"
    print("\n[OK] Validacion de GBS.py superada.")


if __name__ == "__main__":
    main()
