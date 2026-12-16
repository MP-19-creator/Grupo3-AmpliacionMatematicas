"""Paralelizacion en CPU de GMAT (1 -> 16 nucleos) para el porkchop Tierra-Jupiter.

Solo lanza GMAT en paralelo y devuelve/guarda los tiempos en JSON (sin graficas,
listo para consumir desde active/gui_orchestrator/index.html).

Uso: python pei2completo/paralelizacion/CPU/gmat_cpu.py
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "GPU"))

from efemerides_gmat import generar_efemerides, interpolar_hermite  # noqa: E402
from gmat_paralelo import ejecutar_en_gmat  # noqa: E402
from lambert_gpu import lambert  # noqa: E402
from porkchop import malla  # noqa: E402

N_CELDAS = 240
NUCLEOS = [1, 2, 4, 8, 16]
MODO = "refinar"
LOTES_POR_NUCLEO = 2


def preparar_celdas(n_celdas=N_CELDAS):
    eph = generar_efemerides()
    t0, tA = malla()
    T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
    E = interpolar_hermite(np, eph["t"], eph["tierra"], T0)
    J = interpolar_hermite(np, eph["t"], eph["jupiter"], TA)
    v1, _, ok = lambert(np, E[:, :3], J[:, :3], (TA - T0) * 86400.0, eph["mu"])
    validas = np.flatnonzero(ok)
    idx = np.random.default_rng(0).choice(validas, size=min(n_celdas, validas.size), replace=False)
    return np.column_stack([T0[idx], TA[idx], v1[idx] - E[idx, 3:]])


def ejecutar_benchmark_cpu(n_celdas=N_CELDAS, nucleos=NUCLEOS, modo=MODO, lotes_por_nucleo=LOTES_POR_NUCLEO):
    celdas = preparar_celdas(n_celdas)
    resultados = []
    for k in nucleos:
        tam_lote = len(celdas) if k == 1 else max(1, math.ceil(len(celdas) / (k * lotes_por_nucleo)))
        res = ejecutar_en_gmat(celdas, modo=modo, n_sesiones=k, tam_lote=tam_lote, nombre=f"cpu_{k}")
        t = res["t_total_s"]
        t_ref = resultados[0]["tiempo_s"] if resultados else t
        resultados.append({
            "nucleos": k,
            "lotes": res["n_lotes"],
            "tiempo_s": round(t, 3),
            "speedup": round(t_ref / t, 3),
            "eficiencia": round((t_ref / t) / k, 3),
            "s_por_celda": round(t / len(celdas), 3),
        })
        print(f"  {k:2d} nucleo(s) | {res['n_lotes']:2d} lotes | {t:6.1f} s | x{t_ref / t:.2f}")

    salida = {"celdas": len(celdas), "modo": modo, "resultados": resultados}
    out = AQUI / "resultados" / "benchmark_cpu.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(salida, indent=2), encoding="utf-8")
    return salida


if __name__ == "__main__":
    ejecutar_benchmark_cpu()
