"""Diagramas de flujo de la PEI2 con el estilo del deck de la PEI1 (Calibri, tinta, morado, gris).

    python pei2completo/presentacion/figuras/diagramas_pei2.py

Genera en esta carpeta, en ingles (como el deck de la PEI1) y en espanol:
  arquitectura_pei2_{en,es}.png     las tres capas del problema principal (scripts 1 y 2 via MCP en GMAT)
  paralelizacion_pei2_{en,es}.png   el estudio de paralelizacion (GMAT, CPU, GPU) en cada script
Las cifras medidas salen de paralelizacion_gpu/README.md (RTX 3050 Laptop, float64, GMAT R2026a).
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

INK, ACCENT, MUTED, PAPER = "#E9EEF8", "#3B7BF2", "#A3B0C8", "#04070F"
SURF2, BOXDK, WHITE = "#152038", "#1D2A48", "#FFFFFF"
CARD, LINE, LILAC, MIST = "#0E1526", "#33415F", "#8FB3FF", "#C9D6F2"
plt.rcParams.update({"font.family": "Segoe UI", "savefig.facecolor": PAPER, "figure.facecolor": PAPER})
AQUI = Path(__file__).resolve().parent


def lienzo(w, h):
    fig = plt.figure(figsize=(w, h), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def caja(ax, x0, y0, x1, y1, fc=CARD, ec="none", ls="-", lw=1.0, r=0.10):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, ls=ls, lw=lw))


def item(ax, x0, y0, x1, y1, titulo, texto, apagado=False, fondo=SURF2):
    """Recuadro de un fichero: nombre en negrita y una o dos lineas de descripcion."""
    caja(ax, x0, y0, x1, y1, fc=fondo, ec=LINE if not apagado else MUTED, ls="--" if apagado else "-", lw=0.8)
    color = MUTED if apagado else INK
    ax.text(x0 + 0.14, y1 - 0.14, titulo, fontsize=12.5, fontweight="bold", color=color, va="top")
    ax.text(x0 + 0.14, y1 - 0.47, texto, fontsize=9.8, color=MUTED if apagado else MIST, va="top",
            linespacing=1.25)


def cabecera(ax, x0, y1, titulo, sub, invertido=False):
    ax.text(x0 + 0.2, y1 - 0.22, titulo, fontsize=17, fontweight="bold", color=PAPER if invertido else ACCENT,
            va="top")
    ax.text(x0 + 0.2, y1 - 0.62, sub, fontsize=11, color=MIST if invertido else MUTED, va="top")


def flecha(ax, puntos, color=INK, lw=1.4, ls="-"):
    """Polilinea ortogonal con punta en el ultimo tramo."""
    xs, ys = zip(*puntos)
    ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, solid_capstyle="butt")
    ax.annotate("", xy=puntos[-1], xytext=puntos[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, ls=ls, mutation_scale=13,
                                shrinkA=0, shrinkB=0))


def paso(ax, x, y, n, texto, ha="left", fondo_card=False):
    """Circulo numerado + etiqueta del paso del flujo (invertido si va sobre la tarjeta morada)."""
    circulo, numero, fondo, color = ACCENT, WHITE, (CARD if fondo_card else PAPER), INK
    ax.add_patch(plt.Circle((x, y), 0.15, fc=circulo, ec="none", zorder=5))
    ax.text(x, y - 0.005, str(n), fontsize=10, fontweight="bold", color=numero, ha="center", va="center", zorder=6)
    if texto:
        dx = 0.24 if ha == "left" else -0.24
        ax.text(x + dx, y, texto, fontsize=10.5, color=color, ha=ha, va="center", zorder=6,
                bbox=dict(fc=fondo, ec="none", pad=1.5))


# --------------------------------------------------------------------------------------------------
TXT = {
    "en": dict(
        fis=("space_physics", "the problem we solve"),
        num=("numerical_engine", "the mathematics we rely on"),
        orq=("gui_orchestrator", "the connection and the result"),
        s1=("Europa_Porkchop.script", "Script 1 · Earth → Jupiter\nSun as point mass, 31 × 74 Lambert cells"),
        s2=("Mision_Europa_congelada.script", "Script 2 · Jupiter tour\nEuropa flyby, JOI, 9 flybys"),
        kep=("kepler.py", "F(U, t), energy · for tests and GPU"),
        gbs=("GBS.py", "Gragg modified midpoint\n+ Richardson extrapolation"),
        cpp=("GBS.hpp · GBS_plugin.cpp", "the same algorithm in C++,\ncompiled to GBS.dll"),
        port="C++ port",
        cli=("gmat_client.py", "loads the .script,\nsets Prop.Type\nand paths, runs\nK MCP sessions,\nreads the reports"),
        web=("web_app.py\nindex.html", "\nporkchop\n3D Jupiter tour\nevents\ncost"),
        gmat=("NASA GMAT", "Prop.Type = GBS | RungeKutta89"),
        p=[".script files", "MCP · K sessions", "GBS.dll plugin", "reports", "data"],
    ),
    "es": dict(
        fis=("space_physics", "el problema que resolvemos"),
        num=("numerical_engine", "las matemáticas en las que nos apoyamos"),
        orq=("gui_orchestrator", "la conexión y el resultado"),
        s1=("Europa_Porkchop.script", "Script 1 · Tierra → Júpiter\nSol como masa puntual, 31 × 74 celdas de Lambert"),
        s2=("Mision_Europa_congelada.script", "Script 2 · tour joviano\nsobrevuelo de Europa, JOI, 9 sobrevuelos"),
        kep=("kepler.py", "F(U, t), energía · para tests y GPU"),
        gbs=("GBS.py", "punto medio modificado de Gragg\n+ extrapolación de Richardson"),
        cpp=("GBS.hpp · GBS_plugin.cpp", "el mismo algoritmo en C++,\ncompilado a GBS.dll"),
        port="port a C++",
        cli=("web_app.py", "cliente MCP: carga\nel .script, fija\nProp.Type y rutas,\nlanza K sesiones,\nlee los reports"),
        web=("index.html\napp.js", "\nporkchop\ntour joviano 3D\nesfuerzo\nparalelización"),
        gmat=("NASA GMAT", "Prop.Type = GBS | RungeKutta89"),
        p=["ficheros .script", "MCP · K sesiones", "plugin GBS.dll", "reports", "datos"],
    ),
}


def arquitectura(lang):
    t = TXT[lang]
    W, H = 12.6, 6.6
    fig, ax = lienzo(W, H)
    y0, y1 = 1.95, 5.95
    # Tarjetas de las tres capas
    caja(ax, 0.05, y0, 3.75, y1)
    caja(ax, 4.10, y0, 7.60, y1)
    caja(ax, 7.95, y0, 12.55, y1, fc=CARD, ec=ACCENT, lw=1.4)
    cabecera(ax, 0.05, y1, *t["fis"])
    cabecera(ax, 4.10, y1, *t["num"])
    cabecera(ax, 7.95, y1, *t["orq"])
    # space_physics
    item(ax, 0.25, 4.00, 3.55, 5.05, *t["s1"])
    item(ax, 0.25, 2.85, 3.55, 3.85, *t["s2"])
    item(ax, 0.25, 2.12, 3.55, 2.72, *t["kep"], apagado=True)
    ax.texts[-1].set_y(2.72 - 0.40)
    # numerical_engine
    item(ax, 4.30, 4.00, 7.40, 5.05, *t["gbs"])
    item(ax, 4.30, 2.30, 7.40, 3.35, *t["cpp"])
    flecha(ax, [(5.85, 4.00), (5.85, 3.35)], color=MUTED, lw=1.2)
    ax.text(5.97, 3.675, t["port"], fontsize=10, color=MUTED, va="center")
    # gui_orchestrator
    item(ax, 8.15, 2.85, 10.15, 5.05, *t["cli"])
    item(ax, 10.55, 2.85, 12.35, 5.05, *t["web"])
    flecha(ax, [(10.15, 3.95), (10.55, 3.95)], color=INK)
    # GMAT
    caja(ax, 7.95, 0.10, 10.75, 1.25, fc=BOXDK, ec=MUTED, lw=0.8)
    ax.text(9.35, 0.86, t["gmat"][0], fontsize=15, fontweight="bold", color=INK, ha="center", va="center")
    ax.text(9.35, 0.45, t["gmat"][1], fontsize=10.5, color=LILAC, ha="center", va="center")
    # Flujo
    # 1: los .script entran en gmat_client por el hueco entre tarjetas (no cruza las cabeceras)
    flecha(ax, [(1.90, y1), (1.90, 6.35), (7.775, 6.35), (7.775, 4.45), (8.15, 4.45)], color=ACCENT, lw=1.6)
    paso(ax, 4.0, 6.35, 1, t["p"][0])
    flecha(ax, [(8.70, 2.85), (8.70, 1.25)], color=INK, lw=1.6)
    flecha(ax, [(9.70, 1.25), (9.70, 2.85)], color=INK, lw=1.6)
    paso(ax, 8.70, 1.62, 2, t["p"][1], ha="right")
    paso(ax, 9.70, 2.30, 4, t["p"][3], fondo_card=True)
    flecha(ax, [(5.85, 2.30), (5.85, 0.68), (7.95, 0.68)], color=INK, lw=1.6)
    paso(ax, 5.85, 1.40, 3, t["p"][2])
    paso(ax, 10.35, 4.30, 5, "")
    fig.savefig(AQUI / f"arquitectura_pei2_{lang}_oscuro.png")
    plt.close(fig)


# --------------------------------------------------------------------------------------------------
TXT2 = {
    "en": dict(
        p1=("Script 1 · Earth → Jupiter", "2294 independent cells\nLambert seed + propagation", "independent cells"),
        p2=("Script 2 · Jupiter tour", "one chained trajectory\n21 Propagate segments", "sequential"),
        prop="× propagator: RungeKutta89 | GBS.dll",
        cab=("Back end", "Script 1 · measured, 2294 cells", "Script 2"),
        filas=[("GMAT · K MCP sessions", "1 / 2 / 4 processes in parallel"),
               ("CPU · serial", "GBS.py, one cell after another"),
               ("CPU · vectorised", "NumPy, all cells as one array"),
               ("CPU · multicore", "cells split across cores"),
               ("GPU · vectorised", "CuPy, same code as NumPy"),
               ("GPU · CUDA kernel", "one thread per trajectory")],
        s1=["4 sessions: 842 s\nvs 1.5–2.5 h serial script", "pending", "GBS 0.92 s",
            "pending", "GBS 1.5 s\n(kernel-launch bound)", "GBS 0.022 s (×41)\n×312 at 1.8·10⁵ cells"],
        s2=["pending: RK89 vs GBS\nas parallel variants", "n/a", "n/a", "n/a", "n/a", "n/a"],
        nota2="no Python physics,\neach segment needs\nthe previous one",
        pie="Measured: wall time · speed-up · accuracy (miss at Jupiter, error vs v23) · integrator steps",
        fuente="Source: paralelizacion_gpu/README.md · RTX 3050 Laptop (float64) · GMAT R2026a",
    ),
    "es": dict(
        p1=("Script 1 · Tierra → Júpiter", "2294 celdas independientes\nsemilla de Lambert + propagación", "celdas independientes"),
        p2=("Script 2 · tour joviano", "una única trayectoria encadenada\n21 tramos Propagate", "secuencial"),
        prop="× propagador: RungeKutta89 | GBS.dll",
        cab=("Backend", "Script 1 · medido, 2294 celdas", "Script 2"),
        filas=[("GMAT · K sesiones MCP", "1 / 2 / 4 procesos en paralelo"),
               ("CPU · en serie", "GBS.py, una celda tras otra"),
               ("CPU · vectorizada", "NumPy, todas las celdas en un array"),
               ("CPU · multinúcleo", "celdas repartidas entre núcleos"),
               ("GPU · vectorizada", "CuPy, mismo código que NumPy"),
               ("GPU · kernel CUDA", "un hilo por trayectoria")],
        s1=["4 sesiones: 842 s\nfrente a 1,5–2,5 h en serie", "no medido", "GBS 0,92 s\n(base: 1 núcleo)",
            "8 procesos: 1,05 s\n×5,5 con 2,2·10⁴ celdas", "GBS 1,5 s\n(limitado por lanzar kernels)", "GBS 0,022 s (×41)\n×312 con 1,8·10⁵ celdas"],
        s2=["RK89 2,4 s · GBS 5,1 s\nmisma misión", "no aplica", "no aplica", "no aplica", "no aplica",
            "no aplica"],
        nota2="sin física en Python,\ncada tramo necesita\nel anterior",
        pie="Se mide: tiempo · aceleración · precisión (miss en Júpiter, error frente a la v23) · pasos del integrador",
        fuente="Fuente: paralelizacion_gpu/README.md · RTX 3050 Laptop (float64) · GMAT R2026a",
    ),
}


def paralelizacion(lang):
    t = TXT2[lang]
    W, H = 12.6, 6.6
    fig, ax = lienzo(W, H)
    filas = t["filas"]
    xb0, xb1 = 4.15, 7.35          # backends
    xs1, xs2 = (7.55, 10.30), (10.45, 12.55)
    ytop, hf, gap = 5.55, 0.66, 0.12
    ys = [ytop - k * (hf + gap) for k in range(len(filas))]       # borde superior de cada fila
    # Cabeceras de columna
    for x, txt in ((xb0, t["cab"][0]), (xs1[0], t["cab"][1]), (xs2[0], t["cab"][2])):
        ax.text(x + 0.1, 6.05, txt, fontsize=12, fontweight="bold", color=MUTED, va="center")
    ax.plot([xb0, W - 0.05], [5.82, 5.82], color=LINE, lw=1)
    # Problemas
    caja(ax, 0.05, 3.35, 3.55, 5.55, fc=CARD, ec=ACCENT, lw=1.4)
    ax.text(0.25, 5.33, t["p1"][0], fontsize=14.5, fontweight="bold", color=ACCENT, va="top")
    ax.text(0.25, 4.88, t["p1"][1], fontsize=11, color=INK, va="top", linespacing=1.3)
    ax.text(0.25, 3.98, t["prop"], fontsize=10, color=MUTED, va="top")
    caja(ax, 0.05, 0.85, 3.55, 3.05)
    ax.text(0.25, 2.83, t["p2"][0], fontsize=14.5, fontweight="bold", color=ACCENT, va="top")
    ax.text(0.25, 2.38, t["p2"][1], fontsize=11, color=INK, va="top", linespacing=1.3)
    ax.text(0.25, 1.78, t["nota2"].replace("\n", " ", 1), fontsize=10, color=MUTED, style="italic", va="top",
            linespacing=1.2)
    ax.text(0.25, 1.20, t["prop"], fontsize=10, color=MUTED, va="top")
    # Bus del script 1 hacia todos los backends
    xbus = 3.85
    yc = [y - hf / 2 for y in ys]
    ax.plot([3.55, xbus], [4.45, 4.45], color=ACCENT, lw=1.6)
    ax.plot([xbus, xbus], [yc[0], yc[-1]], color=ACCENT, lw=1.6)
    for y in yc:
        flecha(ax, [(xbus, y), (xb0, y)], color=ACCENT, lw=1.6)
    # Script 2 solo hacia GMAT
    flecha(ax, [(3.55, 2.30), (3.70, 2.30), (3.70, yc[0] + 0.12), (xb0, yc[0] + 0.12)], color=INK, lw=1.4, ls="--")
    # Filas
    for k, ((nom, desc), y) in enumerate(zip(filas, ys)):
        gmat = k == 0
        caja(ax, xb0, y - hf, xb1, y, fc=BOXDK if gmat else CARD)
        ax.text(xb0 + 0.14, y - 0.2, nom, fontsize=12, fontweight="bold", color=INK, va="center")
        ax.text(xb0 + 0.14, y - 0.47, desc, fontsize=10, color=LILAC if gmat else MUTED, va="center")
        for (x0, x1), val in ((xs1, t["s1"][k]), (xs2, t["s2"][k])):
            pend = val.startswith(("pending", "pendiente"))
            na = val in ("n/a", "no aplica")
            fc = PAPER if na else (CARD if pend else SURF2)
            caja(ax, x0, y - hf, x1, y, fc=fc, ec=LINE if na else "none", lw=0.8)
            ax.text(x0 + 0.14, y - hf / 2, val, fontsize=10.5 if not na else 10, va="center", linespacing=1.15,
                    color=MUTED if (na or pend) else INK, fontweight="normal" if (na or pend) else "bold",
                    style="italic" if pend else "normal")
    # Pie
    ax.text(0.05, 0.42, t["pie"], fontsize=12, fontweight="bold", color=INK, va="center")
    ax.text(0.05, 0.10, t["fuente"], fontsize=9.5, color=MUTED, va="center")
    fig.savefig(AQUI / f"paralelizacion_pei2_{lang}_oscuro.png")
    plt.close(fig)


if __name__ == "__main__":
    for lang in ("es",):
        arquitectura(lang)
        paralelizacion(lang)
    print(f"PNG guardados en {AQUI}")
