"""gbs_error_vs_niveles en la paleta oscura de la web (deck PEI2). Ejecutar desde pei2completo/."""
import sys, numpy as np
from pathlib import Path; RAIZ = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(RAIZ / "active" / "numerical_engine")); sys.path.insert(0, str(RAIZ / "tests"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from GBS import integrate_gbs
from test_gbs import kepler_rhs
INK, INK2, INK3, SURF = "#E9EEF8", "#A3B0C8", "#6F7D99", "#0E1526"
GBS_C, RK4_C = "#F2508C", "#A3B0C8"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 13, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": INK3, "axes.facecolor": "none", "figure.facecolor": "none",
    "savefig.facecolor": "none", "grid.color": INK3, "grid.alpha": 0.25, "legend.facecolor": SURF, "legend.edgecolor": INK3,
    "legend.labelcolor": INK})
e = 0.5; U0 = np.array([1 - e, 0, 0, 0, np.sqrt((1 + e) / (1 - e)), 0])
def rk4(F, tg, U0, sub):
    U = U0.copy(); ev = 0
    for k in range(len(tg) - 1):
        h = (tg[k + 1] - tg[k]) / sub; t = tg[k]
        for _ in range(sub):
            k1 = F(U, t); k2 = F(U + h / 2 * k1, t + h / 2); k3 = F(U + h / 2 * k2, t + h / 2); k4 = F(U + h * k3, t + h)
            U = U + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4); t += h; ev += 4
    return U, ev
tg = np.linspace(0, 2 * np.pi, 41)
nls = [1, 2, 3, 4, 5, 6, 7]; g = []; ge = []
for nl in nls:
    U, ev = integrate_gbs(kepler_rhs, tg, U0, nl_fixed=nl); g.append(np.linalg.norm(U[-1] - U0)); ge.append(ev)
r = []; re = []
for s in (1, 2, 4, 8, 16, 32, 64, 128):
    U, ev = rk4(kepler_rhs, tg, U0, s); r.append(np.linalg.norm(U - U0)); re.append(ev)
print(list(zip(nls, g, ge)))
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), dpi=200)
ax[0].semilogy(nls, g, "o-", color=GBS_C, lw=2.4, ms=7)
ax[0].set_xlabel("Niveles de extrapolación k (orden 2k)"); ax[0].set_ylabel("Error de cierre, 1 periodo")
ax[1].loglog(ge, g, "o-", color=GBS_C, lw=2.4, ms=7, label="GBS, k = 1…7")
ax[1].loglog(re, r, "s--", color=RK4_C, lw=2.2, ms=6, label="RK4")
ax[1].set_xlabel("Evaluaciones de F"); ax[1].set_ylabel("Error de cierre"); ax[1].legend(fontsize=11)
for a in ax:
    a.grid(which="major"); a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(Path(__file__).resolve().parent / "gbs_error_vs_niveles_oscuro.png", transparent=True)
