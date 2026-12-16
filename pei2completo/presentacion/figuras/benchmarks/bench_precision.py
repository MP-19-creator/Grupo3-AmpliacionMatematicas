"""Trabajo-precision: Kepler e=0.5, a=1, mu=1, 1 periodo (T=2pi). Error = |U(T)-U0| (solucion exacta: cierre de la orbita).
Metodos: RK4 clasico (paso fijo), DP54 (scipy RK45 = Dormand-Prince 5(4)), DOP853 (Dormand-Prince 8(5,3)), GBS.py (niveles fijos, 40 pasos)
y GBS.py adaptativo (tol). Tiempo = reloj de pared (perf_counter), minimo de 7 ejecuciones, un solo hilo, f en Python/NumPy."""
import sys, time, csv, psutil
psutil.Process().nice(psutil.HIGH_PRIORITY_CLASS)
import sys, time, csv
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
PEI2 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PEI2 / "01_matematica_gbs"))
from GBS import integrate_gbs
e = 0.5
U0 = np.array([1 - e, 0, 0, 0, np.sqrt((1 + e) / (1 - e)), 0.0]); T = 2 * np.pi
cnt = [0]
def f(t, U):
    cnt[0] += 1
    r = U[:3]; return np.concatenate((U[3:], -r / np.linalg.norm(r) ** 3))
def en(U): return 0.5 * U[3:] @ U[3:] - 1 / np.linalg.norm(U[:3])
E0 = en(U0)
def rk4(n):
    h = T / n; U = U0.copy()
    for i in range(n):
        k1 = f(0, U); k2 = f(0, U + h / 2 * k1); k3 = f(0, U + h / 2 * k2); k4 = f(0, U + h * k3)
        U = U + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return U, n
def scipy_run(method, tol):
    s = solve_ivp(f, (0, T), U0, method=method, rtol=tol, atol=tol, first_step=None)
    return s.y[:, -1], len(s.t) - 1
def gbs_fixed(nl, nsteps=40):
    U, ev = integrate_gbs(lambda U, t: f(t, U), np.linspace(0, T, nsteps + 1), U0, nl_fixed=nl); return U[-1], nsteps
def gbs_adapt(tol):
    U, ev = integrate_gbs(lambda U, t: f(t, U), np.linspace(0, T, 41), U0, tol=tol); return U[-1], 40
rows = []
def run(name, par, fn):
    best = 1e9
    for _ in range(7):
        cnt[0] = 0; t = time.perf_counter(); U, steps = fn(); dt = time.perf_counter() - t; best = min(best, dt)
    rows.append(dict(metodo=name, parametro=par, pasos=steps, evals_f=cnt[0], t_cpu_s=best, err_cierre=float(np.linalg.norm(U - U0)), err_energia=abs(en(U) - E0)))
    print(rows[-1], flush=True)
for n in (50, 100, 200, 400, 800, 1600, 3200, 6400): run("RK4", f"n={n}", lambda n=n: rk4(n))
for tol in (1e-4, 1e-6, 1e-8, 1e-10, 1e-12): run("DP54", f"tol={tol:g}", lambda tol=tol: scipy_run("RK45", tol))
for tol in (1e-4, 1e-6, 1e-8, 1e-10, 1e-12, 1e-13): run("DOP853", f"tol={tol:g}", lambda tol=tol: scipy_run("DOP853", tol))
for nl in (2, 3, 4, 5, 6, 8): run("GBS", f"NL={nl}, 40 pasos", lambda nl=nl: gbs_fixed(nl))
for tol in (1e-4, 1e-7, 1e-10, 1e-12): run("GBS adaptativo", f"tol={tol:g}", lambda tol=tol: gbs_adapt(tol))
with open(Path(__file__).parent / "benchmark_precision.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
