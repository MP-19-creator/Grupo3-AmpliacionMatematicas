"""Validacion rapida de GBS.py en una orbita de Kepler 3D (mu = 1, e = 0.5)."""

from __future__ import annotations

import numpy as np

from GBS import integrate_gbs

MU = 1.0


def kepler_rhs(U: np.ndarray, _t: float) -> np.ndarray:
    """EDO de los dos cuerpos: U = [x, y, z, vx, vy, vz]."""
    r = U[:3]
    v = U[3:]
    r_norm = np.linalg.norm(r)
    a = -MU * r / (r_norm ** 3)
    return np.concatenate((v, a))


def specific_energy(U: np.ndarray) -> float:
    """Energia mecanica especifica E = v^2/2 - mu/r."""
    r = np.linalg.norm(U[:3])
    v = np.linalg.norm(U[3:])
    return 0.5 * v * v - MU / r


def main() -> None:
    # Orbita eliptica con a = 1, e = 0.5, periodo exacto T = 2*pi
    e = 0.5
    U0 = np.array([1.0 - e, 0.0, 0.0, 0.0, np.sqrt((1.0 + e) / (1.0 - e)), 0.0])
    E0 = specific_energy(U0)
    t_grid = np.linspace(0.0, 2.0 * np.pi, 41)  # 40 pasos en 1 periodo

    print("=== 1) GBS modo niveles fijos (NL) tras 1 periodo ===")
    print(f"{'NL':>4} | {'Error cierre':>14} | {'Error energia':>14} | {'Esfuerzo (evals F)':>18}")
    print("-" * 60)
    fixed_errors = []
    for nl in (1, 2, 3, 4, 6):
        U, effort = integrate_gbs(kepler_rhs, t_grid, U0, nl_fixed=nl)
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
        U, effort = integrate_gbs(kepler_rhs, t_grid, U0, tol=tol)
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
