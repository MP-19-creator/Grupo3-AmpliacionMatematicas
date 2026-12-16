"""Validacion/refinado en GMAT de las celdas del porkchop calculadas en GPU, repartidas entre varias
sesiones de MCP-GMAT que corren a la vez (cada sesion es un proceso GMAT independiente).

Se usa el mismo modelo que active/space_physics/Europa_Porkchop.script (Sol como unica masa puntual,
RungeKutta89 con Accuracy 1e-12, mismo DC y mismas tolerancias), pero sin continuacion entre celdas:
cada celda parte de la semilla Δv que da el Lambert en GPU, asi las celdas son independientes y se
pueden repartir entre sesiones.

Modos:
  'propagar': sin Target. Aplica el Δv de la GPU, propaga con GMAT y mide a que distancia de Jupiter
              llega (valida la solucion GPU con el propagador de alta fidelidad de GMAT).
  'refinar':  Target con el DC de Rubén partiendo de la semilla GPU (debe converger en 1 iteracion).
"""

import time

import numpy as np

from comun import dir_trabajo_gmat, ejecutar_scripts_gmat, leer_report, ruta_gmat

COLUMNAS = ["t0", "tA", "TOF", "dvx", "dvy", "dvz", "vax", "vay", "vaz", "miss", "inc", "nprop"]


def script_lote(celdas, report_path, modo="refinar", dc_path=None):
    """Script GMAT para un lote de celdas. celdas: (n, 5) con [t0 MJD, tA MJD, dvx, dvy, dvz]."""
    n = len(celdas)
    init = "\n".join(f"S({k + 1},{c + 1}) = {celdas[k, c]:.15g};" for k in range(n) for c in range(5))
    maniobra = """      Maneuver TJI(Sonda);
      inc = Sonda.SunEc.INC;
      Propagate PropPk(Sonda) {Sonda.ElapsedDays = TOF};
      miss = Sonda.Jupiter.RMAG;
      vax = Sonda.JupiterEc.VX;
      vay = Sonda.JupiterEc.VY;
      vaz = Sonda.JupiterEc.VZ;
      nprop = nprop + 1;"""
    if modo == "refinar":
        cuerpo = f"""   Target DC {{SolveMode = Solve, ExitMode = DiscardAndContinue, ShowProgressWindow = false}};
      Vary DC(TJI.Element1 = dvx, {{Perturbation = 1e-5, Lower = -50, Upper = 50, MaxStep = 0.5, AdditiveScaleFactor = 0.0, MultiplicativeScaleFactor = 1.0}});
      Vary DC(TJI.Element2 = dvy, {{Perturbation = 1e-5, Lower = -50, Upper = 50, MaxStep = 0.5, AdditiveScaleFactor = 0.0, MultiplicativeScaleFactor = 1.0}});
      Vary DC(TJI.Element3 = dvz, {{Perturbation = 1e-5, Lower = -50, Upper = 50, MaxStep = 0.5, AdditiveScaleFactor = 0.0, MultiplicativeScaleFactor = 1.0}});
   {maniobra}
      Achieve DC(Sonda.JupiterEc.X = 0, {{Tolerance = 10}});
      Achieve DC(Sonda.JupiterEc.Y = 0, {{Tolerance = 10}});
      Achieve DC(Sonda.JupiterEc.Z = 0, {{Tolerance = 10}});
   EndTarget;"""
    else:
        cuerpo = f"""   TJI.Element1 = dvx;
   TJI.Element2 = dvy;
   TJI.Element3 = dvz;
{maniobra.replace('      ', '   ')}"""
    dc = f"\nDC.ReportFile = '{ruta_gmat(dc_path)}';" if dc_path else ""

    return f"""% Lote de {n} celdas del porkchop Tierra-Jupiter (modo {modo}). Generado por gmat_paralelo.py
Create Spacecraft Sonda;
Sonda.DateFormat = UTCModJulian;
Sonda.Epoch = '{celdas[0, 0]}';
Sonda.CoordinateSystem = EarthMJ2000Ec;
Sonda.DisplayStateType = Cartesian;
Sonda.DryMass = 1000;

Create ForceModel PropPk_ForceModel;
PropPk_ForceModel.CentralBody = Sun;
PropPk_ForceModel.PointMasses = {{Sun}};
PropPk_ForceModel.Drag = None;
PropPk_ForceModel.SRP = Off;
PropPk_ForceModel.RelativisticCorrection = Off;
PropPk_ForceModel.ErrorControl = RSSStep;

Create Propagator PropPk;
PropPk.FM = PropPk_ForceModel;
PropPk.Type = RungeKutta89;
PropPk.InitialStepSize = 600;
PropPk.Accuracy = 1e-12;
PropPk.MinStep = 0.001;
PropPk.MaxStep = 86400;
PropPk.MaxStepAttempts = 50;
PropPk.StopIfAccuracyIsViolated = true;

Create ImpulsiveBurn TJI;
TJI.CoordinateSystem = EarthMJ2000Ec;
TJI.DecrementMass = false;

Create CoordinateSystem SunEc;
SunEc.Origin = Sun;
SunEc.Axes = MJ2000Ec;
Create CoordinateSystem JupiterEc;
JupiterEc.Origin = Jupiter;
JupiterEc.Axes = MJ2000Ec;

Create DifferentialCorrector DC;
DC.ShowProgress = false;
DC.ReportStyle = Normal;{dc}
DC.MaximumIterations = 15;
DC.DerivativeMethod = ForwardDifference;
DC.Algorithm = NewtonRaphson;

Create ReportFile R;
R.Filename = '{ruta_gmat(report_path)}';
R.SolverIterations = None;
R.Precision = 15;
R.WriteHeaders = true;
R.LeftJustify = On;
R.FixedWidth = false;
R.Delimiter = ' ';

Create Array S[{n},5];
Create Variable k t0 tA TOF dvx dvy dvz vax vay vaz miss inc nprop;
{init}

BeginMissionSequence;
For k = 1:1:{n};
   t0 = S(k,1);
   tA = S(k,2);
   TOF = tA - t0;
   dvx = S(k,3);
   dvy = S(k,4);
   dvz = S(k,5);
   nprop = 0;
   Sonda.UTCModJulian = t0;
   Sonda.EarthMJ2000Ec.X = 0;
   Sonda.EarthMJ2000Ec.Y = 0;
   Sonda.EarthMJ2000Ec.Z = 0;
   Sonda.EarthMJ2000Ec.VX = 0;
   Sonda.EarthMJ2000Ec.VY = 0;
   Sonda.EarthMJ2000Ec.VZ = 0;
{cuerpo}
   Report R t0 tA TOF TJI.Element1 TJI.Element2 TJI.Element3 vax vay vaz miss inc nprop;
EndFor;
"""


def ejecutar_en_gmat(celdas, modo="refinar", n_sesiones=4, tam_lote=40, nombre="porkchop"):
    """Reparte las celdas en lotes de tam_lote, los ejecuta en n_sesiones GMAT simultaneas y junta los
    resultados en un array (n, len(COLUMNAS)) en el mismo orden que 'celdas'."""
    celdas = np.asarray(celdas, dtype=float)
    trabajo = dir_trabajo_gmat(f"{nombre}_{modo}")
    lotes = [np.arange(i, min(i + tam_lote, len(celdas))) for i in range(0, len(celdas), tam_lote)]
    scripts, reports = [], []
    for j, idx in enumerate(lotes):
        rep = trabajo / f"lote_{j:04d}.txt"
        rep.unlink(missing_ok=True)
        reports.append(rep)
        scripts.append(script_lote(celdas[idx], rep, modo, dc_path=trabajo / f"dc_{j:04d}.data"))

    t0 = time.perf_counter()
    res = ejecutar_scripts_gmat(scripts, n_sesiones=n_sesiones)
    t_total = time.perf_counter() - t0

    salida = np.full((len(celdas), len(COLUMNAS)), np.nan)
    errores = []
    for idx, rep, st in zip(lotes, reports, res["scripts"]):
        if not st["ok"]:
            errores.append(st["error"])
        if rep.is_file():
            _, datos = leer_report(rep)
            salida[idx[:len(datos)]] = datos
    return {"datos": salida, "columnas": COLUMNAS, "t_total_s": t_total, "n_sesiones": res["n_sesiones"],
            "n_lotes": len(lotes), "errores": errores}


if __name__ == "__main__":
    # Prueba rapida: 8 celdas con una semilla cualquiera (las semillas de Rubén) en modo refinar
    celdas = np.array([[32898.5, 33598.5 + 5 * j, -3.05006, -8.87031, -5.03865] for j in range(8)])
    r = ejecutar_en_gmat(celdas, modo="refinar", n_sesiones=2, tam_lote=4, nombre="prueba")
    print(f"{r['t_total_s']:.1f} s, errores: {r['errores']}")
    for fila in r["datos"]:
        print(" ".join(f"{x:.6g}" for x in fila))
