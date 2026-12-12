# 05 — Paralelización de tareas GMAT en GPU

En esta carpeta se explorará cómo acelerar cálculos orbitales usando la **GPU** y conectarlos con **GMAT**.

## Dos enfoques posibles (según el esquema de clase)

1. **Funcionalidad propia en GPU (desde GMAT):**
   - Implementar un módulo/plugin (`.dll` con CUDA u OpenCL) que GMAT invoque directamente para acelerar cálculos pesados (por ejemplo, propagación en paralelo o evaluación masiva de fuerzas/órbitas).

2. **Calcular en GPU y pasar resultados a GMAT:**
   - Ejecutar en GPU (por ejemplo, desde Python con CuPy/Numba/PyTorch o en C++/CUDA) un barrido masivo de trayectorias (Monte Carlo, familias de órbitas o sensibilidad de parámetros) y enviar las condiciones óptimas seleccionadas a GMAT vía `02_interfaz/gmat_client.py` + `MCP-GMAT` para su validación de alta fidelidad.

## Qué hacer aquí

- Definir el problema de prueba (por ejemplo, propagar $N$ órbitas en paralelo: $N = 100, 1000, 10000$).
- Comparar el tiempo de ejecución **CPU vs GPU** (enlazando los resultados con `04_esfuerzo_computacional/`).
- Conectar la salida de GPU con `02_interfaz/gmat_client.py` para validar al menos una órbita resultante en GMAT.
