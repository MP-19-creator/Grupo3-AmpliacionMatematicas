"""Pruebas de paralelizacion/GPU (sin GMAT: no necesitan MCP-GMAT ni efemerides).

    python -m pytest pei2completo/tests/test_gpu.py -v
o directamente:
    python pei2completo/tests/test_gpu.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paralelizacion" / "GPU"))

from comun import a_numpy, get_xp, gpu_disponible  # noqa: E402
from GBS import gbs_step_fixed  # noqa: E402  (active/numerical_engine, via comun)
from lambert_gpu import lambert  # noqa: E402
from propagacion_gpu import F_kepler, propagar_lote, propagar_lote_kernel  # noqa: E402

MU_SOL = 132712440017.99
MU_TIERRA = 398600.0
AU = 149597870.7
HAY_GPU = gpu_disponible()


def test_lambert_curtis_ejemplo_5_2():
    """Curtis, Orbital Mechanics for Engineering Students, ejemplo 5.2."""
    v1, v2, ok = lambert(np, [[5000, 10000, 2100]], [[-14600, 2500, 7000]], [3600.0], MU_TIERRA)
    assert ok[0]
    np.testing.assert_allclose(v1[0], [-5.9925, 1.9254, 3.2456], atol=1e-4)
    np.testing.assert_allclose(v2[0], [-3.3125, -4.1966, -0.38529], atol=1e-4)


def _casos_aleatorios(n=500, semilla=1):
    rng = np.random.default_rng(semilla)
    a1 = rng.uniform(0, 2 * np.pi, n)
    a2 = a1 + rng.uniform(0.3, 2.8, n)
    r1 = np.column_stack([AU * np.cos(a1), AU * np.sin(a1), np.zeros(n)])
    r2 = 5.2 * AU * np.column_stack([np.cos(a2), np.sin(a2), rng.uniform(-0.03, 0.03, n)])
    tof = rng.uniform(600, 1100, n) * 86400.0
    return r1, r2, tof


def test_lambert_gbs_llega_al_objetivo():
    """La solucion de Lambert, propagada con el GBS en lote, llega a r2 (miss < 1 km)."""
    r1, r2, tof = _casos_aleatorios()
    v1, _, ok = lambert(np, r1, r2, tof, MU_SOL)
    Uf, _, _ = propagar_lote(np, r1, v1, tof, MU_SOL, n_pasos=100)
    miss = np.linalg.norm(Uf[:, :3] - r2, axis=1)[ok]
    assert ok.mean() > 0.95
    assert miss.max() < 1.0


def test_gbs_lote_igual_que_gbs_py():
    """El GBS vectorizado reproduce paso a paso gbs_step_fixed de active/numerical_engine/GBS.py."""
    r1, r2, tof = _casos_aleatorios(n=3)
    v1, _, _ = lambert(np, r1, r2, tof, MU_SOL)
    U0 = np.concatenate([r1, v1], axis=1)
    Uf, _, _ = propagar_lote(np, r1, v1, tof, MU_SOL, n_pasos=20, nl=5)
    for i in range(3):
        F = lambda U, t, s=tof[i]: s * F_kepler(np, U[None, :], MU_SOL)[0]
        U = U0[i]
        for k in range(20):
            U, _ = gbs_step_fixed(F, k / 20, (k + 1) / 20, U, nl=5)
        np.testing.assert_allclose(Uf[i], U, rtol=1e-11)


def test_cpu_y_gpu_coinciden():
    if not HAY_GPU:
        print("  (sin GPU: se omite)")
        return
    cp = get_xp("gpu")
    r1, r2, tof = _casos_aleatorios()
    v1c, v2c, okc = lambert(np, r1, r2, tof, MU_SOL)
    v1g, v2g, okg = lambert(cp, r1, r2, tof, MU_SOL)
    assert (a_numpy(okg) == okc).all()
    np.testing.assert_allclose(a_numpy(v1g), v1c, rtol=1e-9)
    Uc, _, _ = propagar_lote(np, r1, v1c, tof, MU_SOL, n_pasos=50)
    Ug, _, _ = propagar_lote_kernel(cp, r1, v1c, tof, MU_SOL, n_pasos=50)
    np.testing.assert_allclose(a_numpy(Ug), Uc, rtol=1e-9)


if __name__ == "__main__":
    pruebas = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for prueba in pruebas:
        prueba()
        print(f"OK  {prueba.__name__}")
    print(f"{len(pruebas)} pruebas superadas (GPU: {'si' if HAY_GPU else 'no'})")
