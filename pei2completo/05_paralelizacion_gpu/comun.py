"""Utilidades comunes: backend de arrays (NumPy en CPU / CuPy en GPU) y ejecucion de scripts
GMAT en paralelo mediante varias sesiones del servidor MCP-GMAT."""

import asyncio
import os
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
PEI2 = AQUI.parent
MCP_GMAT_SRC = PEI2 / "MCP-GMAT" / "src"
if MCP_GMAT_SRC.is_dir() and str(MCP_GMAT_SRC) not in sys.path:
    sys.path.insert(0, str(MCP_GMAT_SRC))

GBS_DIR = PEI2 / "01_matematica_gbs"
if str(GBS_DIR) not in sys.path:
    sys.path.insert(0, str(GBS_DIR))

RESULTADOS = AQUI / "resultados"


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


# ---------------------------------------------------------------------------
# GMAT via MCP-GMAT: K sesiones (procesos GMAT independientes) en paralelo
# ---------------------------------------------------------------------------

def leer_report(path):
    """Lee un ReportFile de GMAT con cabecera y columnas separadas por espacios -> (columnas, array)."""
    lineas = [ln.split() for ln in Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lineas:
        return [], np.empty((0, 0))
    cols, filas = lineas[0], [ln for ln in lineas[1:] if len(ln) == len(lineas[0])]
    return cols, np.array(filas, dtype=float).reshape(len(filas), len(cols))


async def _ejecutar_scripts(scripts, n_sesiones, profile_id, timeout_run):
    from gmat_mcp.config import load_config
    from gmat_mcp.core import Manager
    from gmat_mcp.errors import GmatError

    config = load_config()
    if not config.profiles:
        raise RuntimeError("No hay perfiles en MCP-GMAT. Ejecuta: python -m gmat_mcp.cli init --root <GMAT>")
    profile = profile_id or next(iter(config.profiles))
    n_sesiones = max(1, min(n_sesiones, config.server.max_sessions, len(scripts)))

    manager = Manager(config)
    cola = asyncio.Queue()
    for k, s in enumerate(scripts):
        cola.put_nowait((k, s))
    resultados = [None] * len(scripts)

    async def trabajador(id_trabajador):
        sesion = (await manager.create_session(profile))["session_id"]
        try:
            while True:
                try:
                    k, script = cola.get_nowait()
                except asyncio.QueueEmpty:
                    return
                t0 = time.perf_counter()
                try:
                    await manager.load_script(sesion, text=script)
                    run = await manager.run_mission(sesion, timeout=timeout_run)
                    while run["status"] in ("queued", "running"):
                        await asyncio.sleep(0.05)
                        run = manager.get_run(run["run_id"])
                    ok, err = run["status"] == "succeeded", run.get("error")
                except GmatError as exc:
                    ok, err = False, f"[{exc.code}] {exc} {exc.details or ''}"
                resultados[k] = {"ok": ok, "error": err, "sesion": id_trabajador,
                                 "t_s": time.perf_counter() - t0}
        finally:
            try:
                await manager.close_session(sesion)
            except Exception:
                pass

    t0 = time.perf_counter()
    try:
        await asyncio.gather(*(trabajador(i) for i in range(n_sesiones)))
    finally:
        await manager.shutdown()
    return {"profile": profile, "n_sesiones": n_sesiones, "t_total_s": time.perf_counter() - t0,
            "scripts": resultados}


def ejecutar_scripts_gmat(scripts, n_sesiones=4, profile_id=None, timeout_run=None):
    """Ejecuta una lista de textos .script en GMAT repartidos entre n_sesiones procesos GMAT
    simultaneos (cada sesion de MCP-GMAT es un worker independiente). Los scripts deben escribir
    sus ReportFile en rutas absolutas. Devuelve tiempos y estado de cada script."""
    return asyncio.run(_ejecutar_scripts(list(scripts), n_sesiones, profile_id, timeout_run))


def ruta_gmat(path):
    """Ruta absoluta con '/' para poner dentro de un .script de GMAT."""
    return Path(path).resolve().as_posix()


def dir_trabajo_gmat(nombre):
    """Carpeta de trabajo para los ficheros que escribe GMAT. GMAT (R2026a) falla con rutas con
    caracteres no ASCII (acentos de OneDrive), asi que se usa el directorio temporal del sistema."""
    import tempfile
    d = Path(tempfile.gettempdir()) / "pei2_gpu_gmat" / nombre
    if not str(d).isascii():
        raise RuntimeError(f"La carpeta temporal {d} tiene caracteres no ASCII; GMAT no podra escribir ahi")
    d.mkdir(parents=True, exist_ok=True)
    return d
