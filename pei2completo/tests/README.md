# 04 — Estudio de esfuerzo computacional

En esta carpeta se medirá y comparará el rendimiento y la precisión de distintos propagadores de GMAT (`RungeKutta89`, `PrinceDormand78`, `AdamsBashforthMoulton`, etc.) y, a futuro, nuestro propagador propio `GBS.dll`.

## Métricas a medir

- **Tiempo de ejecución:** tiempo real que tarda GMAT en propagar la misma órbita y duración.
- **Pasos / evaluaciones:** esfuerzo numérico necesario para alcanzar una tolerancia dada.
- **Precisión / error:** error en posición y velocidad frente a una órbita de referencia o deriva de energía/semieje mayor tras varias revoluciones.

## Cómo reutiliza `active/gui_orchestrator/`

Los experimentos de esta carpeta importan directamente las funciones de `active/gui_orchestrator/web_app.py` para variar el propagador, la duración o las tolerancias sin duplicar lógica de conexión con `MCP-GMAT`.

## Resultados

Medido en un portátil con RTX 3050 Laptop (4 GB, float64) y GMAT R2026a.

**Porkchop (malla de Rubén, 31 × 74 = 2294 celdas)** — `../paralelizacion/GPU/resultados/porkchop_gpu.png`

- GPU: Lambert de las 2294 celdas en ~0,1 s y propagación GBS de todas (100 pasos × 6 niveles = 4800 evaluaciones de F por trayectoria) en 0,02 s. El miss máximo en Júpiter es de 0,011 km.
- C3 mínimo = 79,9 km²/s², con salida el 23/02/2031 y llegada el 17/03/2033 (TOF 753 d) y v∞ de llegada = 7,05 km/s.
- **GMAT, modo `refinar`, las 2294 celdas con 4 sesiones: 842 s (14 min), frente a las ~1,5–2,5 h del script en serie.** Convergen las 2294/2294 (miss máximo en GMAT de 0,011 km). El DC acepta la semilla GPU sin iterar (2 propagaciones por celda: la nominal y la final). La Δv y la v∞ de GMAT coinciden con las de la GPU por debajo de 1e-4 m/s.

**CPU frente a GPU** — `resultados/benchmark.png`, `benchmark_gpu.csv`

| N celdas | Lambert CPU | Lambert GPU | GBS CPU (NumPy) | GBS GPU vectorizado | GBS GPU kernel (1 hilo/trayectoria) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 294 | 0,037 s | 0,16 s | 0,92 s | 1,5 s | **0,022 s** (×41) |
| 22 326 | 0,18 s | 0,11 s | 16,0 s | 1,4 s | **0,077 s** (×207) |
| 176 781 | 3,4 s | 0,24 s | 188 s | 6,1 s | **0,60 s** (×312) |
| 704 881 | — | 0,92 s | — | 23,8 s | **2,4 s** |

- La versión CuPy «tipo NumPy» lanza ~15 kernels pequeños por evaluación de F, y con N pequeño el coste lo domina el lanzamiento de kernels: es más lenta que la CPU. El kernel propio, que integra cada trayectoria entera en registros con un único lanzamiento, es la paralelización que de verdad compensa.
- La RTX 3050 calcula en float64 a 1/64 de su velocidad en float32, así que en una GPU de cálculo la ganancia sería bastante mayor.
- El Lambert hace solo 90 iteraciones de bisección: con N pequeño gana la CPU y desde N ≈ 10⁴ gana la GPU.

**GMAT en serie frente a en paralelo** — `resultados/benchmark_gmat.csv`: con 48 celdas en modo `propagar`, 1 sesión tarda 42 s, 2 sesiones 39 s y 4 sesiones 26 s (×1,6). Con tan pocas celdas pesa el arranque de cada proceso GMAT (unos segundos). En la ejecución completa (2294 celdas) el coste baja a 0,37 s/celda con 4 sesiones, frente a 0,87 s/celda con 1.
