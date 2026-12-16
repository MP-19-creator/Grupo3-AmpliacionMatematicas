import csv, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
D = Path(__file__).parent
BG, SURF, INK, INK2, INK3 = "#04070f", "#0e1526", "#e9eef8", "#a3b0c8", "#6f7d99"
C = dict(rk4="#a3b0c8", dp54="#ffc85a", dop="#c98b34", gbs="#f2508c", mp="#36a2e6", gpu="#3ac06e", cpu1="#a3b0c8")
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 12, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": INK3, "axes.facecolor": "none", "figure.facecolor": "none",
    "savefig.facecolor": "none", "grid.color": INK3, "grid.alpha": 0.25, "legend.facecolor": SURF, "legend.edgecolor": INK3, "legend.labelcolor": INK})
def clean(ax):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(True, which="major")
rows = list(csv.DictReader(open(D / "benchmark_precision.csv")))
def ser(name):
    r = [x for x in rows if x["metodo"] == name]
    return np.array([float(x["evals_f"]) for x in r]), np.array([float(x["t_cpu_s"]) for x in r]), np.array([float(x["err_cierre"]) for x in r])
estilos = [("RK4", "RK4 (paso fijo, 4 evals/paso)", C["rk4"], "o"), ("DP54", "Dormand-Prince 5(4)", C["dp54"], "s"),
           ("DOP853", "Dormand-Prince 8(5,3)", C["dop"], "D"), ("GBS", "GBS (40 pasos, NL = 2-8)", C["gbs"], "o")]
for xi, fn, xl in ((0, "trabajo_precision_evals.png", "Evaluaciones de f (1 periodo)"), (1, "trabajo_precision_tiempo.png", "Tiempo de CPU, 1 hilo [s]")):
    fig, ax = plt.subplots(figsize=(8, 5))
    for n, lab, col, mk in estilos:
        ev, t, e = ser(n); x = ev if xi == 0 else t
        ax.loglog(x, e, "-", marker=mk, color=col, lw=2.2, ms=7, label=lab)
    ev, t, e = ser("GBS adaptativo"); x = ev if xi == 0 else t
    ax.loglog(x, e, ls="none", marker="*", color=C["gbs"], ms=12, mfc="none", mew=1.6, label="GBS adaptativo (tol 1e-4 ... 1e-12)")
    ax.set_xlabel(xl); ax.set_ylabel("Error de cierre |U(T) - U0| [adim.]"); clean(ax)
    ax.legend(fontsize=10, loc="upper right"); fig.tight_layout(); fig.savefig(D / fn, dpi=200); plt.close(fig)
# --- paralelo
cpu1_best = {2294: 0.919122, 22326: 16.017}          # benchmark_gpu.csv (1 nucleo NumPy)
mp = {(2294, 2): 1.383964599983301, (2294, 4): 1.051362700003665, (2294, 8): 1.048324799980037,
      (22326, 2): 8.56239859998459, (22326, 4): 4.845826699980535, (22326, 8): 2.9018874999601394}   # benchmark_cpu_repetido.csv
gpu = {2294: 0.0238941, 22326: 0.0782625, 176781: 0.6065373}  # benchmark_paralelo.csv (kernel)
fig, ax = plt.subplots(figsize=(8, 5))
w = 0.2; Ns = [2294, 22326]
for i, (lab, col, f) in enumerate([("CPU 2 procesos", C["mp"], lambda n: cpu1_best[n] / mp[(n, 2)]), ("CPU 4 procesos", C["mp"], lambda n: cpu1_best[n] / mp[(n, 4)]),
                                    ("CPU 8 procesos", C["mp"], lambda n: cpu1_best[n] / mp[(n, 8)]), ("GPU (1 hilo/trayectoria)", C["gpu"], lambda n: cpu1_best[n] / gpu[n])]):
    vals = [f(n) for n in Ns]; alphas = [0.45, 0.7, 1.0, 1.0][i]
    b = ax.bar(np.arange(2) + (i - 1.5) * w, vals, w * 0.92, color=col, alpha=alphas, label=lab)
    for xx, v in zip(np.arange(2) + (i - 1.5) * w, vals): ax.text(xx, v * 1.12, f"{v:.1f}x" if v < 100 else f"{v:.0f}x", ha="center", fontsize=10, color=INK)
ax.axhline(1, color=INK2, ls="--", lw=1.3); ax.text(1.45, 1.08, "1 núcleo", color=INK2, fontsize=10, ha="right")
ax.set_yscale("log"); ax.set_ylim(0.5, 800); ax.set_xticks(range(2)); ax.set_xticklabels([f"N = {n:,}".replace(",", " ") + " trayectorias" for n in Ns])
ax.set_ylabel("Aceleración respecto a 1 núcleo [x]"); clean(ax); ax.legend(fontsize=10, loc="upper left"); fig.tight_layout(); fig.savefig(D / "speedup_paralelo.png", dpi=200); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 5))
n1 = np.array([2294, 22326, 176781]); t1 = np.array([0.919122, 16.017, 188.464])
ax.loglog(n1, t1, "-o", color=C["cpu1"], lw=2.2, ms=7, label="CPU 1 núcleo (NumPy)")
ax.loglog([2294, 22326], [mp[(2294, 8)], mp[(22326, 8)]], "-s", color=C["mp"], lw=2.2, ms=7, label="CPU 8 procesos")
ax.loglog(list(gpu), list(gpu.values()), "-D", color=C["gpu"], lw=2.2, ms=7, label="GPU RTX 3050 (kernel CUDA)")
ax.set_xlabel("N trayectorias propagadas con GBS (100 pasos, 6 niveles)"); ax.set_ylabel("Tiempo [s]"); clean(ax); ax.legend(fontsize=10)
fig.tight_layout(); fig.savefig(D / "tiempo_vs_N.png", dpi=200); plt.close(fig)
print("ok")
