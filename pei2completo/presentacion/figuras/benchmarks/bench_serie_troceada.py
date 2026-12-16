"""Linea base honesta: 1 nucleo pero con los mismos trozos que usa el multiproceso (cabe en cache)."""
import time, csv, numpy as np, psutil
psutil.Process().nice(psutil.HIGH_PRIORITY_CLASS)
import bench_paralelo as b
from propagacion_gpu import propagar_lote
out=[]
for ps,pl,nw in [(2.0,5.0,8),(1.0,1.0,8)]:
    r0,v0,tof,mu=b.preparar(ps,pl); n=len(tof)
    for nch in (1, 8*4):
        ts=[]
        for _ in range(3):
            t=time.perf_counter()
            for a,c,d in zip(np.array_split(r0,nch),np.array_split(v0,nch),np.array_split(tof,nch)): propagar_lote(np,a,c,d,mu,b.N_PASOS,b.NL)
            ts.append(time.perf_counter()-t)
        out.append(dict(N=n,trozos=nch,t=min(ts),todas=";".join(f"{x:.2f}" for x in ts))); print(out[-1],flush=True)
with open("benchmark_serie_troceada.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
