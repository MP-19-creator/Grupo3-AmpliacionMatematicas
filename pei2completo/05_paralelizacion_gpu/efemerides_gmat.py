"""Efemerides de la Tierra y Jupiter sacadas del propio GMAT (via MCP-GMAT) e interpolacion en GPU.

GMAT da el estado heliocentrico (ejes MJ2000Ec, origen el Sol) de la Tierra y Jupiter en una malla
diaria; la GPU interpola con Hermite cubico (posicion + velocidad) en las fechas que necesite. Asi el
Lambert en GPU usa exactamente las mismas efemerides (DE de GMAT) que el script de Rubén.
Error de la interpolacion con paso de 1 dia: ~1e-4 km para la Tierra (despreciable).
"""

import numpy as np

from comun import RESULTADOS, a_numpy, dir_trabajo_gmat, ejecutar_scripts_gmat, leer_report, ruta_gmat

MJD_INI = 32880.5     # 14/01/2031 (UTCModJulian de GMAT, epoca 05/01/1941 12:00)
N_DIAS = 1110         # hasta ~28/01/2034: cubre las ventanas de salida (2031) y llegada (2033-2034)
FICHERO = RESULTADOS / "efemerides_gmat.npz"


def script_efemerides(report_path, mjd_ini=MJD_INI, n_dias=N_DIAS):
    """Script GMAT: dos naves 'sonda' colocadas en el centro de la Tierra y de Jupiter en cada fecha;
    se reporta su estado en SunEc = estado heliocentrico del planeta."""
    return f"""% Efemerides heliocentricas (SunEc) de Tierra y Jupiter, paso 1 dia. Generado por efemerides_gmat.py
Create Spacecraft ST SJ;
ST.DateFormat = UTCModJulian;
ST.Epoch = '{mjd_ini}';
ST.CoordinateSystem = EarthMJ2000Ec;
SJ.DateFormat = UTCModJulian;
SJ.Epoch = '{mjd_ini}';
SJ.CoordinateSystem = JupiterEc;

Create CoordinateSystem SunEc;
SunEc.Origin = Sun;
SunEc.Axes = MJ2000Ec;
Create CoordinateSystem JupiterEc;
JupiterEc.Origin = Jupiter;
JupiterEc.Axes = MJ2000Ec;

Create ReportFile R;
R.Filename = '{ruta_gmat(report_path)}';
R.Precision = 16;
R.WriteHeaders = true;
R.LeftJustify = On;
R.FixedWidth = false;
R.Delimiter = ' ';

Create Variable k t;

BeginMissionSequence;
For k = 0:1:{n_dias - 1};
   t = {mjd_ini} + k;
   ST.UTCModJulian = t;
   ST.EarthMJ2000Ec.X = 0;
   ST.EarthMJ2000Ec.Y = 0;
   ST.EarthMJ2000Ec.Z = 0;
   ST.EarthMJ2000Ec.VX = 0;
   ST.EarthMJ2000Ec.VY = 0;
   ST.EarthMJ2000Ec.VZ = 0;
   SJ.UTCModJulian = t;
   SJ.JupiterEc.X = 0;
   SJ.JupiterEc.Y = 0;
   SJ.JupiterEc.Z = 0;
   SJ.JupiterEc.VX = 0;
   SJ.JupiterEc.VY = 0;
   SJ.JupiterEc.VZ = 0;
   Report R t ST.Sun.SMA ST.Sun.OrbitPeriod ST.SunEc.X ST.SunEc.Y ST.SunEc.Z ST.SunEc.VX ST.SunEc.VY ST.SunEc.VZ SJ.SunEc.X SJ.SunEc.Y SJ.SunEc.Z SJ.SunEc.VX SJ.SunEc.VY SJ.SunEc.VZ;
EndFor;
"""


def generar_efemerides(forzar=False):
    """Ejecuta el script en GMAT (una vez) y guarda t [MJD], estados de Tierra/Jupiter [km, km/s] y muSol."""
    if FICHERO.is_file() and not forzar:
        return cargar_efemerides()
    report = dir_trabajo_gmat("efemerides") / "efemerides.txt"
    report.unlink(missing_ok=True)
    res = ejecutar_scripts_gmat([script_efemerides(report)], n_sesiones=1)
    if not res["scripts"][0]["ok"]:
        raise RuntimeError(f"GMAT fallo generando efemerides: {res['scripts'][0]['error']}")
    _, datos = leer_report(report)
    RESULTADOS.mkdir(exist_ok=True)
    # GMAT no deja leer Sun.Mu en el script: se deduce de la 3a ley de Kepler con a y T que da GMAT
    mu = float(np.median(4.0 * np.pi**2 * datos[:, 1]**3 / datos[:, 2]**2))
    np.savez(FICHERO, t=datos[:, 0], mu=mu, tierra=datos[:, 3:9], jupiter=datos[:, 9:15])
    print(f"Efemerides GMAT: {len(datos)} fechas en {res['t_total_s']:.1f} s -> {FICHERO.name}")
    return cargar_efemerides()


def cargar_efemerides():
    d = np.load(FICHERO)
    return {"t": d["t"], "mu": float(d["mu"]), "tierra": d["tierra"], "jupiter": d["jupiter"]}


def interpolar_hermite(xp, eph_t, eph_estado, t):
    """Interpolacion de Hermite cubica (usa r y v en los nodos) del estado (N,6) en las fechas t [MJD].
    Vectorizada: funciona igual en NumPy (CPU) y CuPy (GPU)."""
    T = xp.asarray(eph_t)
    E = xp.asarray(eph_estado)
    t = xp.asarray(t, dtype=xp.float64)
    h_dia = float(eph_t[1] - eph_t[0])
    h = h_dia * 86400.0                                    # s
    i = xp.clip(((t - T[0]) // h_dia).astype(xp.int64), 0, len(eph_t) - 2)
    s = ((t - T[i]) / h_dia)[:, None]                      # en [0, 1]
    r0, v0, r1, v1 = E[i, :3], E[i, 3:], E[i + 1, :3], E[i + 1, 3:]
    h00, h10, h01, h11 = 2*s**3 - 3*s**2 + 1, s**3 - 2*s**2 + s, -2*s**3 + 3*s**2, s**3 - s**2
    d00, d10, d01, d11 = 6*s**2 - 6*s, 3*s**2 - 4*s + 1, -6*s**2 + 6*s, 3*s**2 - 2*s
    r = h00*r0 + h10*h*v0 + h01*r1 + h11*h*v1
    v = (d00*r0 + d10*h*v0 + d01*r1 + d11*h*v1) / h
    return xp.concatenate([r, v], axis=1)


if __name__ == "__main__":
    eph = generar_efemerides(forzar=True)
    print(f"mu_Sol = {eph['mu']:.6f} km^3/s^2")
    # Error de interpolacion: reconstruir los nodos impares a partir de los pares (paso 2 dias)
    # da una cota superior del error con paso 1 dia (que es ~16 veces menor, error O(h^4)).
    pares = slice(0, None, 2)
    est = a_numpy(interpolar_hermite(np, eph["t"][pares], eph["tierra"][pares], eph["t"][1:-1:2]))
    err = np.linalg.norm(est[:, :3] - eph["tierra"][1:-1:2, :3], axis=1).max()
    print(f"Error Hermite Tierra con paso 2 d: {err:.2e} km (con paso 1 d ~{err / 16:.1e} km)")
