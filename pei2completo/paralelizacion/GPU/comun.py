"""Utilidades comunes: backend de arrays (NumPy en CPU / CuPy en GPU) y ejecucion de scripts
GMAT en paralelo mediante varias sesiones del servidor MCP-GMAT."""

import os
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
PEI2 = AQUI.parents[1]
for _d in (PEI2 / "active" / "numerical_engine", PEI2 / "active" / "space_physics", PEI2 / "active" / "gui_orchestrator"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

RESULTADOS = AQUI / "resultados"

# Ejecucion de GMAT via MCP: vive en active/gui_orchestrator/web_app.py (reexportado para no tocar imports)
from web_app import dir_trabajo_gmat, ejecutar_scripts_gmat, leer_report, ruta_gmat  # noqa: E402,F401


# ---------------------------------------------------------------------------
# Backend de arrays
# ---------------------------------------------------------------------------

def _preparar_cuda_path():
    """CuPy compila sus kernels con NVRTC y necesita las cabeceras CUDA. En conda-forge estan en
    <env>/Library/include (Windows) o <env>/include; si CUDA_PATH no esta definido, se apunta ahi."""
    if os.environ.get("CUDA_PATH"):
        return
    for base in (Path(sys.prefix) / "Library", Path(sys.prefix)):
        if (base / "include" / "cuda_runtime.h").is_file():
            os.environ["CUDA_PATH"] = str(base)
            return


def gpu_disponible():
    _preparar_cuda_path()
    try:
        import cupy as cp
        cp.arange(2, dtype=cp.float64).sum().item()   # fuerza compilacion de un kernel
        return True
    except Exception:
        return False


def get_xp(dispositivo="gpu"):
    """Devuelve el modulo de arrays: cupy para 'gpu' (si hay GPU) o numpy para 'cpu'."""
    if dispositivo == "gpu":
        if not gpu_disponible():
            raise RuntimeError("CuPy/GPU no disponible: instala cupy en el entorno o usa dispositivo='cpu'")
        import cupy as cp
        return cp
    return np


def a_numpy(a):
    """Copia un array de CuPy a la CPU (o devuelve el de NumPy tal cual)."""
    return a.get() if hasattr(a, "get") else np.asarray(a)


def sincronizar(xp):
    """Espera a que la GPU termine (para medir tiempos de forma honesta)."""
    if xp is not np:
        xp.cuda.Stream.null.synchronize()
