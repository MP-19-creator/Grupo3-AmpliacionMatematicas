"""Problema de Lambert vectorizado: resuelve N transferencias a la vez (una por hilo de la GPU).

Formulacion de variable universal (Bate-Mueller-White / Curtis, cap. 5.3), 0 revoluciones, prograda
(momento angular con componente z > 0 en ejes ecliptica). Para cada celda se busca z tal que
    sqrt(mu) * TOF = (y/C)^(3/2) S + A sqrt(y),   y = r1 + r2 + A (z S - 1)/sqrt(C)
El tiempo de vuelo crece monotonamente con z en la rama de 0 revoluciones, asi que se resuelve con
biseccion de numero de iteraciones fijo: sin ramas divergentes, ideal para GPU (todas las celdas hacen
exactamente las mismas operaciones). El mismo codigo corre en NumPy (CPU) y en CuPy (GPU).
"""

import math

Z_MAX = 4.0 * math.pi**2      # limite de la rama de 0 revoluciones (elipse degenerada)
Z_MIN = -4.0 * math.pi**2 * 25  # hiperbolas muy rapidas: muy por debajo de lo necesario


def stumpff(xp, z):
    """Funciones de Stumpff C(z), S(z) vectorizadas y estables cerca de z = 0."""
    zp = xp.where(z > 1e-6, z, 1.0)
    zn = xp.where(z < -1e-6, -z, 1.0)
    sp, sn = xp.sqrt(zp), xp.sqrt(zn)
    C = xp.where(z > 1e-6, (1.0 - xp.cos(sp)) / zp,
        xp.where(z < -1e-6, (xp.cosh(sn) - 1.0) / zn, 0.5 - z / 24.0 + z**2 / 720.0))
    S = xp.where(z > 1e-6, (sp - xp.sin(sp)) / sp**3,
        xp.where(z < -1e-6, (xp.sinh(sn) - sn) / sn**3, 1.0 / 6.0 - z / 120.0 + z**2 / 5040.0))
    return C, S


def lambert(xp, r1, r2, tof, mu, n_iter=90):
    """Lambert por lotes.

    r1, r2: (N,3) posiciones [km]; tof: (N,) tiempo de vuelo [s]; mu [km^3/s^2].
    Devuelve v1, v2 (N,3) [km/s] y una mascara 'valida' (False si la geometria es singular: angulo de
    transferencia ~180 grados, o si no hay solucion de 0 revoluciones).
    """
    r1, r2, tof = xp.asarray(r1, dtype=xp.float64), xp.asarray(r2, dtype=xp.float64), xp.asarray(tof, dtype=xp.float64)
    n1, n2 = xp.linalg.norm(r1, axis=1), xp.linalg.norm(r2, axis=1)
    cos_dth = xp.clip(xp.sum(r1 * r2, axis=1) / (n1 * n2), -1.0, 1.0)
    cz = r1[:, 0] * r2[:, 1] - r1[:, 1] * r2[:, 0]
    dth = xp.where(cz >= 0.0, xp.arccos(cos_dth), 2.0 * math.pi - xp.arccos(cos_dth))   # prograda
    A = xp.sin(dth) * xp.sqrt(n1 * n2 / (1.0 - cos_dth))

    def tiempo(z):
        C, S = stumpff(xp, z)
        y = n1 + n2 + A * (z * S - 1.0) / xp.sqrt(C)
        ys = xp.maximum(y, 0.0)
        t = ((ys / C) ** 1.5 * S + A * xp.sqrt(ys)) / math.sqrt(mu)
        return xp.where(y > 0.0, t, -xp.inf), y   # y<0: geometria imposible -> "tiempo demasiado corto"

    lo = xp.full_like(tof, Z_MIN)
    hi = xp.full_like(tof, Z_MAX * (1.0 - 1e-12))
    for _ in range(n_iter):                    # biseccion: mismo numero de pasos en todas las celdas
        z = 0.5 * (lo + hi)
        t, _ = tiempo(z)
        mayor = t > tof
        hi = xp.where(mayor, z, hi)
        lo = xp.where(mayor, lo, z)
    z = 0.5 * (lo + hi)
    t, y = tiempo(z)

    f = 1.0 - y / n1
    g = A * xp.sqrt(xp.maximum(y, 0.0) / mu)
    gdot = 1.0 - y / n2
    gs = xp.where(xp.abs(g) > 0, g, 1.0)[:, None]
    v1 = (r2 - f[:, None] * r1) / gs
    v2 = (gdot[:, None] * r2 - r1) / gs

    valida = (xp.abs(t - tof) < 1e-6 * tof) & (y > 0) & (xp.abs(dth - math.pi) > math.radians(0.5))
    return v1, v2, valida


def inclinacion(xp, r, v):
    """Inclinacion [deg] de la orbita respecto al plano de referencia (ecliptica J2000)."""
    h = xp.cross(r, v)
    return xp.degrees(xp.arccos(xp.clip(h[:, 2] / xp.linalg.norm(h, axis=1), -1.0, 1.0)))
