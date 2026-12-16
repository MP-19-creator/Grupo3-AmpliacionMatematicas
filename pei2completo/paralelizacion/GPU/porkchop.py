"""Porkchop Tierra-Jupiter (mision Europa) en GPU + validacion en GMAT via MCP en paralelo.

Flujo:
  1. Efemerides de Tierra y Jupiter sacadas de GMAT (efemerides_gmat.py, una vez; cache en resultados/).
  2. Lambert de todas las celdas a la vez en la GPU (lambert_gpu.py).
  3. Propagacion de todas las trayectorias en la GPU con GBS, un hilo por trayectoria
     (propagacion_gpu.py): comprueba que cada solucion llega a Jupiter.
  4. (Opcional) validacion o refinado en GMAT de las celdas, repartidas entre varias sesiones
     MCP-GMAT simultaneas (gmat_paralelo.py).
  5. Figura del porkchop y ficheros de resultados en resultados/.

Uso (desde la raiz del repo):
  python pei2completo/05_paralelizacion_gpu/porkchop.py                       # solo GPU, malla de Rubén
  python pei2completo/05_paralelizacion_gpu/porkchop.py --gmat propagar       # + validar todo en GMAT
  python pei2completo/05_paralelizacion_gpu/porkchop.py --gmat refinar --muestra 200
  python pei2completo/05_paralelizacion_gpu/porkchop.py --paso-salida 0.5 --paso-llegada 0.5   # malla fina
"""

import argparse
import time
from datetime import datetime, timedelta

import numpy as np

from comun import RESULTADOS, a_numpy, get_xp, gpu_disponible, sincronizar
from efemerides_gmat import generar_efemerides, interpolar_hermite
from lambert_gpu import inclinacion, lambert
from propagacion_gpu import propagar_lote, propagar_lote_kernel

# Malla de Europa_Porkchop.script (UTCModJulian de GMAT)
SALIDA_INI, SALIDA_FIN = 32898.5, 32958.5      # 01/02/2031 - 02/04/2031
LLEGADA_INI, LLEGADA_FIN = 33598.5, 33963.5    # 01/01/2033 - 01/01/2034
EPOCA_GMAT = datetime(1941, 1, 5, 12)          # origen del ModJulian de GMAT
C3_MAX_FIG = 200.0                             # km2/s2: por encima se pinta como cresta


def fecha(mjd):
    return EPOCA_GMAT + timedelta(days=float(mjd))


def malla(paso_salida=2.0, paso_llegada=5.0):
    t0 = np.arange(SALIDA_INI, SALIDA_FIN + 1e-9, paso_salida)
    tA = np.arange(LLEGADA_INI, LLEGADA_FIN + 1e-9, paso_llegada)
    return t0, tA


def calcular_porkchop(t0, tA, dispositivo="gpu", n_pasos=100, nl=6, eph=None):
    """Lambert + propagacion GBS de todas las celdas (t0 x tA). Devuelve diccionario de arrays NumPy
    con forma (len(t0), len(tA)) y los tiempos de cada fase."""
    eph = eph or generar_efemerides()
    xp = get_xp(dispositivo)
    T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
    tiempos = {}

    sincronizar(xp); t = time.perf_counter()
    E = interpolar_hermite(xp, eph["t"], eph["tierra"], T0)
    J = interpolar_hermite(xp, eph["t"], eph["jupiter"], TA)
    tof = xp.asarray((TA - T0) * 86400.0)
    v1, v2, ok = lambert(xp, E[:, :3], J[:, :3], tof, eph["mu"])
    dv = v1 - E[:, 3:]                     # = TJI.Element1..3 del script de Rubén
    vinf = v2 - J[:, 3:]                   # v infinito de llegada respecto a Jupiter
    inc = inclinacion(xp, E[:, :3], v1)
    sincronizar(xp); tiempos["lambert_s"] = time.perf_counter() - t

    t = time.perf_counter()
    if xp is np:
        Uf, _, n_evals = propagar_lote(np, E[:, :3], v1, tof, eph["mu"], n_pasos=n_pasos, nl=nl)
    else:
        Uf, _, n_evals = propagar_lote_kernel(xp, E[:, :3], v1, tof, eph["mu"], n_pasos=n_pasos, nl=nl)
    miss = xp.linalg.norm(Uf[:, :3] - J[:, :3], axis=1)
    sincronizar(xp); tiempos["propagacion_s"] = time.perf_counter() - t

    forma = (len(t0), len(tA))
    r = {k: a_numpy(v) for k, v in dict(dv=dv, vinf=vinf, inc=inc, miss=miss, ok=ok).items()}
    return {
        "t0": t0, "tA": tA, "forma": forma,
        "dv": r["dv"].reshape(*forma, 3), "vinf": r["vinf"].reshape(*forma, 3),
        "c3": (np.linalg.norm(r["dv"], axis=1) ** 2).reshape(forma),
        "vinf_mod": np.linalg.norm(r["vinf"], axis=1).reshape(forma),
        "inc": r["inc"].reshape(forma), "miss_gbs": r["miss"].reshape(forma), "ok": r["ok"].reshape(forma),
        "tiempos": tiempos, "n_evals": n_evals, "dispositivo": dispositivo,
    }


def guardar(res, nombre="porkchop_gpu"):
    RESULTADOS.mkdir(exist_ok=True)
    np.savez(RESULTADOS / f"{nombre}.npz", **{k: v for k, v in res.items() if isinstance(v, np.ndarray)})
    T0, TA = np.meshgrid(res["t0"], res["tA"], indexing="ij")
    tabla = np.column_stack([T0.ravel(), TA.ravel(), (TA - T0).ravel(), res["dv"].reshape(-1, 3),
                             res["vinf"].reshape(-1, 3), res["c3"].ravel(), res["vinf_mod"].ravel(),
                             res["inc"].ravel(), res["miss_gbs"].ravel(), res["ok"].ravel()])
    np.savetxt(RESULTADOS / f"{nombre}.csv", tabla, delimiter=",", fmt="%.10g",
               header="t0_MJD,tA_MJD,TOF_d,dvx,dvy,dvz,vax,vay,vaz,C3_km2s2,vinf_llegada_kms,inc_deg,miss_GBS_km,valida")


def figura(res, fichero):
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    x = mdates.date2num([fecha(t) for t in res["t0"]])
    y = mdates.date2num([fecha(t) for t in res["tA"]])
    X, Y = np.meshgrid(x, y, indexing="ij")
    # Cresta de transferencias de ~180 grados: el plano de la orbita queda indefinido, C3 se dispara
    # (la misma "cresta" que salta el script de Rubén con sus dos ramas). Se enmascara para que no tape.
    cresta = ~res["ok"] | (res["c3"] > C3_MAX_FIG)
    c3 = np.where(cresta, np.nan, res["c3"])
    vinf = np.where(cresta, np.nan, res["vinf_mod"])
    tof = (Y - X)

    fig, ax = plt.subplots(figsize=(9, 6.5), dpi=150)
    niveles = [80, 82.5, 85, 90, 95, 100, 110, 120, 140, 170]
    cs = ax.contour(X, Y, c3, levels=niveles, cmap="viridis", linewidths=1.0)
    ax.clabel(cs, fmt="%g", fontsize=7)
    cv = ax.contour(X, Y, vinf, levels=np.arange(5, 11, 0.5), colors="tab:red", linewidths=0.7, linestyles="--")
    ax.clabel(cv, fmt="%g km/s", fontsize=6)
    ct = ax.contour(X, Y, tof, levels=np.arange(700, 1101, 100), colors="0.6", linewidths=0.5, linestyles=":")
    ax.clabel(ct, fmt="%g d", fontsize=6)
    i, j = np.unravel_index(np.nanargmin(c3), c3.shape)
    ax.plot(X[i, j], Y[i, j], "k*", ms=10,
            label=f"C3 mín = {c3[i, j]:.1f} km²/s² ({fecha(res['t0'][i]):%d/%m/%Y} → {fecha(res['tA'][j]):%d/%m/%Y})")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y"))
    ax.yaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    fig.autofmt_xdate()
    ax.set_xlabel("Fecha de salida de la Tierra")
    ax.set_ylabel("Fecha de llegada a Júpiter")
    ax.set_title(f"Porkchop Tierra–Júpiter: C3 de salida [km²/s²] (verde), v∞ de llegada (rojo), TOF (gris)\n"
                 f"{res['c3'].size} celdas, Lambert + GBS en {res['dispositivo'].upper()}; efemérides de GMAT (DE405)",
                 fontsize=9)
    ax.contourf(X, Y, np.where(cresta, 1.0, np.nan), levels=[0.5, 1.5], colors=["0.85"])
    ax.plot([], [], "s", color="0.85", label=f"cresta ~180° (C3 > {C3_MAX_FIG} km²/s²)")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(fichero)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dispositivo", choices=["gpu", "cpu"], default="gpu" if gpu_disponible() else "cpu")
    ap.add_argument("--paso-salida", type=float, default=2.0, help="dias (Rubén: 2)")
    ap.add_argument("--paso-llegada", type=float, default=5.0, help="dias (Rubén: 5)")
    ap.add_argument("--gmat", choices=["no", "propagar", "refinar"], default="no")
    ap.add_argument("--sesiones", type=int, default=4, help="sesiones GMAT simultaneas (max_sessions de MCP-GMAT)")
    ap.add_argument("--lote", type=int, default=40, help="celdas por script GMAT")
    ap.add_argument("--muestra", type=int, default=0, help="validar en GMAT solo N celdas al azar (0 = todas)")
    args = ap.parse_args()

    t0, tA = malla(args.paso_salida, args.paso_llegada)
    res = calcular_porkchop(t0, tA, args.dispositivo)
    tt = res["tiempos"]
    print(f"{res['c3'].size} celdas en {args.dispositivo.upper()}: Lambert {tt['lambert_s']:.3f} s, "
          f"propagacion GBS {tt['propagacion_s']:.3f} s ({res['n_evals']} evaluaciones de F por trayectoria)")
    ok = res["ok"]
    print(f"Validas: {ok.sum()}/{ok.size}; miss GBS en Júpiter: max {res['miss_gbs'][ok].max():.2e} km")
    i, j = np.unravel_index(np.argmin(np.where(ok, res["c3"], np.inf)), ok.shape)
    print(f"C3 minimo {res['c3'][i, j]:.2f} km2/s2: salida {fecha(t0[i]):%d/%m/%Y}, llegada {fecha(tA[j]):%d/%m/%Y}, "
          f"TOF {tA[j] - t0[i]:.0f} d, dv = {res['dv'][i, j].round(5)} km/s, v_inf llegada {res['vinf_mod'][i, j]:.3f} km/s")
    guardar(res)
    figura(res, RESULTADOS / "porkchop_gpu.png")
    print(f"Guardado en {RESULTADOS}")

    if args.gmat != "no":
        from gmat_paralelo import COLUMNAS, ejecutar_en_gmat
        idx = np.flatnonzero(ok.ravel())
        if args.muestra:
            idx = np.sort(np.random.default_rng(0).choice(idx, size=min(args.muestra, idx.size), replace=False))
        T0, TA = [a.ravel() for a in np.meshgrid(t0, tA, indexing="ij")]
        celdas = np.column_stack([T0[idx], TA[idx], res["dv"].reshape(-1, 3)[idx]])
        g = ejecutar_en_gmat(celdas, modo=args.gmat, n_sesiones=args.sesiones, tam_lote=args.lote)
        d = g["datos"]
        conv = d[:, 9] < 20.0
        ddv = np.linalg.norm(d[:, 3:6] - celdas[:, 2:], axis=1) * 1e3
        dvi = np.linalg.norm(d[:, 6:9] - res["vinf"].reshape(-1, 3)[idx], axis=1) * 1e3
        print(f"GMAT ({args.gmat}): {len(idx)} celdas en {g['t_total_s']:.1f} s con {g['n_sesiones']} sesiones "
              f"({g['n_lotes']} lotes) -> {g['t_total_s'] / len(idx):.2f} s/celda")
        print(f"  miss GMAT < 20 km: {conv.sum()}/{len(idx)}; miss max {np.nanmax(d[:, 9]):.3f} km; "
              f"|Δv_GMAT - Δv_GPU| max {np.nanmax(ddv):.4f} m/s; |v∞_GMAT - v∞_GPU| max {np.nanmax(dvi):.4f} m/s; "
              f"propagaciones por celda: media {np.nanmean(d[:, 11]):.2f}")
        if g["errores"]:
            print("  Errores GMAT:", g["errores"][:3])
        np.savetxt(RESULTADOS / f"porkchop_gmat_{args.gmat}.csv", d, delimiter=",", fmt="%.12g",
                   header=",".join(COLUMNAS))


if __name__ == "__main__":
    main()
