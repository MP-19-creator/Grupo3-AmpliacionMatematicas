# Motor numérico — Base matemática de GBS en Python (`GBS.py`)

Implementación limpia y autocontenida del propagador **Gragg–Bulirsch–Stoer (GBS)** siguiendo la formulación del curso (`jahrWork/NumericalHUB -> Gragg_Burlisch_Stoer.f90`), diseñada con funciones puras y solo `numpy` para traducirla 1-a-1 a C++ en el siguiente paso.

## Archivos

- `GBS.py` — Núcleo matemático del propagador GBS:
  1. `mesh_refinement`: secuencias armónica (`[1..10]`, por defecto), Bulirsch y Romberg.
  2. `modified_midpoint`: arranque Euler explícito + bucle Leap-Frog ($i = 1 \dots 2N$) + suavizado de Gragg en $t_2$, contando exactamente $2N + 1$ evaluaciones de $F(U, t)$.
  3. `richardson_extrapolation`: extrapolación de Richardson a $h \to 0$ en forma baricéntrica de Lagrange sobre $x_j = h_j^2 = (1 / 2N_j)^2$.
  4. `gbs_step_fixed`, `gbs_step_adaptive` y `integrate_gbs`: paso fijo en niveles, paso adaptativo por tolerancia ($\|U_c - U_{cs}\|_2 \le \text{tol}$, reutilizando niveles previos) e integración sobre una malla de tiempos `t_grid` devolviendo la trayectoria y el esfuerzo total (`n_evals`).
- `tests/test_gbs.py` — Validación rápida en una órbita elíptica de Kepler 3D ($e = 0.5$, 1 periodo completo) midiendo error de cierre, conservación de energía específica y esfuerzo computacional. La física de Kepler (EDO, energía, condiciones iniciales y periodo) vive en `active/space_physics/kepler.py`, y `tests/test_gbs.py` la junta con `GBS.py` mediante `propagar_kepler`.

## Cómo ejecutar la validación

Desde la raíz del repositorio:

```powershell
python pei2completo/tests/test_gbs.py
```

## Conexión con el siguiente paso (`gbs_gmat_plugin/`)

`GBS.py` evita clases y abstracciones propias de Python: sus funciones (`mesh_refinement`, `modified_midpoint`, `richardson_extrapolation`, `gbs_step_fixed`, `gbs_step_adaptive`) se traducen directamente línea a línea a `gbs_gmat_plugin/GBS.hpp` y `gbs_gmat_plugin/GBS_plugin.cpp` para compilar `GBS.dll` e integrarlo como propagador seleccionable en GMAT.
