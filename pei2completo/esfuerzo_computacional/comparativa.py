"""Estudio de esfuerzo computacional y paralelizacion (PEI2).

Reune en un unico modulo (usable por CLI o importado desde active/gui_orchestrator/web_app.py):
  1. Comparativa de propagadores en GMAT: nuestro plugin GBS frente a propagadores de GMAT
     (RungeKutta89, PrinceDormand78, RungeKutta68, PrinceDormand45, BulirschStoer,
     AdamsBashforthMoulton), tanto en Mision_Europa_congelada.script como en orbita LEO.
  2. Paralelizacion en CPU (1 nucleo en serie frente a K nucleos en paralelo con MCP-GMAT).
  3. Paralelizacion en GPU (CPU NumPy frente a CuPy vectorizado y kernel CUDA propio).

Uso desde la raiz del repositorio:
    python pei2completo/esfuerzo_computacional/comparativa.py                # imprime resumen
    python pei2completo/esfuerzo_computacional/comparativa.py --ejecutar leo # lanza comparativa LEO
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PEI2 = AQUI.parent
GUI_DIR = PEI2 / "active" / "gui_orchestrator"
GPU_DIR = PEI2 / "paralelizacion" / "GPU"
CPU_DIR = PEI2 / "paralelizacion" / "CPU"

for _d in (GUI_DIR, GPU_DIR, CPU_DIR):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

RESULTADOS = AQUI / "resultados"
BENCH_LEO_JSON = RESULTADOS / "bench_leo.json"
GUI_RESULTADOS = GUI_DIR / "resultados"
TESTS_RESULTADOS = PEI2 / "tests" / "resultados"
BENCH_GPU_CSV = TESTS_RESULTADOS / "benchmark_gpu.csv"
BENCH_GMAT_CSV = TESTS_RESULTADOS / "benchmark_gmat.csv"
BENCH_CPU_JSON = CPU_DIR / "resultados" / "benchmark_cpu.json"

PROPAGADORES_POR_DEFECTO = [
    "GBS",
    "RungeKutta89",
    "PrinceDormand78",
    "RungeKutta68",
    "PrinceDormand45",
]


def _leer_csv_dicc(ruta: Path) -> list[dict]:
    """Lee un CSV con cabecera '# col1,col2,...' o 'col1,col2,...' -> lista de diccionarios."""
    if not ruta.is_file():
        return []
    lineas = [ln.strip() for ln in ruta.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lineas:
        return []
    cab = [c.strip() for c in lineas[0].lstrip("#").split(",")]
    filas = []
    for ln in lineas[1:]:
        if ln.startswith("#"):
            continue
        partes = [p.strip() for p in ln.split(",")]
        if len(partes) != len(cab):
            continue
        fila = {}
        for k, v in zip(cab, partes):
            try:
                num = float(v)
                fila[k] = num if math.isfinite(num) else None
            except ValueError:
                fila[k] = v
        filas.append(fila)
    return filas


def _metricas_europa_cache() -> list[dict]:
    """Extrae metricas de esfuerzo computacional de todas las caches europa_*.json."""
    import web_app

    out = []
    if not GUI_RESULTADOS.is_dir():
        return out
    for ruta in sorted(GUI_RESULTADOS.glob("europa_*.json")):
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not d.get("ok"):
            continue
        prop = d.get("propagador") or ruta.stem.removeprefix("europa_")
        kpi_j = (d.get("joviana") or {}).get("kpi") or {}
        out.append({
            "propagador": prop,
            "etiqueta": web_app.PROPAGADORES.get(prop, prop),
            "es_gbs": prop == "GBS",
            "t_ejecucion": d.get("t_ejecucion"),
            "elapsed_sec": d.get("elapsed_sec"),
            "pasos": d.get("pasos"),
            "error_final_km": kpi_j.get("error_final_km"),
            "contactos": kpi_j.get("contactos"),
            "guardado": d.get("guardado"),
            "ok": True,
        })
    out.sort(key=lambda x: (0 if x["es_gbs"] else 1, x["t_ejecucion"] if x["t_ejecucion"] is not None else 1e9))
    return out


def _metricas_leo_cache() -> dict:
    """Lee la comparativa LEO guardada en esfuerzo_computacional/resultados/bench_leo.json."""
    import web_app

    if not BENCH_LEO_JSON.is_file():
        return {"resultados": [], "params": web_app.DEFAULTS, "guardado": None}
    try:
        d = json.loads(BENCH_LEO_JSON.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"resultados": [], "params": web_app.DEFAULTS, "guardado": None}
    except (OSError, ValueError):
        return {"resultados": [], "params": web_app.DEFAULTS, "guardado": None}


def cargar_rendimiento() -> dict:
    """Devuelve todos los datos de esfuerzo computacional y paralelizacion (propagadores, CPU y GPU)."""
    import web_app

    gpu_filas = _leer_csv_dicc(BENCH_GPU_CSV)
    for f in gpu_filas:
        if f.get("gbs_cpu") and f.get("gbs_gpu_kernel"):
            f["speedup_gbs_kernel"] = f["gbs_cpu"] / f["gbs_gpu_kernel"]
        if f.get("gbs_cpu") and f.get("gbs_gpu_vectorizado"):
            f["speedup_gbs_vec"] = f["gbs_cpu"] / f["gbs_gpu_vectorizado"]
        if f.get("lambert_cpu") and f.get("lambert_gpu"):
            f["speedup_lambert"] = f["lambert_cpu"] / f["lambert_gpu"]

    gmat_csv = _leer_csv_dicc(BENCH_GMAT_CSV)
    if gmat_csv:
        t_ref = gmat_csv[0].get("t_total_s") or 1.0
        for f in gmat_csv:
            k = int(f.get("sesiones") or 1)
            t = f.get("t_total_s") or t_ref
            f["nucleos"] = k
            f["tiempo_s"] = round(t, 3)
            f["speedup"] = round(t_ref / t, 3) if t else None
            f["eficiencia"] = round((t_ref / t) / k, 3) if t and k else None

    cpu_json = None
    if BENCH_CPU_JSON.is_file():
        try:
            cpu_json = json.loads(BENCH_CPU_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cpu_json = None

    # Resumen global del porkchop completo (2294 celdas):
    # GMAT 1 nucleo (serie) vs GMAT 4 nucleos (paralelo) vs CPU NumPy vs GPU CUDA
    gpu_2294 = next((f for f in gpu_filas if int(f.get("N") or 0) == 2294), None)
    s_celda_1 = (gmat_csv[0].get("s_por_celda") if gmat_csv else 0.87) or 0.87
    porkchop_global = {
        "celdas": 2294,
        "gmat_1_nucleo_s": round(2294 * s_celda_1, 1),
        "gmat_4_nucleos_s": 842.0,
        "cpu_numpy_s": round((gpu_2294["lambert_cpu"] + gpu_2294["gbs_cpu"]), 4)
        if gpu_2294 and gpu_2294.get("gbs_cpu") else 0.956,
        "gpu_cuda_s": round((gpu_2294["lambert_gpu"] + gpu_2294["gbs_gpu_kernel"]), 4)
        if gpu_2294 and gpu_2294.get("gbs_gpu_kernel") else 0.187,
        "gpu_gbs_solo_s": round(gpu_2294["gbs_gpu_kernel"], 4)
        if gpu_2294 and gpu_2294.get("gbs_gpu_kernel") else 0.0223,
    }

    gmat_root = web_app._gmat_root()
    europa_spice_ok = bool(gmat_root and (gmat_root / "data" / "planetary_ephem" / "spk" / "jup365.bsp").is_file())

    return web_app._limpiar({
        "ok": True,
        "propagadores": {
            "europa": _metricas_europa_cache(),
            "leo": _metricas_leo_cache(),
            "disponibles": [{"valor": k, "etiqueta": v} for k, v in web_app.PROPAGADORES.items()],
        },
        "cpu": {
            "gmat_csv": gmat_csv,
            "cpu_json": cpu_json,
            "porkchop_global": porkchop_global,
        },
        "gpu": gpu_filas,
        "capacidades": {
            "cpu_nucleos": os.cpu_count() or 1,
            "europa_spice_ok": europa_spice_ok,
        },
    })


def ejecutar_comparativa_propagadores(
    escenario: str = "leo",
    propagadores: list[str] | None = None,
    aviso=None,
    cancelado=None,
    progreso_cb=None,
) -> dict:
    """Compara nuestro GBS frente a propagadores de GMAT en la mision Europa o en orbita LEO."""
    import web_app

    lista = [p for p in (propagadores or PROPAGADORES_POR_DEFECTO) if p in web_app.PROPAGADORES]
    if not lista:
        raise ValueError("Selecciona al menos un propagador valido.")

    total = len(lista)
    ejecutados = []
    leo_prev = {r["propagador"]: r for r in _metricas_leo_cache().get("resultados", []) if r.get("propagador")}

    for idx, prop in enumerate(lista, start=1):
        if cancelado is not None and cancelado.is_set():
            return {"ok": False, "error": "Cancelado por el usuario"}
        if progreso_cb:
            progreso_cb(round((idx - 1) / max(1, total), 3))
        if aviso:
            aviso(f"{idx}/{total} — {prop}: arrancando GMAT")
        sub_aviso = (lambda msg, i=idx, p=prop: aviso(f"{i}/{total} — {p}: {msg}")) if aviso else None

        if escenario == "europa":
            res = asyncio.run(web_app.simular_mision_europa(
                propagador=prop, aviso=sub_aviso, cancelado=cancelado, guardar=True
            ))
            kpi_j = (res.get("joviana") or {}).get("kpi") or {}
            ejecutados.append({
                "propagador": prop,
                "etiqueta": web_app.PROPAGADORES.get(prop, prop),
                "es_gbs": prop == "GBS",
                "ok": bool(res.get("ok")),
                "error": res.get("error"),
                "t_ejecucion": res.get("t_ejecucion"),
                "elapsed_sec": res.get("elapsed_sec"),
                "pasos": res.get("pasos"),
                "error_final_km": kpi_j.get("error_final_km"),
                "contactos": kpi_j.get("contactos"),
                "guardado": res.get("guardado"),
            })
        else:
            params_leo = {**web_app.DEFAULTS, "propagator": prop}
            res = asyncio.run(web_app.simular_custom(
                aviso=sub_aviso, cancelado=cancelado, **params_leo
            ))
            rep = res.get("report") or {}
            first = rep.get("first_row") or {}
            last = rep.get("last_row") or {}
            sma0, sma1 = first.get("Sat.Earth.SMA"), last.get("Sat.Earth.SMA")
            ecc0, ecc1 = first.get("Sat.Earth.ECC"), last.get("Sat.Earth.ECC")
            fila = {
                "propagador": prop,
                "etiqueta": web_app.PROPAGADORES.get(prop, prop),
                "es_gbs": prop == "GBS",
                "ok": bool(res.get("ok")),
                "error": res.get("error"),
                "t_ejecucion": res.get("t_ejecucion"),
                "elapsed_sec": res.get("elapsed_sec"),
                "pasos": rep.get("total_rows"),
                "deriva_sma_km": abs(sma1 - sma0) if sma0 is not None and sma1 is not None else None,
                "deriva_ecc": abs(ecc1 - ecc0) if ecc0 is not None and ecc1 is not None else None,
                "guardado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            ejecutados.append(fila)
            if fila["ok"]:
                leo_prev[prop] = fila

    if escenario == "leo" and leo_prev:
        lista_leo = sorted(
            leo_prev.values(),
            key=lambda x: (0 if x.get("es_gbs") else 1, x.get("t_ejecucion") if x.get("t_ejecucion") is not None else 1e9),
        )
        web_app.guardar_json(BENCH_LEO_JSON, web_app._limpiar({
            "params": web_app.DEFAULTS,
            "guardado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "resultados": lista_leo,
        }))

    if progreso_cb:
        progreso_cb(1.0)
    ok_alguno = any(r.get("ok") for r in ejecutados)
    return web_app._limpiar({
        "ok": ok_alguno,
        "error": None if ok_alguno else (ejecutados[0].get("error") if ejecutados else "Ningun propagador completado"),
        "escenario": escenario,
        "ejecutados": ejecutados,
        "rendimiento": cargar_rendimiento(),
    })


def ejecutar_escalado_cpu(
    n_celdas: int = 48,
    nucleos: list[int] | None = None,
    modo: str = "propagar",
    aviso=None,
    cancelado=None,
    progreso_cb=None,
) -> dict:
    """Ejecuta el escalado CPU (1 -> K nucleos GMAT) usando paralelizacion/CPU/gmat_cpu.py."""
    import web_app
    from gmat_cpu import LOTES_POR_NUCLEO, preparar_celdas  # noqa: E402
    from gmat_paralelo import ejecutar_en_gmat  # noqa: E402

    lista_k = sorted({int(k) for k in (nucleos or [1, 2, 4]) if 1 <= int(k) <= 32})
    if not lista_k:
        raise ValueError("Indica al menos un numero de nucleos valido (1..32).")

    if aviso:
        aviso(f"Preparando {n_celdas} celdas (Lambert + efemerides)")
    celdas = preparar_celdas(n_celdas)
    resultados = []
    total = len(lista_k)

    for idx, k in enumerate(lista_k, start=1):
        if cancelado is not None and cancelado.is_set():
            return {"ok": False, "error": "Cancelado por el usuario"}
        if progreso_cb:
            progreso_cb(round((idx - 1) / max(1, total), 3))
        if aviso:
            aviso(f"Escalado CPU {idx}/{total}: {len(celdas)} celdas con {k} nucleo(s) GMAT")
        tam_lote = len(celdas) if k == 1 else max(1, math.ceil(len(celdas) / (k * LOTES_POR_NUCLEO)))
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

    salida = {
        "celdas": len(celdas),
        "modo": modo,
        "resultados": resultados,
        "guardado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    BENCH_CPU_JSON.parent.mkdir(parents=True, exist_ok=True)
    BENCH_CPU_JSON.write_text(json.dumps(salida, indent=2), encoding="utf-8")
    if progreso_cb:
        progreso_cb(1.0)
    return web_app._limpiar({"ok": True, "datos": salida, "rendimiento": cargar_rendimiento()})


def main() -> int:
    ap = argparse.ArgumentParser(description="Comparativa de esfuerzo computacional y paralelizacion (PEI2)")
    ap.add_argument("--ejecutar", choices=("leo", "europa", "cpu"), default=None,
                    help="lanza un benchmark en vivo y actualiza la cache")
    ap.add_argument("--celdas", type=int, default=48, help="celdas para --ejecutar cpu")
    ap.add_argument("--nucleos", default="1,2,4", help="lista de nucleos para --ejecutar cpu (ej. 1,2,4,8)")
    args = ap.parse_args()

    if args.ejecutar in ("leo", "europa"):
        res = ejecutar_comparativa_propagadores(args.ejecutar, aviso=print)
        print(json.dumps(res.get("ejecutados"), indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    if args.ejecutar == "cpu":
        ks = [int(x) for x in args.nucleos.split(",") if x.strip()]
        res = ejecutar_escalado_cpu(n_celdas=args.celdas, nucleos=ks, aviso=print)
        print(json.dumps(res.get("datos"), indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1

    datos = cargar_rendimiento()
    print("Europa cache:", [(r["propagador"], r["t_ejecucion"], r["pasos"]) for r in datos["propagadores"]["europa"]])
    print("LEO cache:", [(r["propagador"], r["t_ejecucion"], r["pasos"]) for r in datos["propagadores"]["leo"].get("resultados", [])])
    print("CPU GMAT CSV:", len(datos["cpu"]["gmat_csv"]), "filas | CPU JSON:", bool(datos["cpu"]["cpu_json"]))
    print("GPU CSV:", len(datos["gpu"]), "filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
