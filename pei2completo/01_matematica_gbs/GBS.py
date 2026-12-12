"""Propagador Gragg-Bulirsch-Stoer (GBS) — fiel a Gragg_Burlisch_Stoer.f90 y Stability.f90."""

import numpy as np

MESH_SEQUENCES = {
    "harmonic": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "bulirsch": [1, 2, 3, 4, 6, 8, 12, 16, 24, 32],
    "romberg":  [1, 2, 4, 8, 16, 32, 64, 128, 256, 512],
}


def mesh_refinement(nl, scheme="harmonic"):
    """Devuelve los primeros nl enteros N_1..N_nl de la secuencia elegida."""
    seq = MESH_SEQUENCES[scheme]
    return seq[:nl]


def modified_midpoint(F, t1, t2, U1, N):
    """Punto medio modificado (Euler + Leap-Frog 2N pasos + suavizado de Gragg). Devuelve (U, 2N+1)."""
    M = 2 * N
    h = (t2 - t1) / M
    U_prev = np.asarray(U1, dtype=float).copy()
    U_curr = U_prev + h * np.asarray(F(U_prev, t1), dtype=float)
    U_next = U_curr
    for i in range(1, M + 1):
        U_next = U_prev + 2.0 * h * np.asarray(F(U_curr, t1 + i * h), dtype=float)
        if i < M:
            U_prev, U_curr = U_curr, U_next
    return 0.25 * (U_next + 2.0 * U_curr + U_prev), M + 1


def richardson_extrapolation(N_levels, U_levels):
    """Extrapolacion de Richardson baricentrica en x_j = (1 / (2*N_j))^2 hacia h -> 0."""
    nl = len(N_levels)
    if nl == 1:
        return U_levels[0].copy()
    x = [(1.0 / (2.0 * n)) ** 2 for n in N_levels]
    num = np.zeros_like(U_levels[0], dtype=float)
    den = 0.0
    for j in range(nl):
        prod = 1.0
        for k in range(nl):
            if k != j:
                prod *= x[j] - x[k]
        alpha = 1.0 / (prod * x[j])
        num += alpha * U_levels[j]
        den += alpha
    return num / den


def gbs_step_fixed(F, t1, t2, U1, nl=4, scheme="harmonic"):
    """Paso GBS con numero fijo de niveles nl. Devuelve (U(t2), n_evals)."""
    N_seq = mesh_refinement(nl, scheme)
    U_levels, n_evals = [], 0
    for N in N_seq:
        U_n, ev = modified_midpoint(F, t1, t2, U1, N)
        U_levels.append(U_n)
        n_evals += ev
    return richardson_extrapolation(N_seq, U_levels), n_evals


def gbs_step_adaptive(F, t1, t2, U1, tol=1e-8, nl_max=8, scheme="harmonic"):
    """Paso GBS adaptativo (NL = 2..nl_max) hasta ||U_c - U_cs||_2 <= tol. Devuelve (U_cs, n_evals, err)."""
    N_seq = mesh_refinement(nl_max + 1, scheme)
    U_levels, n_evals = [], 0
    for idx in range(2):
        U_n, ev = modified_midpoint(F, t1, t2, U1, N_seq[idx])
        U_levels.append(U_n)
        n_evals += ev
    U_c = richardson_extrapolation(N_seq[:2], U_levels[:2])
    U_cs, err = U_c, float("inf")
    for nl in range(2, nl_max + 1):
        U_n, ev = modified_midpoint(F, t1, t2, U1, N_seq[nl])
        U_levels.append(U_n)
        n_evals += ev
        U_cs = richardson_extrapolation(N_seq[: nl + 1], U_levels[: nl + 1])
        err = float(np.linalg.norm(U_c - U_cs))
        if err <= tol:
            return U_cs, n_evals, err
        U_c = U_cs
    return U_cs, n_evals, err


def system_matrix(F, U0, t, eps=1e-6):
    """Jacobiano dF/dU en (U0, t) por diferencias finitas centradas."""
    U_base = np.asarray(U0, dtype=float)
    n = len(U_base)
    A = np.zeros((n, n), dtype=float)
    for j in range(n):
        Up, Um = U_base.copy(), U_base.copy()
        Up[j] += eps
        Um[j] -= eps
        A[:, j] = (np.asarray(F(Up, t), dtype=float) - np.asarray(F(Um, t), dtype=float)) / (2.0 * eps)
    return A


def eigenvalues_jacobian(F, U0, t, eps=1e-6):
    """Autovalores del Jacobiano dF/dU en (U0, t)."""
    return np.linalg.eigvals(system_matrix(F, U0, t, eps))


def gbs_scheme(F, t1, t2, U1, tol=1e-8, nl_max=8, scheme="harmonic"):
    """Control de paso por estabilidad dt = 0.1 / max(|lambda|) + gbs_step_adaptive."""
    U1s, t1s, t2s, total_evals = np.asarray(U1, dtype=float).copy(), float(t1), float(t1), 0
    while t2s < t2:
        max_lam = float(np.max(np.abs(eigenvalues_jacobian(F, U1s, t1s))))
        dt = (t2 - t1s) if max_lam == 0.0 else (0.1 / max_lam)
        t2s = t2 if (t1s + dt > t2) else (t1s + dt)
        U2, ev, _ = gbs_step_adaptive(F, t1s, t2s, U1s, tol, nl_max, scheme)
        U1s, t1s = U2, t2s
        total_evals += ev
    return U1s, total_evals


def integrate_gbs(F, t_grid, U0, tol=1e-8, nl_fixed=None, nl_max=8, scheme="harmonic"):
    """Integra dU/dt = F(U, t) sobre t_grid en modo fijo o adaptativo. Devuelve (U, total_evals)."""
    t = np.asarray(t_grid, dtype=float)
    U = np.zeros((len(t), len(U0)), dtype=float)
    U[0], total_evals = np.asarray(U0, dtype=float), 0
    for k in range(len(t) - 1):
        if nl_fixed is not None:
            U[k + 1], ev = gbs_step_fixed(F, t[k], t[k + 1], U[k], nl_fixed, scheme)
        else:
            U[k + 1], ev = gbs_scheme(F, t[k], t[k + 1], U[k], tol, nl_max, scheme)
        total_evals += ev
    return U, total_evals
