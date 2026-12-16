"""Esfuerzo computacional: CPU vs GPU (Lambert + propagacion GBS) y GMAT en serie vs en paralelo.

    python pei2completo/tests/benchmark_paralelizacion.py            # todo
    python pei2completo/tests/benchmark_paralelizacion.py --sin-gmat

Salidas en resultados/: benchmark_gpu.csv, benchmark_gmat.csv y benchmark.png.
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paralelizacion" / "GPU"))

from comun import get_xp, sincronizar
from efemerides_gmat import generar_efemerides, interpolar_hermite
from lambert_gpu import lambert
from porkchop import malla
from propagacion_gpu import propagar_lote, propagar_lote_kernel

RESULTADOS = Path(__file__).resolve().parent / "resultados"

# (paso salida, paso llegada) en dias -> N celdas = 2294, 22326, 176781, 704881
MALLAS = [(2.0, 5.0), (1.0, 1.0), (0.5, 0.25), (0.25, 0.125)]
N_MAX_CPU = 200_000       # por encima la CPU tardaria minutos: no se mide
N_PASOS, NL = 100, 6


def cronometrar(fn, xp, repeticiones=3):
    fn(); sincronizar(xp)                        # calentamiento (compilacion de kernels en la GPU)
    t = []
    for _ in range(repeticiones):
        t0 = time.perf_counter(); fn(); sincronizar(xp); t.append(time.perf_counter() - t0)
    return min(t)


def bench_gpu(eph):
    filas = []
    for ps, pl in MALLAS:
        t0, tA = malla(ps, pl)
        T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
        n = T0.size
        fila = {"N": n}
        for dispositivo in ("cpu", "gpu"):
            xp = get_xp(dispositivo)
            E = interpolar_hermite(xp, eph["t"], eph["tierra"], T0)
            J = interpolar_hermite(xp, eph["t"], eph["jupiter"], TA)
            tof = xp.asarray((TA - T0) * 86400.0)
            v1, _, _ = lambert(xp, E[:, :3], J[:, :3], tof, eph["mu"])
            if dispositivo == "cpu" and n > N_MAX_CPU:
                fila.update(lambert_cpu=np.nan, gbs_cpu=np.nan)
                continue
            rep = 1 if (dispositivo == "cpu" and n > 20_000) else 3
            fila[f"lambert_{dispositivo}"] = cronometrar(
                lambda: lambert(xp, E[:, :3], J[:, :3], tof, eph["mu"]), xp, rep)
            if dispositivo == "cpu":
                fila["gbs_cpu"] = cronometrar(
                    lambda: propagar_lote(np, E[:, :3], v1, tof, eph["mu"], N_PASOS, NL), xp, rep)
            else:
                fila["gbs_gpu_vectorizado"] = cronometrar(
                    lambda: propagar_lote(xp, E[:, :3], v1, tof, eph["mu"], N_PASOS, NL), xp, 1)
                fila["gbs_gpu_kernel"] = cronometrar(
                    lambda: propagar_lote_kernel(xp, E[:, :3], v1, tof, eph["mu"], N_PASOS, NL), xp, rep)
            del E, J, tof, v1
            if dispositivo == "gpu":
                xp.get_default_memory_pool().free_all_blocks()
        filas.append(fila)
        print("  " + "  ".join(f"{k}={v:.4g}" for k, v in fila.items()))
    return filas


def bench_gmat(eph, n_celdas=48, sesiones=(1, 2, 4)):
    """Mismo subconjunto de celdas (modo propagar) con 1, 2 y 4 sesiones GMAT simultaneas."""
    from gmat_paralelo import ejecutar_en_gmat
    t0, tA = malla()
    T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
    idx = np.sort(np.random.default_rng(0).choice(T0.size, n_celdas, replace=False))
    T0, TA = T0[idx], TA[idx]
    E = interpolar_hermite(np, eph["t"], eph["tierra"], T0)
    J = interpolar_hermite(np, eph["t"], eph["jupiter"], TA)
    v1, _, _ = lambert(np, E[:, :3], J[:, :3], (TA - T0) * 86400.0, eph["mu"])
    celdas = np.column_stack([T0, TA, v1 - E[:, 3:]])
    filas = []
    for k in sesiones:
        r = ejecutar_en_gmat(celdas, modo="propagar", n_sesiones=k, tam_lote=n_celdas // 8, nombre="bench")
        filas.append({"sesiones": k, "celdas": n_celdas, "t_total_s": r["t_total_s"],
                      "s_por_celda": r["t_total_s"] / n_celdas})
        print(f"  GMAT {k} sesion(es): {r['t_total_s']:.1f} s ({r['t_total_s'] / n_celdas:.2f} s/celda)")
    return filas


def guardar_csv(filas, fichero):
    claves = list(dict.fromkeys(k for f in filas for k in f))
    datos = np.array([[f.get(k, np.nan) for k in claves] for f in filas], dtype=float)
    np.savetxt(fichero, datos, delimiter=",", fmt="%.6g", header=",".join(claves))


def figura(filas_gpu, filas_gmat, fichero):
    import matplotlib.pyplot as plt
    ncol = 2 if filas_gmat else 1
    fig, axs = plt.subplots(1, ncol, figsize=(5.5 * ncol, 4.2), dpi=150, squeeze=False)
    ax = axs[0, 0]
    N = np.array([f["N"] for f in filas_gpu])
    series = [("lambert_cpu", "Lambert CPU (NumPy)", "C0", "--"), ("lambert_gpu", "Lambert GPU (CuPy)", "C0", "-"),
              ("gbs_cpu", "GBS CPU (NumPy)", "C1", "--"),
              ("gbs_gpu_vectorizado", "GBS GPU vectorizado (CuPy)", "C2", "-."),
              ("gbs_gpu_kernel", "GBS GPU 1 hilo/trayectoria", "C1", "-")]
    for clave, etiqueta, color, estilo in series:
        y = np.array([f.get(clave, np.nan) for f in filas_gpu])
        ax.loglog(N, y, estilo, color=color, marker="o", ms=4, label=etiqueta)
    ax.set_xlabel("N trayectorias (celdas del porkchop)")
    ax.set_ylabel("Tiempo [s]")
    ax.set_title(f"CPU vs GPU (RTX 3050 Laptop, float64)\nGBS: {N_PASOS} pasos, {NL} niveles", fontsize=9)
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=7)
    if filas_gmat:
        ax = axs[0, 1]
        k = [f["sesiones"] for f in filas_gmat]
        t = [f["t_total_s"] for f in filas_gmat]
        ax.bar([str(x) for x in k], t, color="C0")
        for x, y in zip(range(len(k)), t):
            ax.text(x, y, f"{y:.0f} s\n(x{t[0] / y:.1f})", ha="center", va="bottom", fontsize=8)
        ax.set_xlabel("Sesiones GMAT simultaneas (MCP-GMAT)")
        ax.set_ylabel("Tiempo [s]")
        ax.set_title(f"GMAT: {filas_gmat[0]['celdas']} celdas validadas", fontsize=9)
        ax.set_ylim(0, max(t) * 1.25)
    fig.tight_layout()
    fig.savefig(fichero)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-gmat", action="store_true")
    args = ap.parse_args()
    eph = generar_efemerides()
    RESULTADOS.mkdir(exist_ok=True)
    print("CPU vs GPU:")
    filas_gpu = bench_gpu(eph)
    guardar_csv(filas_gpu, RESULTADOS / "benchmark_gpu.csv")
    filas_gmat = []
    if not args.sin_gmat:
        print("GMAT serie vs paralelo:")
        filas_gmat = bench_gmat(eph)
        guardar_csv(filas_gmat, RESULTADOS / "benchmark_gmat.csv")
    figura(filas_gpu, filas_gmat, RESULTADOS / "benchmark.png")
    print(f"Guardado en {RESULTADOS}")


if __name__ == "__main__":
    main()
