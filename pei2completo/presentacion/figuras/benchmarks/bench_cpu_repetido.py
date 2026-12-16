"""Repite CPU 1 nucleo vs multiproceso con prioridad alta, minimo de 3 repeticiones (la maquina estaba saturada por otros procesos)."""
import sys, time, csv, os
from pathlib import Path
import numpy as np
import bench_paralelo as b
import psutil
psutil.Process().nice(psutil.HIGH_PRIORITY_CLASS)
if __name__ == "__main__":
    import multiprocessing as mp
    from propagacion_gpu import propagar_lote
    out = []
    for ps, pl in [(2.0, 5.0), (1.0, 1.0)]:
        r0, v0, tof, mu = b.preparar(ps, pl); n = len(tof); print("N", n, flush=True)
        ts = []
        for _ in range(3):
            t = time.perf_counter(); propagar_lote(np, r0, v0, tof, mu, b.N_PASOS, b.NL); ts.append(time.perf_counter() - t)
        out.append(dict(N=n, metodo="cpu_1_nucleo", workers=1, t=min(ts), todas=";".join(f"{x:.2f}" for x in ts))); print(out[-1], flush=True)
        for nw in (2, 4, 8):
            with mp.Pool(nw) as pool:
                for p in pool.map(psutil.Process.nice, [None]*0): pass
                pool.map(b.trabajo, [(r0[:8], v0[:8], tof[:8], mu)] * nw)
                chunks = [(a, c, d, mu) for a, c, d in zip(np.array_split(r0, nw*4), np.array_split(v0, nw*4), np.array_split(tof, nw*4))]
                ts = []
                for _ in range(3):
                    t = time.perf_counter(); pool.map(b.trabajo, chunks); ts.append(time.perf_counter() - t)
            out.append(dict(N=n, metodo="cpu_multiproceso", workers=nw, t=min(ts), todas=";".join(f"{x:.2f}" for x in ts))); print(out[-1], flush=True)
    with open(Path(__file__).parent / "benchmark_cpu_repetido.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
