"""Fisica del problema de Kepler (dos cuerpos), sin integrador.

Solo el modelo fisico: la EDO dU/dt = F(U, t) para un estado (kepler_rhs) o para un lote de N
estados en NumPy/CuPy (F_kepler), los invariantes y las condiciones iniciales. No importa nada del
proyecto: integra quien lo llame (tests/test_gbs.py, paralelizacion/GPU/propagacion_gpu.py).
"""

from __future__ import annotations

import numpy as np

MU = 1.0  # unidades canonicas por defecto


def kepler_rhs(U: np.ndarray, _t: float, mu: float = MU) -> np.ndarray:
    """EDO de los dos cuerpos: U = [x, y, z, vx, vy, vz]."""
    r = U[:3]
    v = U[3:]
    a = -mu * r / np.linalg.norm(r) ** 3
    return np.concatenate((v, a))


def F_kepler(xp, U, mu):
    """Problema de dos cuerpos heliocentrico (solo el Sol, como PropPk_ForceModel del porkchop).
    Lote (N, 6) en NumPy o CuPy (xp). Movida tal cual desde propagacion_gpu.py."""
    r, v = U[:, :3], U[:, 3:]
    r3 = xp.linalg.norm(r, axis=1, keepdims=True) ** 3
    return xp.concatenate([v, -mu * r / r3], axis=1)


def specific_energy(U: np.ndarray, mu: float = MU) -> float:
    """Energia mecanica especifica E = v^2/2 - mu/r."""
    r = np.linalg.norm(U[:3])
    v = np.linalg.norm(U[3:])
    return 0.5 * v * v - mu / r


def periapsis_state(a: float, e: float, mu: float = MU) -> np.ndarray:
    """Estado en el periapsis de una orbita eliptica en el plano XY."""
    r_p = a * (1.0 - e)
    v_p = np.sqrt(mu / a * (1.0 + e) / (1.0 - e))
    return np.array([r_p, 0.0, 0.0, 0.0, v_p, 0.0])


def orbital_period(a: float, mu: float = MU) -> float:
    """Periodo T = 2*pi*sqrt(a^3/mu)."""
    return 2.0 * np.pi * np.sqrt(a ** 3 / mu)
