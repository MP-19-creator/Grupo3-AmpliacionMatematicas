"""Benchmark 1 nucleo vs multiproceso vs GPU (GBS Kepler por lotes). Reutiliza 05_paralelizacion_gpu sin modificarlo."""
import sys, time, csv, os
from pathlib import Path
import numpy as np
PEI2 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PEI2 / "05_paralelizacion_gpu"))
N_PASOS, NL = 100, 6

def trabajo(args):
    from propagacion_gpu import propagar_lote
    r0, v0, tof, mu = args
    return propagar_lote(np, r0, v0, tof, mu, N_PASOS, NL)[0]

def preparar(ps, pl):
    from efemerides_gmat import cargar_efemerides, interpolar_hermite
    from lambert_gpu import lambert
    from porkchop import malla
    eph = cargar_efemerides()
    t0, tA = malla(ps, pl)
    T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
    E = interpolar_hermite(np, eph["t"], eph["tierra"], T0)
    J = interpolar_hermite(np, eph["t"], eph["jupiter"], TA)
    tof = (TA - T0) * 86400.0
    v1, _, _ = lambert(np, E[:, :3], J[:, :3], tof, eph["mu"])
    return E[:, :3].copy(), np.asarray(v1), tof, eph["mu"]

if __name__ == "__main__":
    import multiprocessing as mp
    from propagacion_gpu import propagar_lote, propagar_lote_kernel
    import comun
    out = []
    cp = comun.get_xp("gpu")
    pool_cache = {}
    for ps, pl, nw_list, serie in [(2.0, 5.0, [1, 2, 4, 8], True), (1.0, 1.0, [1, 2, 4, 8], True), (0.5, 0.25, [4, 8], False)]:
        r0, v0, tof, mu = preparar(ps, pl); n = len(tof)
        print("N =", n, flush=True)
        # referencia 1 nucleo (NumPy vectorizado, mismo codigo que benchmark.py)
        if serie:
            t = time.perf_counter(); ref = propagar_lote(np, r0, v0, tof, mu, N_PASOS, NL)[0]; t1 = time.perf_counter() - t
            out.append(dict(N=n, metodo="cpu_1_nucleo", workers=1, t=t1)); print(" 1 nucleo", t1, flush=True)
        else:
            t1 = 188.464  # valor guardado en benchmark_gpu.csv
            ref = None
        # multiproceso
        for nw in nw_list:
            if nw == 1: continue
            with mp.Pool(nw) as pool:
                pool.map(trabajo, [(r0[:8], v0[:8], tof[:8], mu)] * nw)  # calentamiento (import en workers)
                chunks = [(a, b, c, mu) for a, b, c in zip(np.array_split(r0, nw * 4), np.array_split(v0, nw * 4), np.array_split(tof, nw * 4))]
                t = time.perf_counter(); res = pool.map(trabajo, chunks); tp = time.perf_counter() - t
            if ref is not None:
                assert np.allclose(np.vstack(res), ref, rtol=1e-12, atol=0)
            out.append(dict(N=n, metodo="cpu_multiproceso", workers=nw, t=tp)); print(" mp", nw, tp, flush=True)
        # GPU kernel (kernel puro y con transferencias H2D + D2H)
        g = lambda: propagar_lote_kernel(cp, cp.asarray(r0), cp.asarray(v0), cp.asarray(tof), mu, N_PASOS, NL)
        r0g, v0g, tg = cp.asarray(r0), cp.asarray(v0), cp.asarray(tof)
        propagar_lote_kernel(cp, r0g, v0g, tg, mu, N_PASOS, NL); comun.sincronizar(cp)
        ts = []
        for _ in range(5):
            t = time.perf_counter(); Uf, _, _ = propagar_lote_kernel(cp, r0g, v0g, tg, mu, N_PASOS, NL); comun.sincronizar(cp); ts.append(time.perf_counter() - t)
        out.append(dict(N=n, metodo="gpu_kernel", workers=0, t=min(ts)))
        ts = []
        for _ in range(5):
            t = time.perf_counter(); Uf, _, _ = propagar_lote_kernel(cp, cp.asarray(r0), cp.asarray(v0), cp.asarray(tof), mu, N_PASOS, NL); res = cp.asnumpy(Uf); ts.append(time.perf_counter() - t)
        out.append(dict(N=n, metodo="gpu_kernel_con_transferencia", workers=0, t=min(ts)))
        if ref is not None:
            print(" max |GPU-CPU| rel", float(np.max(np.abs(res - ref) / (np.abs(ref) + 1e-30))), flush=True)
        print(" gpu", out[-2]["t"], out[-1]["t"], flush=True)
        out[-1]["t1_ref"] = t1
        for o in out:
            if o["N"] == n: o["t1_ref"] = t1
    with open(Path(__file__).parent / "benchmark_paralelo.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["N", "metodo", "workers", "t", "t1_ref"]); w.writeheader(); w.writerows(out)
