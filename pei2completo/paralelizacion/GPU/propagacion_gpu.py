"""Propagacion por lotes de N trayectorias en GPU con el esquema GBS del curso.

Es la misma formulacion de 01_matematica_gbs/GBS.py (punto medio modificado de Gragg + extrapolacion de
Richardson en h^2 con la secuencia armonica), pero con el estado de todas las trayectorias en una
matriz (N, 6) y escrita con `xp` (NumPy o CuPy): cada evaluacion de F(U) calcula las N aceleraciones a
la vez en la GPU.

Como cada celda del porkchop tiene un tiempo de vuelo distinto, se integra en tiempo adimensional
tau = t / TOF en [0, 1]:  dU/dtau = TOF * F(U). Asi todas las trayectorias dan los mismos pasos.
"""

import comun  # noqa: F401  (anade 01_matematica_gbs al sys.path)
from GBS import mesh_refinement, richardson_extrapolation   # reutilizadas tal cual de GBS.py


def F_kepler(xp, U, mu):
    """Problema de dos cuerpos heliocentrico (solo el Sol, como PropPk_ForceModel del porkchop)."""
    r, v = U[:, :3], U[:, 3:]
    r3 = xp.linalg.norm(r, axis=1, keepdims=True) ** 3
    return xp.concatenate([v, -mu * r / r3], axis=1)


def gbs_paso_lote(xp, F, U1, h, N_levels):
    """Un paso GBS de tamano h para todo el lote (paso fijo, nl niveles). El punto medio modificado
    se reescribe para arrays (N,6) en GPU; la extrapolacion es richardson_extrapolation de GBS.py."""
    U_levels = []
    for N in N_levels:
        M = 2 * N
        hh = h / M
        U_prev = U1
        U_curr = U1 + hh * F(U1)                       # arranque Euler
        for i in range(1, M + 1):                       # Leap-Frog
            U_next = U_prev + 2.0 * hh * F(U_curr)
            if i < M:
                U_prev, U_curr = U_curr, U_next
        U_levels.append(0.25 * (U_next + 2.0 * U_curr + U_prev))   # suavizado de Gragg
    return richardson_extrapolation(N_levels, U_levels)


def propagar_lote(xp, r0, v0, tof, mu, n_pasos=200, nl=6, guardar_cada=0):
    """Propaga N trayectorias keplerianas desde (r0, v0) durante tof [s] (vector, uno por trayectoria).

    Devuelve el estado final (N,6) y, si guardar_cada > 0, la historia (n_guardados, N, 6).
    Evaluaciones de F por trayectoria: n_pasos * sum(2N_j + 1).
    """
    U = xp.concatenate([xp.asarray(r0, dtype=xp.float64), xp.asarray(v0, dtype=xp.float64)], axis=1)
    escala = xp.asarray(tof, dtype=xp.float64)[:, None]
    F = lambda U: escala * F_kepler(xp, U, mu)          # dU/dtau
    N_levels = mesh_refinement(nl, "harmonic")
    h = 1.0 / n_pasos
    hist = [U] if guardar_cada else None
    for k in range(n_pasos):
        U = gbs_paso_lote(xp, F, U, h, N_levels)
        if guardar_cada and ((k + 1) % guardar_cada == 0 or k + 1 == n_pasos):
            hist.append(U)
    n_evals = n_pasos * sum(2 * n + 1 for n in N_levels)
    return U, (xp.stack(hist) if hist is not None else None), n_evals


# ---------------------------------------------------------------------------
# Version "un hilo = una trayectoria": kernel CUDA propio (CuPy RawKernel)
# ---------------------------------------------------------------------------
# La version vectorizada de arriba lanza ~15 kernels pequenos por evaluacion de F; con N moderado el
# coste lo domina el lanzamiento de kernels, no el calculo. Aqui cada hilo de la GPU integra su
# trayectoria completa (todos los pasos GBS) con el estado en registros: un unico lanzamiento.

_CODIGO_CUDA = r"""
#define MAXNL 10
__device__ void F(const double *U, double s, double mu, double *dU) {
    double r2 = U[0]*U[0] + U[1]*U[1] + U[2]*U[2];
    double k = -mu / (r2 * sqrt(r2));
    dU[0] = s*U[3]; dU[1] = s*U[4]; dU[2] = s*U[5];
    dU[3] = s*k*U[0]; dU[4] = s*k*U[1]; dU[5] = s*k*U[2];
}

extern "C" __global__ void gbs_kepler(const double *U0, const double *tof, double *Uf,
                                      const int n, const int n_pasos, const int nl,
                                      const int *Nlev, const double *w, const double mu) {
    int id = blockDim.x * blockIdx.x + threadIdx.x;
    if (id >= n) return;
    double U[6], Up[6], Uc[6], Un[6], Ue[6], dU[6];
    double s = tof[id];                       // dU/dtau = TOF * F(U), tau en [0, 1]
    double h = 1.0 / n_pasos;
    for (int c = 0; c < 6; c++) U[c] = U0[6*id + c];
    for (int p = 0; p < n_pasos; p++) {
        for (int c = 0; c < 6; c++) Ue[c] = 0.0;
        for (int l = 0; l < nl; l++) {        // niveles de la extrapolacion
            int M = 2 * Nlev[l];
            double hh = h / M;
            F(U, s, mu, dU);
            for (int c = 0; c < 6; c++) { Up[c] = U[c]; Uc[c] = U[c] + hh*dU[c]; }   // Euler
            for (int i = 1; i <= M; i++) {                                          // Leap-Frog
                F(Uc, s, mu, dU);
                for (int c = 0; c < 6; c++) Un[c] = Up[c] + 2.0*hh*dU[c];
                if (i < M) for (int c = 0; c < 6; c++) { Up[c] = Uc[c]; Uc[c] = Un[c]; }
            }
            for (int c = 0; c < 6; c++)                                             // Gragg + Richardson
                Ue[c] += w[l] * 0.25 * (Un[c] + 2.0*Uc[c] + Up[c]);
        }
        for (int c = 0; c < 6; c++) U[c] = Ue[c];
    }
    for (int c = 0; c < 6; c++) Uf[6*id + c] = U[c];
}
"""
_kernel = None


def pesos_richardson(N_levels):
    """Pesos normalizados de la extrapolacion: richardson_extrapolation de GBS.py aplicada a la base
    canonica (es lineal en U_levels), asi el kernel usa exactamente los mismos coeficientes."""
    import numpy as np
    base = np.eye(len(N_levels))
    return richardson_extrapolation(N_levels, [base[k] for k in range(len(N_levels))])


def propagar_lote_kernel(cp, r0, v0, tof, mu, n_pasos=200, nl=6, hilos_bloque=128):
    """Igual que propagar_lote (sin historia) pero con un hilo CUDA por trayectoria."""
    global _kernel
    if _kernel is None:
        _kernel = cp.RawKernel(_CODIGO_CUDA, "gbs_kepler")
    U0 = cp.ascontiguousarray(cp.concatenate([cp.asarray(r0, dtype=cp.float64),
                                              cp.asarray(v0, dtype=cp.float64)], axis=1))
    tof = cp.ascontiguousarray(cp.asarray(tof, dtype=cp.float64))
    n = U0.shape[0]
    N_levels = mesh_refinement(nl, "harmonic")
    Nlev = cp.asarray(N_levels, dtype=cp.int32)
    w = cp.asarray(pesos_richardson(N_levels))
    Uf = cp.empty_like(U0)
    bloques = (n + hilos_bloque - 1) // hilos_bloque
    _kernel((bloques,), (hilos_bloque,), (U0, tof, Uf, cp.int32(n), cp.int32(n_pasos), cp.int32(nl),
                                          Nlev, w, cp.float64(mu)))
    n_evals = n_pasos * sum(2 * k + 1 for k in N_levels)
    return Uf, None, n_evals
