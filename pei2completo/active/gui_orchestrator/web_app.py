"""PEI2 — Interfaz web y cliente MCP-GMAT en un único script (solo librería estándar).

Reúne lo que antes eran dos ficheros:
  * gmat_client.py : genera el .script, lo valida y lo ejecuta en NASA GMAT mediante MCP-GMAT.
  * web_app.py     : servidor HTTP que sirve la interfaz (index.html, style.css, app.js).

Misiones
  * Customize : se genera un .script nuevo con los elementos keplerianos de la barra superior.
  * Júpiter   : se ejecutan los scripts ya definidos en ../space_physics, sin modificarlos en disco.
                Al cargarlos solo se cambia (en memoria) el tipo de propagador elegido, la ruta de
                los ReportFile (a %TEMP%, GMAT falla con rutas no ASCII) y se añade un ReportFile
                de solo lectura con los estados que necesita la vista 3D.
                  - Mision_Europa_congelada.script -> transferencia Tierra-Júpiter + observación de Europa
                El porkchop (v∞ de salida + JOI) se lee del ya calculado con Europa_Porkchop.script
                en paralelizacion/GPU/resultados.

Uso (desde la raíz del repositorio)
    python pei2completo/active/gui_orchestrator/web_app.py                 # interfaz en http://127.0.0.1:8000
    python pei2completo/active/gui_orchestrator/web_app.py --consola       # prueba rápida (antes: gmat_client.py)
    python pei2completo/active/gui_orchestrator/web_app.py --consola --mision europa --propagador PrinceDormand78

Reutilización (p. ej. desde tests/)
    from web_app import build_script, parse_report, run_simulation, run_mision_europa
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

# ---------------------------------------------------------------------------
# Rutas del proyecto
# ---------------------------------------------------------------------------

AQUI = Path(__file__).resolve().parent
PEI2 = AQUI.parents[1]
MCP_GMAT_SRC = PEI2 / "MCP-GMAT" / "src"
if MCP_GMAT_SRC.is_dir() and str(MCP_GMAT_SRC) not in sys.path:
    sys.path.insert(0, str(MCP_GMAT_SRC))

INDEX_FILE = AQUI / "index.html"
FISICA_GMAT = PEI2 / "active" / "space_physics"
SCRIPT_MISION_EUROPA = FISICA_GMAT / "Mision_Europa_congelada.script"
PORKCHOP_CSV = (  # porkchop ya calculado (mismo mallado que Europa_Porkchop.script), por orden de preferencia
    PEI2 / "paralelizacion" / "GPU" / "resultados" / "porkchop_gmat_refinar.csv",
    PEI2 / "paralelizacion" / "GPU" / "resultados" / "porkchop_gpu.csv",
)
RESULTADOS = AQUI / "resultados"  # caché JSON de las últimas ejecuciones de la interfaz

PROPAGADORES = {  # valor de Prop.Type -> etiqueta en la interfaz
    "RungeKutta89": "RungeKutta89",
    "RungeKutta68": "RungeKutta68",
    "RungeKutta56": "RungeKutta56",
    "PrinceDormand78": "PrinceDormand78",
    "PrinceDormand45": "PrinceDormand45",
    "AdamsBashforthMoulton": "AdamsBashforthMoulton",
    "BulirschStoer": "BulirschStoer",
    "GBS": "GBS (plugin DLL)",
}

DEFAULTS = {
    "sma": 7191.9388,
    "ecc": 0.0245,
    "inc": 12.85,
    "raan": 306.61,
    "aop": 314.19,
    "ta": 99.89,
    "propagator": "RungeKutta89",
    "duration_sec": 12000.0,
    "epoch": "01 Jan 2026 11:59:28.000",
}

# ---------------------------------------------------------------------------
# Constantes físicas (valores de GMAT) y del modelo de captura del porkchop
# ---------------------------------------------------------------------------

MU_TIERRA = 398600.4415  # km^3/s^2
R_TIERRA = 6378.1363  # km
MU_SOL = 132712440017.99
MU_JUPITER = 126712767.8578
R_JUPITER = 71492.0
R_EUROPA = 1560.8  # el del script
A_EUROPA = 671100.0  # radio medio de la órbita de Europa (solo para la vista aproximada)
P_EUROPA_D = 3.551181  # periodo orbital de Europa [d]
UA = 149597870.691
MJD_GMAT_A_JD = 2430000.0  # UTCModJulian de GMAT = JD - 2430000 (época 05/01/1941 12:00)
OBLICUIDAD = math.radians(23.4392911)
POLO_JUPITER = (268.056595, 64.495303)  # ascensión recta y declinación del polo (IAU, J2000) [deg]

# JOI del porkchop: inserción desde la hipérbola de llegada a una elipse rp x ra (en radios de Júpiter).
# Con 8 x 150 RJ se reproduce el porkchop de MATLAB de la misión: mínimo 10,513 km/s con salida
# el 27/02/2031 y llegada el 21/05/2033. Si se usó otra órbita de captura, basta cambiar estas dos líneas.
RP_CAPTURA_RJ = 8.0
RA_CAPTURA_RJ = 150.0
TOF_LINEAS_D = list(range(650, 1051, 50))

EPOCA_MJD_GMAT = datetime(1941, 1, 5, 12, 0, 0, tzinfo=timezone.utc)
_MESES = {m: i for i, m in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}


# ---------------------------------------------------------------------------
# Utilidades: fechas, vectores y elementos orbitales
# ---------------------------------------------------------------------------

def mjd_a_fecha(mjd: float) -> datetime:
    return EPOCA_MJD_GMAT + timedelta(days=mjd)


def fecha_iso(mjd: float) -> str:
    return mjd_a_fecha(mjd).strftime("%Y-%m-%dT%H:%M:%SZ")


def gregoriana_a_mjd(texto: str) -> float:
    """'27 Feb 2031 00:00:00.000' (UTCGregorian de GMAT) -> UTCModJulian (sin depender del locale)."""
    dia, mes, anio, hora = texto.split()[:4]
    h, m, s = hora.split(":")
    fecha = datetime(int(anio), _MESES[mes[:3].title()], int(dia), int(h), int(m), tzinfo=timezone.utc)
    fecha += timedelta(seconds=float(s))
    return (fecha - EPOCA_MJD_GMAT).total_seconds() / 86400.0


def _es_numero(texto: str) -> bool:
    try:
        float(texto)
        return True
    except ValueError:
        return False


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a):
    n = _norm(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 0 else (0.0, 0.0, 0.0)


def _matvec(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def _matmul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


_CE, _SE = math.cos(OBLICUIDAD), math.sin(OBLICUIDAD)
ECL_A_EQ = ((1.0, 0.0, 0.0), (0.0, _CE, -_SE), (0.0, _SE, _CE))  # v_eq = M · v_ecl
EQ_A_ECL = ((1.0, 0.0, 0.0), (0.0, _CE, _SE), (0.0, -_SE, _CE))


def _ejes_ecuador_jupiter():
    """Filas = ejes (en MJ2000Eq) del sistema 'ecuador de Júpiter': z = polo IAU, x = nodo con el ecuador J2000."""
    ra, dec = (math.radians(x) for x in POLO_JUPITER)
    z = (math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec))
    x = _unit(_cross((0.0, 0.0, 1.0), z))
    return (x, _cross(z, x), z)


EQ_A_JUP = _ejes_ecuador_jupiter()
ECL_A_JUP = _matmul(EQ_A_JUP, ECL_A_EQ)


def elementos(r, v, mu):
    """Elementos osculadores básicos a partir de r [km] y v [km/s]."""
    rn, vn = _norm(r), _norm(v)
    h = _cross(r, v)
    hn = _norm(h)
    ev = _mul(_sub(_mul(r, vn * vn - mu / rn), _mul(v, _dot(r, v))), 1.0 / mu)
    e = _norm(ev)
    energia = vn * vn / 2.0 - mu / rn
    a = -mu / (2.0 * energia) if abs(energia) > 1e-14 else math.inf
    inc = math.degrees(math.acos(max(-1.0, min(1.0, h[2] / hn)))) if hn > 0 else 0.0
    nodo = (-h[1], h[0], 0.0)
    raan = math.degrees(math.atan2(nodo[1], nodo[0])) % 360.0 if _norm(nodo) > 1e-9 else 0.0
    if e < 1.0 and a > 0:
        rp, ra, periodo = a * (1 - e), a * (1 + e), 2 * math.pi * math.sqrt(a ** 3 / mu)
    else:
        rp, ra, periodo = (hn * hn / mu) / (1 + e), math.inf, math.inf
    return {"a": a, "e": e, "inc": inc, "raan": raan, "rp": rp, "ra": ra, "periodo": periodo, "h": h, "ev": ev}


def puntos_orbita(r, v, mu, n=360):
    """Polilínea cerrada de la elipse osculadora que pasa por (r, v)."""
    el = elementos(r, v, mu)
    if not (el["e"] < 1 and el["a"] > 0):
        return []
    a, e = el["a"], el["e"]
    p_dir = _unit(el["ev"]) if e > 1e-9 else _unit(r)
    q_dir = _cross(_unit(el["h"]), p_dir)
    b = a * math.sqrt(1 - e * e)
    pts = []
    for k in range(n + 1):
        ang = 2 * math.pi * k / n
        x, y = a * (math.cos(ang) - e), b * math.sin(ang)
        pts.append(_add(_mul(p_dir, x), _mul(q_dir, y)))
    return pts


def joi_captura(vinf, rp_rj=RP_CAPTURA_RJ, ra_rj=RA_CAPTURA_RJ):
    """Δv de inserción en Júpiter: de la hipérbola (v∞) a la elipse rp x ra, impulso en la perijove."""
    rp, ra = rp_rj * R_JUPITER, ra_rj * R_JUPITER
    a = (rp + ra) / 2.0
    return math.sqrt(vinf * vinf + 2 * MU_JUPITER / rp) - math.sqrt(MU_JUPITER * (2 / rp - 1 / a))


# Efemérides analíticas aproximadas (JPL, Standish; 1800-2050) para la vista previa y el modo de respaldo.
# (valor J2000, tasa por siglo) de a [UA], e, I, L, longitud del perihelio y Ω [deg], eclíptica J2000.
_ELEMENTOS_JPL = {
    "tierra": ((1.00000261, 0.00000562), (0.01671123, -0.00004392), (-0.00001531, -0.01294668),
               (100.46457166, 35999.37244981), (102.93768193, 0.32327364), (0.0, 0.0)),
    "jupiter": ((5.20288700, -0.00011607), (0.04838624, -0.00013253), (1.30439695, -0.00183714),
                (34.39644051, 3034.74612775), (14.72847983, 0.21252668), (100.47390909, 0.20469106)),
}


def posicion_planeta(nombre: str, mjd: float):
    """Posición heliocéntrica aproximada (km, eclíptica J2000)."""
    tc = (mjd + MJD_GMAT_A_JD - 2451545.0) / 36525.0
    (a0, a1), (e0, e1), (i0, i1), (l0, l1), (w0, w1), (o0, o1) = _ELEMENTOS_JPL[nombre]
    a, e = (a0 + a1 * tc) * UA, e0 + e1 * tc
    inc, lon, varpi, om = math.radians(i0 + i1 * tc), l0 + l1 * tc, w0 + w1 * tc, o0 + o1 * tc
    arg_p, om = math.radians(varpi - om), math.radians(om)
    m = math.radians((lon - varpi) % 360.0)
    ea = m
    for _ in range(50):
        d = (ea - e * math.sin(ea) - m) / (1 - e * math.cos(ea))
        ea -= d
        if abs(d) < 1e-13:
            break
    xp, yp = a * (math.cos(ea) - e), a * math.sqrt(1 - e * e) * math.sin(ea)
    cw, sw, co, so, ci, si = (math.cos(arg_p), math.sin(arg_p), math.cos(om), math.sin(om),
                              math.cos(inc), math.sin(inc))
    return ((cw * co - sw * so * ci) * xp + (-sw * co - cw * so * ci) * yp,
            (cw * so + sw * co * ci) * xp + (-sw * so + cw * co * ci) * yp,
            (sw * si) * xp + (cw * si) * yp)


def _limpiar(obj):
    """Sustituye NaN/inf por None para que el JSON sea válido en el navegador."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _limpiar(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_limpiar(v) for v in obj]
    return obj


def _plano(vectores, decimales=0):
    """[(x, y, z), ...] -> [x0, y0, z0, x1, ...] redondeado (menos JSON)."""
    out = []
    for v in vectores:
        out.extend(round(c, decimales) if decimales else int(round(c)) for c in v)
    return out


def _indices_uniformes(n, maximo):
    if n <= maximo:
        return list(range(n))
    paso = (n - 1) / (maximo - 1)
    return sorted({int(round(k * paso)) for k in range(maximo)} | {n - 1})


def _indices_por_tiempo(t, maximo):
    """Índices con separación temporal mínima (para tramos con paso de integración muy irregular)."""
    if len(t) <= maximo:
        return list(range(len(t)))
    dt = (t[-1] - t[0]) / maximo
    out, ultimo = [0], t[0]
    for i in range(1, len(t) - 1):
        if t[i] - ultimo >= dt:
            out.append(i)
            ultimo = t[i]
    out.append(len(t) - 1)
    return out


def _indices_minmax(y, cubos):
    """Decimación que conserva mínimos y máximos locales (para las gráficas)."""
    n = len(y)
    if n <= 2 * cubos:
        return list(range(n))
    tam = n / cubos
    idx = {0, n - 1}
    for c in range(cubos):
        a, b = int(c * tam), min(n, int((c + 1) * tam))
        if b <= a:
            continue
        tramo = range(a, b)
        idx.add(min(tramo, key=lambda i: y[i]))
        idx.add(max(tramo, key=lambda i: y[i]))
    return sorted(idx)


def _interp(t, ts, ys):
    """Interpolación lineal escalar o vectorial en una serie ordenada."""
    if t <= ts[0]:
        return ys[0]
    if t >= ts[-1]:
        return ys[-1]
    lo, hi = 0, len(ts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ts[mid] <= t:
            lo = mid
        else:
            hi = mid
    f = (t - ts[lo]) / (ts[hi] - ts[lo]) if ts[hi] > ts[lo] else 0.0
    a, b = ys[lo], ys[hi]
    if isinstance(a, tuple):
        return tuple(a[k] + f * (b[k] - a[k]) for k in range(len(a)))
    return a + f * (b - a)


# ---------------------------------------------------------------------------
# Generación del script de la misión Customize y lectura de ReportFile
# ---------------------------------------------------------------------------

COLUMNAS_CUSTOM = ("Sat.ElapsedSecs", "Sat.EarthMJ2000Eq.X", "Sat.EarthMJ2000Eq.Y", "Sat.EarthMJ2000Eq.Z",
                   "Sat.EarthMJ2000Eq.VX", "Sat.EarthMJ2000Eq.VY", "Sat.EarthMJ2000Eq.VZ", "Sat.Earth.SMA", "Sat.Earth.ECC")
COLUMNAS_CUSTOM_EXTRA = ("Sat.UTCModJulian", "Sat.Earth.Latitude", "Sat.Earth.Longitude", "Sat.Earth.Altitude")


def build_script(report_path, extra_columnas=True, **params):
    """Construye un archivo .script de GMAT a partir de parámetros orbitales (misión Customize).

    Con extra_columnas=True el ReportFile incluye también época, latitud, longitud y altitud (traza en el mapa).
    """
    p = {**DEFAULTS, **params}
    report_posix = Path(report_path).resolve().as_posix()
    columnas = ", ".join(COLUMNAS_CUSTOM + (COLUMNAS_CUSTOM_EXTRA if extra_columnas else ()))
    return f"""% Script generado automaticamente desde active/gui_orchestrator
Create Spacecraft Sat;
Sat.DateFormat = UTCGregorian;
Sat.Epoch = '{p["epoch"]}';
Sat.CoordinateSystem = EarthMJ2000Eq;
Sat.DisplayStateType = Keplerian;
Sat.SMA = {p["sma"]};
Sat.ECC = {p["ecc"]};
Sat.INC = {p["inc"]};
Sat.RAAN = {p["raan"]};
Sat.AOP = {p["aop"]};
Sat.TA = {p["ta"]};

Create ForceModel FM;
FM.CentralBody = Earth;
FM.PrimaryBodies = {{Earth}};
FM.PointMasses = {{}};
FM.Drag = None;
FM.SRP = Off;

Create Propagator Prop;
Prop.FM = FM;
Prop.Type = {p["propagator"]};
Prop.InitialStepSize = 60;
Prop.Accuracy = 1e-11;
Prop.MinStep = 0.001;
Prop.MaxStep = 2700;
Prop.MaxStepAttempts = 50;

Create ReportFile OrbitReport;
OrbitReport.Filename = '{report_posix}';
OrbitReport.Add = {{{columnas}}};
OrbitReport.WriteHeaders = true;
OrbitReport.LeftJustify = On;
OrbitReport.FixedWidth = false;
OrbitReport.Delimiter = ' ';

BeginMissionSequence;
Propagate Prop(Sat) {{Sat.ElapsedSecs = {p["duration_sec"]}}};
"""


def parse_report(report_path, max_rows=40):
    """Lee un ReportFile de GMAT y devuelve columnas, total y una muestra de filas."""
    path = Path(report_path)
    if not path.is_file():
        return {"ok": False, "error": "GMAT no generó el reporte.", "columns": [], "total_rows": 0, "rows": []}
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lines:
        return {"ok": False, "error": "El archivo de reporte está vacío.", "columns": [], "total_rows": 0, "rows": []}

    cols = lines[0].split()
    rows = []
    for line in lines[1:]:
        parts = line.split()
        if len(parts) == len(cols):
            rows.append({c: float(v) if _es_numero(v) else v for c, v in zip(cols, parts)})

    half = max(1, max_rows // 2)
    sample = rows if len(rows) <= max_rows else rows[:half] + rows[-half:]
    return {
        "ok": True,
        "columns": cols,
        "total_rows": len(rows),
        "first_row": rows[0] if rows else None,
        "last_row": rows[-1] if rows else None,
        "rows": sample,
    }


def leer_tabla(path):
    """ReportFile numérico (cabecera + columnas) -> (columnas, filas como listas de float)."""
    path = Path(path)
    if not path.is_file():
        return [], []
    lineas = [ln.split() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lineas:
        return [], []
    cols = [] if _es_numero(lineas[0][0]) else lineas[0]
    filas = []
    for partes in (lineas if not cols else lineas[1:]):
        if cols and len(partes) != len(cols):
            continue
        try:
            filas.append([float(x) for x in partes])
        except ValueError:
            continue  # cabeceras repetidas o texto
    return cols, filas


_RE_GREG = re.compile(r"^\s*(\d{1,2} [A-Za-z]{3} \d{4} \d{1,2}:\d{2}:\d{2}(?:\.\d*)?)\s+(.*)$")


def leer_eventos_europa(path):
    """eventos_europa.txt (Report con UTCGregorian): salida, contactos y error final."""
    out = {"salida": None, "contactos": [], "fin": None}
    path = Path(path)
    if not path.is_file():
        return out
    for linea in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _RE_GREG.match(linea)
        if not m:
            continue
        try:
            mjd = gregoriana_a_mjd(m.group(1))
            valores = [float(x) for x in m.group(2).split()]
        except (ValueError, KeyError):
            continue
        if len(valores) == 6 and float(valores[0]).is_integer() and 0 < valores[0] < 100:
            k, dist, rp, ra, periodo, inc = valores
            out["contactos"].append({"k": int(k), "mjd": mjd, "dist_km": dist, "rp_km": rp, "ra_km": ra,
                                     "periodo_s": periodo, "inc_deg": inc})
        elif len(valores) == 6 and out["salida"] is None:
            out["salida"] = {"mjd": mjd, "r": valores[:3], "v": valores[3:]}
        elif len(valores) == 4:
            out["fin"] = {"mjd": mjd, "error_km": valores[0], "r": valores[1:]}
    return out


# ---------------------------------------------------------------------------
# Scripts predefinidos (active/space_physics): análisis y preparación en memoria
# ---------------------------------------------------------------------------

_RE_CREATE = re.compile(r"^\s*Create\s+(\w+)\s+([^;%\n]+);", re.M)
_RE_EPOCA = re.compile(r"^\s*Sonda\.Epoch\s*=\s*'([^']+)'", re.M)
_RE_ELEMENTO = re.compile(r"^\s*(\w+)\.Element([123])\s*=\s*([-+0-9.eE]+)", re.M)
_RE_DT = re.compile(r"^\s*'([^']*)'\s+dt\s*=\s*([-+0-9.eE]+)\s*-\s*Sonda\.UTCModJulian\s*;")
_RE_DV = re.compile(r"^\s*'(.+?) dV([XYZ])'\s+Sonda\.\w+\.V[XYZ]\s*=\s*Sonda\.\w+\.V[XYZ]\s*([+-])\s*([0-9.eE+-]+)\s*;")
_RE_SIMULADO = re.compile(r"Sobrevuelo simulado (\d+)", re.I)


def _objetos(texto, tipo):
    nombres = []
    for m in _RE_CREATE.finditer(texto):
        if m.group(1) == tipo:
            nombres += m.group(2).split()
    return nombres


def analizar_script_mision(texto):
    """Extrae del script congelado la época, la TJI, las épocas de cada tramo y todas las maniobras."""
    info = {"epoca_mjd": None, "tji": None, "tramos": [], "maniobras": [], "contactos": {},
            "t_fin_crucero": None, "t_joi": None, "t_fin": None}
    m = _RE_EPOCA.search(texto)
    if m:
        valor = m.group(1).strip()
        info["epoca_mjd"] = float(valor) if _es_numero(valor) else gregoriana_a_mjd(valor)
    elementos_burn = {}
    for nombre, k, valor in _RE_ELEMENTO.findall(texto):
        elementos_burn.setdefault(nombre, [0.0, 0.0, 0.0])[int(k) - 1] = float(valor)
    if "TJI" in elementos_burn:
        info["tji"] = elementos_burn["TJI"]
    secuencia = texto.split("BeginMissionSequence", 1)[-1]
    t_actual, dvs, orden = info["epoca_mjd"], {}, []
    for linea in secuencia.splitlines():
        md = _RE_DT.match(linea)
        if md:
            etiqueta = re.sub(r"^dt\s+(hasta\s+)?", "", md.group(1)).strip()
            t_actual = float(md.group(2))
            info["tramos"].append({"etiqueta": etiqueta, "mjd": t_actual})
            ms = _RE_SIMULADO.search(etiqueta)
            if ms:
                info["contactos"][int(ms.group(1))] = t_actual
            continue
        mv = _RE_DV.match(linea)
        if mv:
            etiqueta, eje, signo, valor = mv.groups()
            clave = (etiqueta, t_actual)
            if clave not in dvs:
                dvs[clave] = [0.0, 0.0, 0.0]
                orden.append(clave)
            dvs[clave]["XYZ".index(eje)] = float(valor) * (1.0 if signo == "+" else -1.0)
    for etiqueta, t in orden:
        dv = dvs[(etiqueta, t)]
        info["maniobras"].append({
            "nombre": etiqueta, "mjd": t, "dv": dv, "modulo": _norm(dv),
            "tipo": "asistencia" if etiqueta.lower().startswith("sobrevuelo") else "propulsiva"})
    if info["tramos"]:
        info["t_fin_crucero"] = info["tramos"][0]["mjd"]
        info["t_fin"] = info["tramos"][-1]["mjd"]
        if len(info["tramos"]) > 1:
            info["t_joi"] = info["tramos"][1]["mjd"]
    joi = next((mn for mn in info["maniobras"] if mn["nombre"].upper().startswith("JOI")), None)
    if joi:
        info["t_joi"] = joi["mjd"]
    return info


def _bloque_visualizacion(texto, carpeta, nave="Sonda"):
    """ReportFile extra (texto ASCII) con los estados que necesita la vista 3D. No toca la física."""
    if nave not in _objetos(texto, "Spacecraft"):
        return ""
    sistemas = set(_objetos(texto, "CoordinateSystem"))
    columnas = [f"{nave}.UTCModJulian"]
    if "SunEc" in sistemas:
        columnas += [f"{nave}.SunEc.{c}" for c in "XYZ"] + [f"{nave}.EarthMJ2000Ec.{c}" for c in "XYZ"]
    if "JupiterEc" in sistemas:
        columnas += [f"{nave}.JupiterEc.{c}" for c in ("X", "Y", "Z", "VX", "VY", "VZ")]
    if "EuropaEc" in sistemas:
        columnas += [f"{nave}.EuropaEc.{c}" for c in "XYZ"]
    if len(columnas) == 1:
        return ""
    ruta = (Path(carpeta) / "pei2_vis.txt").as_posix()
    return ("\n%---------- Anadido en memoria por active/gui_orchestrator/web_app.py: estados para la vista 3D (solo lectura)\n"
            "Create ReportFile PEI2_Vis;\n"
            "PEI2_Vis.SolverIterations = None;\n"
            f"PEI2_Vis.Filename = '{ruta}';\n"
            "PEI2_Vis.Precision = 16;\n"
            "PEI2_Vis.WriteHeaders = true;\n"
            "PEI2_Vis.LeftJustify = On;\n"
            "PEI2_Vis.ZeroFill = Off;\n"
            "PEI2_Vis.FixedWidth = false;\n"
            "PEI2_Vis.Delimiter = ' ';\n"
            "PEI2_Vis.WriteReport = true;\n"
            f"PEI2_Vis.Add = {{{', '.join(columnas)}}};\n\n")


def _gmat_root(profile_id=None):
    """Devuelve la carpeta raíz de GMAT del perfil activo en MCP-GMAT (o None si no hay perfil)."""
    try:
        load_config, _, _ = _importar_mcp()
        config = load_config()
        if not config.profiles:
            return None
        perfil = profile_id or next(iter(config.profiles))
        prof = config.profiles.get(perfil)
        return Path(prof.root) if prof and getattr(prof, "root", None) else None
    except Exception:
        return None


def gbs_instalado(gmat_root=None):
    """(ok, motivo): el propagador GBS es un plugin propio (GBS.dll) que no viene con GMAT."""
    root = Path(gmat_root) if gmat_root is not None else _gmat_root()
    if root is None:
        return False, "No hay perfil de MCP-GMAT (python -m gmat_mcp.cli init --root <GMAT>)."
    if not (root / "plugins" / "GBS.dll").is_file():
        return False, (f"Falta {root / 'plugins' / 'GBS.dll'}. Compílalo con "
                       "pei2completo/active/numerical_engine/gbs_gmat_plugin/build_gbs.ps1 o copia el de un compañero.")
    startup = root / "bin" / "gmat_startup_file.txt"
    try:
        registrado = re.search(r"^\s*PLUGIN\s*=\s*\S*[\\/]GBS\s*$", startup.read_text(errors="replace"),
                               flags=re.M | re.I)
    except OSError:
        registrado = None
    if not registrado:
        return False, f"GBS.dll no está registrado: añade 'PLUGIN = ../plugins/GBS' en {startup}."
    return True, None


def _comprobar_propagador(propagador):
    if propagador not in PROPAGADORES:
        raise ValueError(f"Propagador no permitido: {propagador}")
    if propagador == "GBS":
        ok, motivo = gbs_instalado()
        if not ok:
            raise ValueError(f"GBS no está disponible en este GMAT. {motivo}")


def preparar_script(texto, carpeta, propagador=None, inyectar_vis=False, gmat_root=None):
    """Copia en memoria del script: propagador elegido, rutas SPICE portables, ReportFile en `carpeta` e informe 3D."""
    carpeta = Path(carpeta)
    rutas = {}
    if gmat_root is not None:
        spk_dir = Path(gmat_root) / "data" / "planetary_ephem" / "spk"

        def _resolver_spice(m):
            prefijo, ruta_raw, sufijo = m.group(1), m.group(2), m.group(3)
            nombre = Path(ruta_raw.replace("\\", "/")).name
            candidato = spk_dir / nombre
            if candidato.is_file():
                return f"{prefijo}'{candidato.as_posix()}'{sufijo}"
            return m.group(0)

        texto = re.sub(r"^(\s*\w+\.OrbitSpiceKernelName\s*=\s*\{\s*)'([^']+)'(\s*\}\s*;)",
                       _resolver_spice, texto, flags=re.M)
    if propagador:
        for nombre in _objetos(texto, "Propagator"):
            texto = re.sub(rf"^(\s*{re.escape(nombre)}\.Type\s*=\s*)[\w.]+(\s*;)",
                           lambda m: f"{m.group(1)}{propagador}{m.group(2)}", texto, flags=re.M)
    for nombre in _objetos(texto, "ReportFile"):
        patron = re.compile(rf"^(\s*{re.escape(nombre)}\.Filename\s*=\s*)'([^']*)'", re.M)
        m = patron.search(texto)
        base = Path(m.group(2).replace("\\", "/")).name if m and m.group(2).strip() else f"{nombre}.txt"
        destino = carpeta / base
        rutas[nombre] = destino
        if m:
            texto = patron.sub(lambda mm, d=destino: f"{mm.group(1)}'{d.as_posix()}'", texto, count=1)
        else:
            texto = re.sub(rf"^(\s*Create\s+ReportFile\b[^;\n]*\b{re.escape(nombre)}\b[^;\n]*;)",
                           lambda mm, d=destino, n=nombre: f"{mm.group(1)}\n{n}.Filename = '{d.as_posix()}';",
                           texto, count=1, flags=re.M)
    for nombre in _objetos(texto, "DifferentialCorrector"):
        texto = re.sub(rf"^(\s*{re.escape(nombre)}\.ReportFile\s*=\s*)'([^']*)'",
                       lambda mm: f"{mm.group(1)}'{(carpeta / Path(mm.group(2).replace(chr(92), '/')).name).as_posix()}'",
                       texto, flags=re.M)
    if inyectar_vis:
        bloque = _bloque_visualizacion(texto, carpeta)
        if bloque:
            texto, n = re.subn(r"^(\s*BeginMissionSequence\s*;)", lambda m: bloque + m.group(1), texto,
                               count=1, flags=re.M)
            if n:
                rutas["PEI2_Vis"] = carpeta / "pei2_vis.txt"
    return texto, rutas


def temp_ascii():
    """Carpeta temporal sin caracteres no ASCII (GMAT R2026a falla con ellas, p. ej. C:\\Users\\José\\...).

    Orden: variable PEI2_TMP, %TEMP%, C:\\Users\\Public\\pei2_tmp, C:\\pei2_tmp.
    """
    candidatos = [os.environ.get("PEI2_TMP"), tempfile.gettempdir(),
                  Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "pei2_tmp",
                  Path(os.environ.get("SystemDrive", "C:") + os.sep) / "pei2_tmp"]
    for c in candidatos:
        if not c or not str(c).isascii():
            continue
        try:
            Path(c).mkdir(parents=True, exist_ok=True)
            return Path(c)
        except OSError:
            continue
    raise RuntimeError("No hay carpeta temporal sin acentos donde GMAT pueda escribir: "
                       "define la variable de entorno PEI2_TMP (p. ej. C:\\pei2_tmp).")


def _carpeta_trabajo(nombre):
    """Carpeta temporal ASCII para GMAT. Conserva solo las 3 últimas por misión."""
    base = temp_ascii() / "pei2_interfaz"
    base.mkdir(parents=True, exist_ok=True)
    previas = sorted(base.glob(f"{nombre}_*"), key=lambda p: p.stat().st_mtime)
    for vieja in previas[:-2]:
        shutil.rmtree(vieja, ignore_errors=True)
    carpeta = base / f"{nombre}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"
    carpeta.mkdir()
    return carpeta


# ---------------------------------------------------------------------------
# Ejecución genérica en GMAT mediante MCP-GMAT
# ---------------------------------------------------------------------------

def _importar_mcp():
    try:
        from gmat_mcp.config import load_config
        from gmat_mcp.core import Manager
        from gmat_mcp.errors import GmatError
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"No se pudo importar MCP-GMAT desde {MCP_GMAT_SRC} ({exc}). "
                           "Instálalo con: pip install -e pei2completo/MCP-GMAT") from exc
    return load_config, Manager, GmatError


def _texto_error(error):
    if not error:
        return "sin detalles"
    if isinstance(error, dict):
        texto = f"[{error.get('code', '?')}] {error.get('message', '')}"
        detalles = error.get("details")
        return texto + (f" | {_resumir_detalles(detalles)}" if detalles else "")
    return str(error)


def _errores_engine_log(data_dir, desde):
    """Líneas '**** ERROR ****' del engine.log de GMAT más reciente (el log nativo solo trae el traceback de Python)."""
    try:
        logs = [p for p in Path(data_dir).glob("sessions/*/workers/*/logs/engine.log") if p.stat().st_mtime >= desde]
    except OSError:
        return []
    if not logs:
        return []
    texto = max(logs, key=lambda p: p.stat().st_mtime).read_text(errors="replace")
    errores = []
    for m in re.finditer(r"\*\*\*\* ERROR \*\*\*\*\s*(.*?)(?:\n\s*in line:\s*\n\s*\"([^\"]*)\")?\n", texto):
        msg = re.sub(r"^.*?Interpreter Exception: .*?\.script: ", "", m.group(1).strip())
        errores.append(msg + (f" (línea {m.group(2).strip()})" if m.group(2) else ""))
    return errores[-5:]


def _resumir_detalles(detalles, limite=1500):
    if isinstance(detalles, dict):
        diag = detalles.get("diagnostics")
        if isinstance(diag, dict) and diag.get("text"):
            return "Log de GMAT: ..." + str(diag["text"])[-limite:]
        if isinstance(diag, dict) and diag.get("encoding") == "base64" and diag.get("content"):
            import base64
            texto = base64.b64decode(diag["content"]).decode("utf-8", errors="replace").strip()
            return "Log nativo: ..." + texto[-limite:]
    texto = str(detalles)
    return texto if len(texto) <= limite else texto[:limite] + " ..."


async def ejecutar_script_gmat(script, *, profile_id=None, timeout=None, aviso=None, cancelado=None,
                               validar=True):
    """Carga, valida y ejecuta un texto .script en una sesión nueva de MCP-GMAT.

    Devuelve ok, perfil, tiempos (total y de ejecución) y, si falla, el error y la etapa en que falló.
    """
    def etapa(texto):
        res["etapa"] = texto
        if aviso:
            aviso(texto)

    res = {"ok": False, "profile": None, "etapa": None}
    try:
        load_config, Manager, GmatError = _importar_mcp()
    except RuntimeError as exc:
        return {**res, "error": str(exc), "etapa": "importar"}
    try:
        config = load_config()
    except GmatError as exc:
        return {**res, "error": f"[{exc.code}] {exc}. Configura MCP-GMAT: python -m gmat_mcp.cli init --root <GMAT>",
                "etapa": "configuracion"}
    if not config.profiles:
        return {**res, "error": "No hay perfiles configurados en MCP-GMAT. Ejecuta: python -m gmat_mcp.cli init "
                                "--root <carpeta de GMAT>", "etapa": "configuracion"}
    perfil = profile_id or next(iter(config.profiles))
    res["profile"] = perfil
    if timeout is not None:
        timeout = min(float(timeout), float(config.server.run_timeout))
    manager, sesion, t_ejec = Manager(config), None, None
    t0, t_inicio = time.perf_counter(), time.time() - 1
    try:
        etapa(f"Arrancando GMAT (perfil {perfil})")
        sesion = (await manager.create_session(perfil))["session_id"]
        etapa("Cargando script")
        await manager.load_script(sesion, text=script)
        if validar:
            etapa("Validando script")
            await manager.call(sesion, "validate")
        etapa("Propagando")
        t1 = time.perf_counter()
        run = await manager.run_mission(sesion, timeout=timeout)
        while run["status"] in ("queued", "running"):
            if cancelado is not None and cancelado.is_set():
                etapa("Cancelando")
                run = await manager.cancel_run(run["run_id"])
                break
            await asyncio.sleep(0.05)
            run = manager.get_run(run["run_id"])
        t_ejec = time.perf_counter() - t1
        estado = run.get("status")
        res.update(ok=estado == "succeeded", estado=estado, run_dir=run.get("directory"))
        if estado == "cancelled":
            res["error"] = "Simulación cancelada."
        elif not res["ok"]:
            res["error"] = f"GMAT terminó con estado '{estado}': {_texto_error(run.get('error'))}"
    except GmatError as exc:
        errores = _errores_engine_log(config.server.data_dir, t_inicio)
        if errores:  # el motivo real (p. ej. "GBS" is an invalid value for field "Type") está en engine.log
            detalles = " | GMAT: " + " · ".join(errores)
        else:
            detalles = f" | {_resumir_detalles(exc.details)}" if exc.details else ""
        res.update(error=f"[{exc.code}] {exc}{detalles}", codigo=exc.code)
    finally:
        if sesion:
            try:
                await manager.close_session(sesion)
            except Exception:  # noqa: BLE001
                pass
        try:
            await manager.shutdown()
        except Exception:  # noqa: BLE001
            pass
    res["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    res["t_ejecucion"] = round(t_ejec, 3) if t_ejec is not None else None
    return res


# ---------------------------------------------------------------------------
# Misión Customize (órbita terrestre a partir de elementos keplerianos)
# ---------------------------------------------------------------------------

def procesar_custom(report_path, p):
    """Serie completa (decimada si es enorme) + indicadores para la vista Customize."""
    cols, filas = leer_tabla(report_path)
    idx = {c: i for i, c in enumerate(cols)}

    def col(nombre):
        i = idx.get(nombre)
        return [f[i] for f in filas] if i is not None else None

    t = col("Sat.ElapsedSecs") or []
    r = list(zip(col("Sat.EarthMJ2000Eq.X") or [], col("Sat.EarthMJ2000Eq.Y") or [], col("Sat.EarthMJ2000Eq.Z") or []))
    v = list(zip(col("Sat.EarthMJ2000Eq.VX") or [], col("Sat.EarthMJ2000Eq.VY") or [], col("Sat.EarthMJ2000Eq.VZ") or []))
    if not t or len(r) != len(t) or len(v) != len(t):
        return None
    mjd = col("Sat.UTCModJulian")
    mjd0 = mjd[0] if mjd else gregoriana_a_mjd(p["epoch"]) + t[0] / 86400.0
    lat, lon, alt = col("Sat.Earth.Latitude"), col("Sat.Earth.Longitude"), col("Sat.Earth.Altitude")
    sma = col("Sat.Earth.SMA") or [elementos(ri, vi, MU_TIERRA)["a"] for ri, vi in zip(r, v)]
    ecc = col("Sat.Earth.ECC") or [elementos(ri, vi, MU_TIERRA)["e"] for ri, vi in zip(r, v)]
    if alt is None:
        alt = [_norm(ri) - R_TIERRA for ri in r]

    el0, elf = elementos(r[0], v[0], MU_TIERRA), elementos(r[-1], v[-1], MU_TIERRA)
    duracion = t[-1] - t[0]
    a0, e0 = el0["a"], el0["e"]
    eliptica = e0 < 1 and a0 > 0
    kpi = {
        "periodo_s": el0["periodo"] if eliptica else None,
        "alt_perigeo_km": el0["rp"] - R_TIERRA,
        "alt_apogeo_km": el0["ra"] - R_TIERRA if eliptica else None,
        "v_perigeo": math.sqrt(MU_TIERRA * (2 / el0["rp"] - (1 / a0 if eliptica else 0))),
        "v_apogeo": math.sqrt(MU_TIERRA * (2 / el0["ra"] - 1 / a0)) if eliptica else None,
        "vueltas": duracion / el0["periodo"] if eliptica else None,
        "inc_deg": el0["inc"],
        "delta_raan_deg": ((elf["raan"] - el0["raan"] + 180.0) % 360.0) - 180.0,
        "sma_inicial_km": sma[0], "sma_final_km": sma[-1], "sma_min_km": min(sma), "sma_max_km": max(sma),
        "ecc_inicial": ecc[0], "ecc_final": ecc[-1],
        "alt_min_km": min(alt), "alt_max_km": max(alt),
        "pasos": len(t), "duracion_s": duracion,
    }
    sel = _indices_uniformes(len(t), 12000)
    vista = {
        "mjd0": mjd0,
        "t": [round(t[i] - t[0], 4) for i in sel],
        "r": _plano([r[i] for i in sel], 3),
        "v": _plano([v[i] for i in sel], 7),
        "alt": [round(alt[i], 3) for i in sel],
        "sma": [round(sma[i], 5) for i in sel],
        "ecc": [round(ecc[i], 9) for i in sel],
        "kpi": kpi,
        "elementos": {k: p[k] for k in ("sma", "ecc", "inc", "raan", "aop", "ta", "duration_sec", "epoch")},
    }
    if lat is not None and lon is not None:
        vista["lat"] = [round(lat[i], 5) for i in sel]
        vista["lon"] = [round(lon[i], 5) for i in sel]
    return vista


async def simular_custom(profile_id=None, max_rows=40, aviso=None, cancelado=None, **params):
    """Genera el .script, lo ejecuta en GMAT y devuelve el resultado (formato antiguo + datos de la vista)."""
    p = {**DEFAULTS, **{k: v for k, v in params.items() if v is not None}}
    with tempfile.TemporaryDirectory(prefix="gmat_sim_", dir=temp_ascii()) as tmp_dir:
        report_path = Path(tmp_dir) / "orbit_report.txt"
        script = build_script(report_path, **p)
        res = await ejecutar_script_gmat(script, profile_id=profile_id, aviso=aviso, cancelado=cancelado)
        motivo = str(res.get("error") or "")
        if (not res["ok"] and res.get("etapa") in ("Cargando script", "Validando script")
                and any(c.split(".")[-1] in motivo for c in COLUMNAS_CUSTOM_EXTRA)):
            # Si GMAT rechazara las columnas añadidas, se repite con el ReportFile original
            script = build_script(report_path, extra_columnas=False, **p)
            res = await ejecutar_script_gmat(script, profile_id=profile_id, aviso=aviso, cancelado=cancelado)
        res.update(mision="custom", propagador=p["propagator"], parametros=p, script_content=script)
        if not res["ok"]:
            return res
        if aviso:
            aviso("Leyendo resultados")
        report = parse_report(report_path, max_rows=max_rows)
        res.update(report=report, ok=bool(report["ok"]), error=report.get("error"))
        if report["ok"]:
            res["vista"] = procesar_custom(report_path, p)
    return _limpiar(res)


def run_simulation(profile_id=None, max_rows=40, **params):
    """Ejecuta una simulación orbital completa usando el motor de MCP-GMAT (misma firma que antes)."""
    return asyncio.run(simular_custom(profile_id=profile_id, max_rows=max_rows, **params))


# ---------------------------------------------------------------------------
# Misión Júpiter: script congelado de Europa (transferencia + fase joviana)
# ---------------------------------------------------------------------------

def _columnas(cols, filas, nombres):
    idx = [cols.index(n) if n in cols else None for n in nombres]
    if any(i is None for i in idx):
        return None
    return [tuple(f[i] for i in idx) for f in filas]


def _acercamiento_minimo(ts, rel):
    """Distancia mínima al origen de una trayectoria muestreada (segmento a segmento) y su instante."""
    mejor = (math.inf, None, None)
    for i in range(len(rel) - 1):
        a, b = rel[i], rel[i + 1]
        ab = _sub(b, a)
        den = _dot(ab, ab)
        f = 0.0 if den == 0 else max(0.0, min(1.0, -_dot(a, ab) / den))
        p = _add(a, _mul(ab, f))
        d = _norm(p)
        if d < mejor[0]:
            mejor = (d, ts[i] + f * (ts[i + 1] - ts[i]), p)
    return mejor


def _elementos_jovianos(r_ecl, v_ecl):
    """Elementos respecto a Júpiter con la inclinación medida sobre su ecuador."""
    el = elementos(_matvec(ECL_A_JUP, r_ecl), _matvec(ECL_A_JUP, v_ecl), MU_JUPITER)
    return el


def procesar_mision_europa(rutas, info, con_vis=True):
    """Lee los ReportFile de la misión y construye las dos vistas (transferencia y fase joviana)."""
    cols_t, tray = leer_tabla(rutas.get("RTray", ""))
    eventos = leer_eventos_europa(rutas.get("REventos", ""))
    pasos = len(tray)
    aproximado = False

    vis = None
    if con_vis and "PEI2_Vis" in rutas:
        cols_v, filas_v = leer_tabla(rutas["PEI2_Vis"])
        n = "Sonda."
        t_v = [f[0] for f in filas_v]
        sc_sol = _columnas(cols_v, filas_v, [n + "SunEc.X", n + "SunEc.Y", n + "SunEc.Z"])
        sc_tie = _columnas(cols_v, filas_v, [n + "EarthMJ2000Ec.X", n + "EarthMJ2000Ec.Y", n + "EarthMJ2000Ec.Z"])
        sc_jup = _columnas(cols_v, filas_v, [n + "JupiterEc.X", n + "JupiterEc.Y", n + "JupiterEc.Z"])
        v_jup = _columnas(cols_v, filas_v, [n + "JupiterEc.VX", n + "JupiterEc.VY", n + "JupiterEc.VZ"])
        sc_eur = _columnas(cols_v, filas_v, [n + "EuropaEc.X", n + "EuropaEc.Y", n + "EuropaEc.Z"])
        if t_v and sc_sol and sc_tie and sc_jup and v_jup:
            vis = {"t": t_v, "sc_sol": sc_sol, "tierra": [_sub(a, b) for a, b in zip(sc_sol, sc_tie)],
                   "jupiter": [_sub(a, b) for a, b in zip(sc_sol, sc_jup)], "sc_jup": sc_jup, "v_jup": v_jup,
                   "europa": [_sub(a, b) for a, b in zip(sc_jup, sc_eur)] if sc_eur else None,
                   "sc_eur": sc_eur}

    if vis is None:
        # Respaldo: solo la trayectoria respecto a Júpiter (RTray) + efemérides analíticas aproximadas.
        if not tray:
            return {"ok": False, "error": "GMAT no generó trayectoria_europa.txt."}
        aproximado = True
        t_v = [f[0] for f in tray]
        sc_jup = [_matvec(EQ_A_ECL, (f[1], f[2], f[3])) for f in tray]
        v_jup = [_matvec(EQ_A_ECL, (f[4], f[5], f[6])) for f in tray]
        jup = [posicion_planeta("jupiter", t) for t in t_v]
        vis = {"t": t_v, "sc_sol": [_add(a, b) for a, b in zip(jup, sc_jup)],
               "tierra": [posicion_planeta("tierra", t) for t in t_v], "jupiter": jup,
               "sc_jup": sc_jup, "v_jup": v_jup, "europa": None, "sc_eur": None}

    t = vis["t"]
    t0 = info.get("epoca_mjd") or t[0]
    t_crucero = info.get("t_fin_crucero") or t[-1]
    t_joi = info.get("t_joi") or t_crucero
    t_fin = info.get("t_fin") or t[-1]

    # Europa aproximada (órbita circular en el ecuador de Júpiter) si GMAT no la ha dado.
    if vis["europa"] is None:
        refs = [(tk, _interp(tk, t, vis["sc_jup"])) for tk in info.get("contactos", {}).values()]
        n_e = 2 * math.pi / P_EUROPA_D
        if refs:
            sx = sum(math.cos(math.atan2(*reversed(_matvec(ECL_A_JUP, r)[:2])) - n_e * (tk - t0)) for tk, r in refs)
            sy = sum(math.sin(math.atan2(*reversed(_matvec(ECL_A_JUP, r)[:2])) - n_e * (tk - t0)) for tk, r in refs)
            fase0 = math.atan2(sy, sx)
        else:
            fase0 = 0.0
        jup_a_ecl = tuple(zip(*ECL_A_JUP))
        vis["europa"] = [_matvec(jup_a_ecl, (A_EUROPA * math.cos(fase0 + n_e * (ti - t0)),
                                            A_EUROPA * math.sin(fase0 + n_e * (ti - t0)), 0.0)) for ti in t]
        vis["sc_eur"] = [_sub(a, b) for a, b in zip(vis["sc_jup"], vis["europa"])]

    # ---- Transferencia heliocéntrica (eclíptica J2000) ----
    i_tr = [i for i, ti in enumerate(t) if ti <= t_joi + 1e-9]
    t_tr = [t[i] for i in i_tr]
    sel = [i_tr[k] for k in _indices_por_tiempo(t_tr, 2500)] if i_tr else []
    # Órbita de la Tierra: su propio recorrido durante el primer año; la de Júpiter, elipse osculadora.
    i_anio = [i for i in i_tr if t[i] <= t0 + 366.0]
    orb_tierra = [vis["tierra"][i] for i in _indices_por_tiempo([t[i] for i in i_anio], 240)] if i_anio else []
    if i_tr and len(i_tr) > 10:
        im = i_tr[len(i_tr) // 2]
        ja, jb = _interp(t[im] - 5, t, vis["jupiter"]), _interp(t[im] + 5, t, vis["jupiter"])
        v_j = _mul(_sub(jb, ja), 1.0 / (10 * 86400.0))
        orb_jup = puntos_orbita(vis["jupiter"][im], v_j, MU_SOL + MU_JUPITER, 360)
        sa, sb = _interp(t0 + 4, t, vis["sc_sol"]), _interp(t0 + 6, t, vis["sc_sol"])
        orb_trans = puntos_orbita(_interp(t0 + 5, t, vis["sc_sol"]), _mul(_sub(sb, sa), 1.0 / (2 * 86400.0)), MU_SOL, 360)
    else:
        orb_jup, orb_trans = [], []

    tji = info.get("tji")
    vinf_s = _norm(tji) if tji else None
    i_lleg = max((i for i in i_tr if t[i] <= t_crucero + 1e-9), default=None)
    vinf_l = None
    if i_lleg is not None:
        rr, vv = _norm(vis["sc_jup"][i_lleg]), _norm(vis["v_jup"][i_lleg])
        vinf_l = math.sqrt(max(0.0, vv * vv - 2 * MU_JUPITER / rr))
    joi_m = next((mn for mn in info.get("maniobras", []) if mn["nombre"].upper().startswith("JOI")), None)
    r_sol = [_norm(vis["sc_sol"][i]) for i in i_tr]
    transferencia = {
        "t": [round(t[i], 6) for i in sel],
        "sc": _plano([vis["sc_sol"][i] for i in sel]),
        "tierra": _plano([vis["tierra"][i] for i in sel]),
        "jupiter": _plano([vis["jupiter"][i] for i in sel]),
        "orbita_tierra": _plano(orb_tierra),
        "orbita_jupiter": _plano(orb_jup),
        "orbita_transferencia": _plano(orb_trans),
        "t_salida": t0, "t_llegada": t_joi, "t_fin_crucero": t_crucero,
        "kpi": {
            "tof_d": t_joi - t0,
            "vinf_salida": vinf_s,
            "c3": vinf_s ** 2 if vinf_s else None,
            "vinf_llegada": vinf_l,
            "joi": joi_m["modulo"] if joi_m else None,
            "dv_total": (vinf_s + joi_m["modulo"]) if (vinf_s and joi_m) else None,
            "joi_modelo": joi_captura(vinf_l) if vinf_l else None,
            "r_max_ua": max(r_sol) / UA if r_sol else None,
            "r_min_ua": min(r_sol) / UA if r_sol else None,
        },
    }

    # ---- Fase joviana (ecuador de Júpiter) ----
    r_j = [_norm(x) for x in vis["sc_jup"]]
    i_ini = next((i for i, ti in enumerate(t) if ti >= t0 and r_j[i] < 60 * R_JUPITER), None)
    if i_ini is None:
        i_ini = next((i for i, ti in enumerate(t) if ti >= t_joi - 2.0), 0)
    i_jov = list(range(i_ini, len(t)))
    t_jv = [t[i] for i in i_jov]
    sel_j = [i_jov[k] for k in _indices_uniformes(len(i_jov), 9000)]
    sc_j = {i: _matvec(ECL_A_JUP, vis["sc_jup"][i]) for i in sel_j}
    eu_j = {i: _matvec(ECL_A_JUP, vis["europa"][i]) for i in sel_j}
    r_jv = [r_j[i] for i in i_jov]
    sel_rj = _indices_minmax(r_jv, 1100)

    # Órbita de Europa: su propio recorrido en ~1 periodo
    i_orb_e = [i for i in i_jov if t[i] <= t[i_ini] + P_EUROPA_D * 1.02]
    orb_europa = [_matvec(ECL_A_JUP, vis["europa"][i]) for i in i_orb_e[::max(1, len(i_orb_e) // 240)]]

    # Contactos: 1 = sobrevuelo real (mínimo antes del JOI); 2..N = sobrevuelos simulados del script.
    contactos = []
    i_real = [i for i in i_jov if t_crucero - 1.0 <= t[i] <= t_joi + 0.25]
    if len(i_real) > 1:
        d, tc, _ = _acercamiento_minimo([t[i] for i in i_real], [vis["sc_eur"][i] for i in i_real])
        if math.isfinite(d):
            contactos.append({"k": 1, "mjd": tc, "dist_km": d, "alt_km": d - R_EUROPA, "tipo": "real"})
    asist = {int(_RE_SIMULADO.search(mn["nombre"]).group(1)): mn["modulo"]
             for mn in info.get("maniobras", []) if mn["tipo"] == "asistencia" and _RE_SIMULADO.search(mn["nombre"])}
    ev_por_k = {c["k"]: c for c in eventos["contactos"]}
    for k in sorted(set(info.get("contactos", {})) | set(ev_por_k)):
        ev = ev_por_k.get(k)
        tk = ev["mjd"] if ev else info["contactos"][k]
        d = ev["dist_km"] if ev else _norm(_interp(tk, t, vis["sc_eur"]))
        c = {"k": k, "mjd": tk, "dist_km": d, "alt_km": d - R_EUROPA, "tipo": "simulado", "dv_asistencia": asist.get(k)}
        if ev:
            c.update(rp_km=ev["rp_km"], ra_km=ev["ra_km"], periodo_d=ev["periodo_s"] / 86400.0, inc_deg=ev["inc_deg"])
        else:
            j = next((i for i in i_jov if t[i] > tk), None)
            if j is not None:
                el = _elementos_jovianos(vis["sc_jup"][j], vis["v_jup"][j])
                c.update(rp_km=el["rp"], ra_km=el["ra"], periodo_d=el["periodo"] / 86400.0, inc_deg=el["inc"])
        contactos.append(c)
    contactos.sort(key=lambda c: c["mjd"])
    if contactos and contactos[0]["tipo"] == "real":
        j = next((i for i in i_jov if t[i] > t_joi + 1e-6), None)
        if j is not None:
            el = _elementos_jovianos(vis["sc_jup"][j], vis["v_jup"][j])
            contactos[0].update(rp_km=el["rp"], ra_km=el["ra"], periodo_d=el["periodo"] / 86400.0, inc_deg=el["inc"])

    # Evolución orbital tras el JOI (elementos osculadores a lo largo de la campaña)
    el_ini = el_fin = None
    j_ini = next((i for i in i_jov if t[i] > t_joi + 1e-6), None)
    if j_ini is not None:
        el_ini = _elementos_jovianos(vis["sc_jup"][j_ini], vis["v_jup"][j_ini])
        el_fin = _elementos_jovianos(vis["sc_jup"][i_jov[-1]], vis["v_jup"][i_jov[-1]])
    man = info.get("maniobras", [])
    dv_prop = sum(m["modulo"] for m in man if m["tipo"] == "propulsiva")
    dv_asis = sum(m["modulo"] for m in man if m["tipo"] == "asistencia")
    j_mid = i_jov[len(i_jov) // 2] if i_jov else None
    sol_dir = _unit(_matvec(ECL_A_JUP, _mul(vis["jupiter"][j_mid], -1.0))) if j_mid is not None else (1.0, 0.0, 0.0)
    eventos_jov = [{"nombre": m["nombre"], "mjd": m["mjd"], "tipo": m["tipo"], "modulo": m["modulo"]}
                   for m in man if m["mjd"] is not None and m["mjd"] >= t[i_ini]]

    joviana = {
        "t": [round(t[i], 6) for i in sel_j],
        "sc": _plano([sc_j[i] for i in sel_j]),
        "europa": _plano([eu_j[i] for i in sel_j]),
        "orbita_europa": _plano(orb_europa),
        "serie_rj": {"t": [round(t_jv[i], 6) for i in sel_rj], "r_km": [round(r_jv[i], 1) for i in sel_rj]},
        "contactos": contactos,
        "maniobras": eventos_jov,
        "sol_dir": list(sol_dir),
        "t_inicio": t[i_ini], "t_joi": t_joi, "t_fin": t_fin,
        "kpi": {
            "contactos": len(contactos),
            "alt_sobrevuelo_km": contactos[0]["alt_km"] if contactos and contactos[0]["tipo"] == "real" else None,
            "periodo_inicial_d": el_ini["periodo"] / 86400.0 if el_ini else None,
            "periodo_final_d": el_fin["periodo"] / 86400.0 if el_fin else None,
            "rp_inicial_rj": el_ini["rp"] / R_JUPITER if el_ini else None,
            "ra_inicial_rj": el_ini["ra"] / R_JUPITER if el_ini else None,
            "ra_final_rj": el_fin["ra"] / R_JUPITER if el_fin else None,
            "inc_final_deg": el_fin["inc"] if el_fin else None,
            "dv_propulsivo_joviano": sum(m["modulo"] for m in man if m["tipo"] == "propulsiva" and m["mjd"] >= t_joi - 1e-6),
            "dv_asistencias": dv_asis,
            "duracion_d": t_fin - t_joi,
            "error_final_km": eventos["fin"]["error_km"] if eventos["fin"] else None,
            "r_min_rj": min(r_jv) / R_JUPITER if r_jv else None,
        },
    }
    return {"ok": True, "aproximado": aproximado, "pasos": pasos, "transferencia": transferencia,
            "joviana": joviana, "maniobras": man, "dv_propulsivo_total": dv_prop, "eventos": eventos}


async def simular_mision_europa(propagador="RungeKutta89", profile_id=None, aviso=None, cancelado=None, guardar=True):
    """Ejecuta active/space_physics/Mision_Europa_congelada.script con el propagador elegido."""
    if not SCRIPT_MISION_EUROPA.is_file():
        return {"ok": False, "error": f"No se encuentra {SCRIPT_MISION_EUROPA}"}
    original = SCRIPT_MISION_EUROPA.read_text(encoding="utf-8", errors="replace")
    info = analizar_script_mision(original)
    carpeta = _carpeta_trabajo("europa")
    gmat_root = _gmat_root(profile_id)
    if gmat_root is not None:
        jup_spk = gmat_root / "data" / "planetary_ephem" / "spk" / "jup365.bsp"
        if "jup365.bsp" in original and not jup_spk.is_file():
            return {"ok": False, "etapa": "Validando archivos SPICE",
                    "error": f"Falta el kernel SPICE de las lunas de Júpiter:\n{jup_spk}\n\n"
                             "Descarga jup365.bsp de NASA NAIF (o pídeselo al equipo) y cópialo en esa carpeta."}
    script, rutas = preparar_script(original, carpeta, propagador, inyectar_vis=True, gmat_root=gmat_root)
    res = await ejecutar_script_gmat(script, profile_id=profile_id, aviso=aviso, cancelado=cancelado)
    aviso_vis = None
    motivo = str(res.get("error") or "")
    fallo_previo = (not res["ok"] and res.get("etapa") in ("Cargando script", "Validando script")
                    and ("PEI2_Vis" in motivo or propagador not in motivo))  # un propagador inexistente no se arregla así
    if fallo_previo and "PEI2_Vis" in rutas and not (cancelado and cancelado.is_set()):
        # Si GMAT no acepta el ReportFile añadido, se repite sin él (vista con efemérides aproximadas).
        error_vis = res.get("error")
        if aviso:
            aviso("Reintentando sin el informe de visualización")
        script, rutas = preparar_script(original, carpeta, propagador, inyectar_vis=False, gmat_root=gmat_root)
        res = await ejecutar_script_gmat(script, profile_id=profile_id, aviso=aviso, cancelado=cancelado)
        if res["ok"]:
            aviso_vis = ("GMAT no aceptó el ReportFile de visualización; Tierra, Júpiter y Europa se dibujan con "
                         f"efemérides aproximadas. ({error_vis})")
    res.update(mision="europa", propagador=propagador, script_content=script, script_origen=str(SCRIPT_MISION_EUROPA),
               carpeta_salida=str(carpeta))
    if not res["ok"]:
        return _limpiar(res)
    if aviso:
        aviso("Leyendo resultados")
    datos = procesar_mision_europa(rutas, info, con_vis="PEI2_Vis" in rutas)
    res.update(datos)
    if aviso_vis:
        res["aviso"] = aviso_vis
    res["guardado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    res = _limpiar(res)
    if guardar and res.get("ok"):
        guardar_cache("europa", propagador, res)
    return res


def run_mision_europa(propagador="RungeKutta89", profile_id=None, aviso=None, guardar=True):
    """Versión síncrona (consola o tests/)."""
    return asyncio.run(simular_mision_europa(propagador=propagador, profile_id=profile_id, aviso=aviso, guardar=guardar))


# ---------------------------------------------------------------------------
# Porkchop Tierra-Júpiter (v∞ salida + JOI)
# ---------------------------------------------------------------------------

def _porkchop_desde_celdas(celdas, fuente, fecha=None):
    """celdas: [(t0, tA, v∞_salida, v∞_llegada)] -> malla para la interfaz."""
    if not celdas:
        return {"ok": False, "error": "El porkchop no tiene celdas válidas."}
    t0s = sorted({c[0] for c in celdas})
    tas = sorted({c[1] for c in celdas})
    i0 = {t: i for i, t in enumerate(t0s)}
    j0 = {t: j for j, t in enumerate(tas)}
    vs = [[None] * len(tas) for _ in t0s]
    va = [[None] * len(tas) for _ in t0s]
    for t0, ta, v_s, v_a in celdas:
        i, j = i0[t0], j0[ta]
        if vs[i][j] is None or v_s < vs[i][j]:
            vs[i][j], va[i][j] = v_s, v_a
    joi = [[None if va[i][j] is None else joi_captura(va[i][j]) for j in range(len(tas))] for i in range(len(t0s))]
    tot = [[None if vs[i][j] is None else vs[i][j] + joi[i][j] for j in range(len(tas))] for i in range(len(t0s))]
    imin, jmin = min(((i, j) for i in range(len(t0s)) for j in range(len(tas)) if tot[i][j] is not None),
                     key=lambda ij: tot[ij[0]][ij[1]])
    salida = {
        "ok": True, "fuente": fuente, "fecha": fecha,
        "t0": t0s, "tA": tas,
        "vinf_s": [[None if x is None else round(x, 5) for x in fila] for fila in vs],
        "vinf_a": [[None if x is None else round(x, 5) for x in fila] for fila in va],
        "joi": [[None if x is None else round(x, 5) for x in fila] for fila in joi],
        "total": [[None if x is None else round(x, 5) for x in fila] for fila in tot],
        "modelo_joi": {"rp_rj": RP_CAPTURA_RJ, "ra_rj": RA_CAPTURA_RJ, "mu": MU_JUPITER, "rj_km": R_JUPITER},
        "minimo": {"t0": t0s[imin], "tA": tas[jmin], "tof": tas[jmin] - t0s[imin], "total": tot[imin][jmin],
                   "vinf_s": vs[imin][jmin], "vinf_a": va[imin][jmin], "joi": joi[imin][jmin]},
        "tof_lineas": TOF_LINEAS_D,
        "celdas": sum(1 for fila in tot for x in fila if x is not None),
    }
    if SCRIPT_MISION_EUROPA.is_file():
        info = analizar_script_mision(SCRIPT_MISION_EUROPA.read_text(encoding="utf-8", errors="replace"))
        if info["epoca_mjd"] and info["t_joi"]:
            salida["mision"] = {"t0": info["epoca_mjd"], "tA": info["t_joi"], "tof": info["t_joi"] - info["epoca_mjd"],
                                "vinf_s": _norm(info["tji"]) if info["tji"] else None}
    return salida


def _leer_csv_porkchop(path):
    lineas = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    cab = next((ln for ln in lineas if ln.startswith("#")), "").lstrip("#").strip().split(",")
    idx = {n.strip(): i for i, n in enumerate(cab)}

    def buscar(*nombres):
        return next((idx[n] for n in nombres if n in idx), None)

    i_t0, i_ta, i_dv, i_va = buscar("t0", "t0_MJD"), buscar("tA", "tA_MJD"), buscar("dvx"), buscar("vax")
    i_inc, i_miss, i_val = buscar("inc", "inc_deg"), buscar("miss", "miss_GBS_km"), buscar("valida")
    if None in (i_t0, i_ta, i_dv, i_va):
        return []
    celdas = []
    for ln in lineas:
        if not ln.strip() or ln.startswith("#"):
            continue
        try:
            v = [float(x) for x in ln.split(",")]
        except ValueError:
            continue
        if (i_val is not None and v[i_val] < 0.5) or (i_miss is not None and v[i_miss] > 20.0) \
                or (i_inc is not None and v[i_inc] >= 90.0):
            continue
        celdas.append((v[i_t0], v[i_ta], _norm(v[i_dv:i_dv + 3]), _norm(v[i_va:i_va + 3])))
    return celdas


def cargar_porkchop():
    for ruta in PORKCHOP_CSV:
        if ruta.is_file():
            nombre = "GMAT (DC refinado en paralelo)" if "refinar" in ruta.name else "Lambert en GPU"
            datos = _porkchop_desde_celdas(_leer_csv_porkchop(ruta), f"{nombre}: {ruta.relative_to(PEI2).as_posix()}",
                                           datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"))
            return _limpiar(datos)
    return {"ok": False, "error": "No hay porkchop calculado en paralelizacion/GPU/resultados "
                                  "(porkchop_gmat_refinar.csv o porkchop_gpu.csv)."}


# ---------------------------------------------------------------------------
# Caché de resultados y vista previa analítica
# ---------------------------------------------------------------------------

def guardar_json(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    os.replace(tmp, ruta)


def guardar_cache(mision, propagador, res):
    try:
        guardar_json(RESULTADOS / f"{mision}_{propagador}.json", res)
    except (OSError, ValueError) as exc:
        print(f"[aviso] No se pudo guardar la caché: {exc}", file=sys.stderr)


def leer_cache(mision, propagador):
    ruta = RESULTADOS / f"{mision}_{propagador}.json"
    if not ruta.is_file():
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def listar_cache():
    out = []
    if RESULTADOS.is_dir():
        for ruta in sorted(RESULTADOS.glob("*_*.json")):
            mision, _, propagador = ruta.stem.partition("_")
            if mision in ("europa",):
                out.append({"mision": mision, "propagador": propagador,
                            "fecha": datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")})
    return out


def vista_previa_europa():
    """Órbitas y posiciones aproximadas de Tierra y Júpiter antes de la primera ejecución en GMAT."""
    info = analizar_script_mision(SCRIPT_MISION_EUROPA.read_text(encoding="utf-8", errors="replace")) \
        if SCRIPT_MISION_EUROPA.is_file() else {}
    t0 = info.get("epoca_mjd") or 32924.5
    t1 = info.get("t_joi") or 33725.43
    t2 = info.get("t_fin") or 34013.29
    ts = [t0 + (t1 - t0) * k / 400 for k in range(401)]
    return {"ok": True, "aproximado": True,
            "transferencia": {
                "t": ts, "t_salida": t0, "t_llegada": t1,
                "tierra": _plano([posicion_planeta("tierra", x) for x in ts]),
                "jupiter": _plano([posicion_planeta("jupiter", x) for x in ts]),
                "orbita_tierra": _plano([posicion_planeta("tierra", t0 + 365.25 * k / 240) for k in range(241)]),
                "orbita_jupiter": _plano([posicion_planeta("jupiter", t0 + 4332.59 * k / 360) for k in range(361)]),
            },
            "joviana": {"t_inicio": t1 - 1.5, "t_joi": t1, "t_fin": t2,
                        "contactos": [{"k": k, "mjd": tk} for k, tk in sorted(info.get("contactos", {}).items())]}}


# ---------------------------------------------------------------------------
# Estado del sistema y trabajos en segundo plano
# ---------------------------------------------------------------------------

def estado_sistema():
    gbs_ok, gbs_motivo = gbs_instalado()
    out = {
        "ok": True,
        # GBS sigue seleccionable para ver resultados guardados aunque no se pueda ejecutar aquí
        "propagadores": [{"valor": k, "etiqueta": v if k != "GBS" or gbs_ok else "GBS (plugin no instalado)"}
                         for k, v in PROPAGADORES.items()],
        "gbs": {"ok": gbs_ok, "motivo": gbs_motivo},
        "defaults": {k: v for k, v in DEFAULTS.items()},
        "scripts": {"mision_europa": SCRIPT_MISION_EUROPA.is_file()},
        "cache": listar_cache(),
        "trabajos_activos": {canal: t.resumen() for canal, t in _ACTIVOS.items() if t.activo},
    }
    try:
        load_config, _, _ = _importar_mcp()
        config = load_config()
        out["mcp"] = {"ok": bool(config.profiles), "perfiles": list(config.profiles),
                      "run_timeout": float(config.server.run_timeout),
                      "error": None if config.profiles else "No hay perfiles: python -m gmat_mcp.cli init --root <GMAT>"}
    except Exception as exc:  # noqa: BLE001
        out["mcp"] = {"ok": False, "perfiles": [], "error": str(exc)}
    return out


class Trabajo:
    """Simulación en un hilo propio (asyncio.run dentro) para no bloquear el servidor."""

    def __init__(self, tipo, objetivo, kwargs):
        self.id = uuid.uuid4().hex[:12]
        self.tipo = tipo
        self.estado, self.etapa, self.progreso = "en_cola", "En cola", None
        self.creado, self.inicio, self.fin = time.time(), None, None
        self.resultado, self.error = None, None
        self.cancelar = threading.Event()
        self._objetivo, self._kwargs = objetivo, kwargs
        self.hilo = threading.Thread(target=self._ejecutar, daemon=True, name=f"gmat-{tipo}-{self.id}")

    @property
    def activo(self):
        return self.estado in ("en_cola", "ejecutando")

    def aviso(self, texto):
        self.etapa = texto

    def _ejecutar(self):
        self.estado, self.inicio = "ejecutando", time.time()
        try:
            res = self._objetivo(aviso=self.aviso, cancelado=self.cancelar, trabajo=self, **self._kwargs)
            self.resultado = res
            if res.get("ok"):
                self.estado = "ok"
            else:
                self.estado = "cancelado" if self.cancelar.is_set() else "error"
                self.error = res.get("error") or "Error desconocido"
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self.estado, self.error = "error", f"{type(exc).__name__}: {exc}"
        finally:
            self.fin = time.time()
            self.etapa = {"ok": "Completado", "cancelado": "Cancelado"}.get(self.estado, "Error")

    def resumen(self, con_resultado=False):
        ahora = self.fin or time.time()
        out = {"id": self.id, "tipo": self.tipo, "estado": self.estado, "etapa": self.etapa,
               "progreso": self.progreso, "error": self.error,
               "transcurrido": round(ahora - (self.inicio or self.creado), 1)}
        if con_resultado and self.resultado is not None and not self.activo:
            out["resultado"] = self.resultado
        return out


_TRABAJOS: dict[str, Trabajo] = {}
_ACTIVOS: dict[str, Trabajo] = {}
_LOCK = threading.Lock()


def _tarea_custom(aviso, cancelado, trabajo, propagador, params):
    return asyncio.run(simular_custom(aviso=aviso, cancelado=cancelado, propagator=propagador, **params))


def _tarea_europa(aviso, cancelado, trabajo, propagador):
    return asyncio.run(simular_mision_europa(propagador=propagador, aviso=aviso, cancelado=cancelado))


class Ocupado(Exception):
    pass


def lanzar_trabajo(datos):
    mision = str(datos.get("mision", "custom"))
    propagador = str(datos.get("propagador", "RungeKutta89")).strip()
    _comprobar_propagador(propagador)
    if mision == "custom":
        params = _validar_custom(datos.get("params") or {})
        objetivo, kwargs, canal = _tarea_custom, {"propagador": propagador, "params": params}, "gmat"
    elif mision == "europa":
        objetivo, kwargs, canal = _tarea_europa, {"propagador": propagador}, "gmat"
    else:
        raise ValueError(f"Misión desconocida: {mision}")
    with _LOCK:
        activo = _ACTIVOS.get(canal)
        if activo is not None and activo.activo:
            raise Ocupado(activo)
        trabajo = Trabajo(mision, objetivo, kwargs)
        _TRABAJOS[trabajo.id] = trabajo
        _ACTIVOS[canal] = trabajo
        for viejo in sorted(_TRABAJOS.values(), key=lambda x: x.creado)[:-40]:
            if not viejo.activo:
                _TRABAJOS.pop(viejo.id, None)
    trabajo.hilo.start()
    return trabajo


def _validar_custom(params):
    p = {}
    for clave in ("sma", "ecc", "inc", "raan", "aop", "ta", "duration_sec"):
        valor = float(params.get(clave, DEFAULTS[clave]))
        if not math.isfinite(valor):
            raise ValueError(f"{clave} no es un número válido")
        p[clave] = valor
    if p["ecc"] < 0 or p["ecc"] >= 1:
        raise ValueError("La excentricidad debe estar en [0, 1).")
    if p["sma"] * (1 - p["ecc"]) <= R_TIERRA:
        raise ValueError(f"El perigeo ({p['sma'] * (1 - p['ecc']):.0f} km) queda dentro de la Tierra (R = {R_TIERRA:.0f} km).")
    if not 0 < p["duration_sec"] <= 400 * 86400:
        raise ValueError("La duración debe estar entre 0 y 400 días.")
    epoca = str(params.get("epoch") or DEFAULTS["epoch"]).strip()
    try:
        gregoriana_a_mjd(epoca)
    except (ValueError, KeyError, IndexError) as exc:
        raise ValueError(f"Época no válida ('{epoca}'): usa el formato 01 Jan 2026 11:59:28.000") from exc
    p["epoch"] = epoca
    return p


# ---------------------------------------------------------------------------
# Servidor HTTP
# ---------------------------------------------------------------------------

_TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
          ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
          ".woff2": "font/woff2", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    server_version = "PEI2-GMAT/2.0"

    def log_message(self, formato, *args):
        if self.path.startswith("/api/") and not self.path.startswith("/api/trabajo/"):
            sys.stderr.write(f"[{self.log_date_time_string()}] {formato % args}\n")

    def _send_json(self, payload, status=200):
        body = json.dumps(_limpiar(payload), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _leer_json(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}") if length else {}

    def _estatico(self, ruta):
        if ruta in ("", "/", "/index.html"):
            destino = INDEX_FILE
        else:
            destino = (AQUI / unquote(ruta).lstrip("/")).resolve()
            try:
                partes = destino.relative_to(AQUI).parts
            except ValueError:
                partes = ("..",)
            if (not partes or partes[0] == "resultados" or any(p.startswith(".") for p in partes)
                    or destino.suffix.lower() not in _TIPOS):
                self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)
                return
        if not destino.is_file():
            self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)
            return
        datos = destino.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", _TIPOS.get(destino.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        ruta, q = url.path, parse_qs(url.query)
        try:
            if ruta == "/api/estado":
                return self._send_json(estado_sistema())
            if ruta == "/api/porkchop":
                return self._send_json(cargar_porkchop())
            if ruta == "/api/vista_previa":
                return self._send_json(vista_previa_europa())
            if ruta == "/api/resultado":
                mision = q.get("mision", ["europa"])[0]
                propagador = q.get("propagador", ["RungeKutta89"])[0]
                if propagador not in PROPAGADORES or mision not in ("europa",):
                    return self._send_json({"ok": False, "error": "Parámetros no válidos"}, status=400)
                datos = leer_cache(mision, propagador)
                if datos is None:
                    return self._send_json({"ok": False, "sin_resultado": True,
                                            "error": f"Sin resultados guardados con {propagador}"})
                datos["desde_cache"] = True
                return self._send_json(datos)
            m = re.fullmatch(r"/api/trabajo/([0-9a-f]{12})", ruta)
            if m:
                trabajo = _TRABAJOS.get(m.group(1))
                if trabajo is None:
                    return self._send_json({"ok": False, "error": "Trabajo desconocido"}, status=404)
                return self._send_json({"ok": True, **trabajo.resumen(con_resultado=True)})
            if ruta.startswith("/api/"):
                return self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)
            return self._estatico(ruta)
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            return self._send_json({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, status=500)

    def do_POST(self) -> None:
        ruta = urlparse(self.path).path
        try:
            if ruta == "/api/trabajo":
                try:
                    trabajo = lanzar_trabajo(self._leer_json())
                except Ocupado as exc:
                    activo = exc.args[0]
                    return self._send_json({"ok": False, "error": "Ya hay una simulación en curso.",
                                            "trabajo": activo.resumen()}, status=409)
                return self._send_json({"ok": True, **trabajo.resumen()})
            m = re.fullmatch(r"/api/trabajo/([0-9a-f]{12})/cancelar", ruta)
            if m:
                trabajo = _TRABAJOS.get(m.group(1))
                if trabajo is None:
                    return self._send_json({"ok": False, "error": "Trabajo desconocido"}, status=404)
                trabajo.cancelar.set()
                trabajo.etapa = "Cancelando"
                return self._send_json({"ok": True, **trabajo.resumen()})
            if ruta == "/api/simulate":  # API antigua (síncrona) de la primera versión de la web
                data = self._leer_json()
                params = _validar_custom(data)
                propagador = str(data.get("propagator", "RungeKutta89")).strip()
                _comprobar_propagador(propagador)
                result = run_simulation(propagator=propagador, **params)
                return self._send_json(result, status=200 if result["ok"] else 500)
            return self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            return self._send_json({"ok": False, "error": f"Parámetros inválidos: {exc}"}, status=400)
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            return self._send_json({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, status=500)


# ---------------------------------------------------------------------------
# Consola y arranque
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# GMAT via MCP-GMAT en paralelo: K sesiones simultáneas (usado por paralelizacion/)
# ---------------------------------------------------------------------------

def leer_report(path):
    """Lee un ReportFile de GMAT con cabecera y columnas separadas por espacios -> (columnas, array)."""
    import numpy as np
    lineas = [ln.split() for ln in Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if not lineas:
        return [], np.empty((0, 0))
    cols, filas = lineas[0], [ln for ln in lineas[1:] if len(ln) == len(lineas[0])]
    return cols, np.array(filas, dtype=float).reshape(len(filas), len(cols))


async def _ejecutar_scripts(scripts, n_sesiones, profile_id, timeout_run):
    load_config, Manager, GmatError = _importar_mcp()

    config = load_config()
    if not config.profiles:
        raise RuntimeError("No hay perfiles en MCP-GMAT. Ejecuta: python -m gmat_mcp.cli init --root <GMAT>")
    profile = profile_id or next(iter(config.profiles))
    n_sesiones = max(1, min(n_sesiones, len(scripts)))
    config.server.max_sessions = max(config.server.max_sessions, n_sesiones)

    manager = Manager(config)
    cola = asyncio.Queue()
    for k, s in enumerate(scripts):
        cola.put_nowait((k, s))
    resultados = [None] * len(scripts)

    async def trabajador(id_trabajador):
        sesion = (await manager.create_session(profile))["session_id"]
        try:
            while True:
                try:
                    k, script = cola.get_nowait()
                except asyncio.QueueEmpty:
                    return
                t0 = time.perf_counter()
                try:
                    await manager.load_script(sesion, text=script)
                    run = await manager.run_mission(sesion, timeout=timeout_run)
                    while run["status"] in ("queued", "running"):
                        await asyncio.sleep(0.05)
                        run = manager.get_run(run["run_id"])
                    ok, err = run["status"] == "succeeded", run.get("error")
                except GmatError as exc:
                    ok, err = False, f"[{exc.code}] {exc} {exc.details or ''}"
                resultados[k] = {"ok": ok, "error": err, "sesion": id_trabajador,
                                 "t_s": time.perf_counter() - t0}
        finally:
            try:
                await manager.close_session(sesion)
            except Exception:
                pass

    t0 = time.perf_counter()
    try:
        await asyncio.gather(*(trabajador(i) for i in range(n_sesiones)))
    finally:
        await manager.shutdown()
    return {"profile": profile, "n_sesiones": n_sesiones, "t_total_s": time.perf_counter() - t0,
            "scripts": resultados}


def ejecutar_scripts_gmat(scripts, n_sesiones=4, profile_id=None, timeout_run=None):
    """Ejecuta una lista de textos .script en GMAT repartidos entre n_sesiones procesos GMAT
    simultaneos (cada sesion de MCP-GMAT es un worker independiente). Los scripts deben escribir
    sus ReportFile en rutas absolutas. Devuelve tiempos y estado de cada script."""
    return asyncio.run(_ejecutar_scripts(list(scripts), n_sesiones, profile_id, timeout_run))


def ruta_gmat(path):
    """Ruta absoluta con '/' para poner dentro de un .script de GMAT."""
    return Path(path).resolve().as_posix()


def dir_trabajo_gmat(nombre):
    """Carpeta de trabajo para los ficheros que escribe GMAT. GMAT (R2026a) falla con rutas con
    caracteres no ASCII (acentos de OneDrive), asi que se usa una carpeta temporal ASCII."""
    d = temp_ascii() / "pei2_gpu_gmat" / nombre
    d.mkdir(parents=True, exist_ok=True)
    return d


def _consola(args):
    if args.mision == "europa":
        res = run_mision_europa(propagador=args.propagador, aviso=lambda e: print(f"  · {e}"))
        print(f"OK: {res['ok']} | Perfil: {res.get('profile')} | Ejecución: {res.get('t_ejecucion')} s "
              f"| Total: {res.get('elapsed_sec')} s")
        if res["ok"]:
            kj = res["joviana"]["kpi"]
            print(f"Pasos: {res['pasos']} | Contactos: {kj['contactos']} | Error final vs v23: {kj['error_final_km']} km")
            print(f"Salidas de GMAT en: {res.get('carpeta_salida')}")
        else:
            print(f"Error: {res.get('error')}")
        return 0 if res["ok"] else 1
    res = run_simulation(propagator=args.propagador)
    print(f"OK: {res['ok']} | Perfil: {res.get('profile')} | Tiempo: {res.get('elapsed_sec')} s")
    print(f"Filas: {res['report']['total_rows']} | Final: {res['report']['last_row']}" if res["ok"]
          else f"Error: {res.get('error')}")
    return 0 if res["ok"] else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="PEI2 — Simulador GMAT (MCP-GMAT)")
    parser.add_argument("--consola", action="store_true", help="ejecuta una simulación por consola, sin web")
    parser.add_argument("--mision", choices=("custom", "europa"), default="custom", help="misión de --consola")
    parser.add_argument("--propagador", choices=list(PROPAGADORES), default="RungeKutta89")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args(argv)
    if args.consola:
        return _consola(args)
    server = ThreadingHTTPServer((args.host, args.puerto), Handler)
    server.daemon_threads = True
    print(f"Web PEI2 (MCP-GMAT) disponible en http://{args.host}:{args.puerto}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
