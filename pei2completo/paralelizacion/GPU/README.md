# 05 — Paralelización en GPU + GMAT vía MCP en paralelo

Hito 7.6 («Parallel programming with GPUs»), aplicado al porkchop Tierra–Júpiter de la misión Europa (`active/space_physics/Europa_Porkchop.script`).

## Idea

El script de GMAT resuelve las 2294 celdas del porkchop **una tras otra**: en cada celda, un `Target` con DC (Lambert por disparo) que parte de la solución de la celda anterior. Tarda ~1,5–2,5 h. Como el modelo es kepleriano heliocéntrico (solo el Sol como masa puntual), cada celda es exactamente un **problema de Lambert**, y las celdas son independientes. Por eso:

1. **GPU**: se resuelven todas las celdas a la vez (un hilo por celda) y se propagan todas las trayectorias con el **GBS del curso** para comprobar que llegan a Júpiter.
2. **GMAT vía MCP, en paralelo**: cada celda se valida o refina en GMAT partiendo de la semilla GPU, repartiendo lotes entre varias sesiones de `MCP-GMAT` simultáneas (cada sesión es un proceso GMAT). Sin continuación entre celdas, nada obliga a ir en serie.

```
GMAT (MCP) ──efemérides Tierra/Júpiter──► GPU: Lambert de N celdas ─► GPU: GBS de N trayectorias
                                                    │ Δv semilla
                                                    ▼
                          GMAT (MCP) × K sesiones simultáneas: Target/DC de Rubén (1 iteración)
```

## Ficheros

| Fichero | Qué hace |
| :--- | :--- |
| `comun.py` | Backend NumPy/CuPy y reexportación del ejecutor MCP-GMAT de `active/gui_orchestrator/web_app.py` (`ejecutar_scripts_gmat`). |
| `efemerides_gmat.py` | Saca de GMAT los estados heliocéntricos (SunEc) de la Tierra y Júpiter con paso de 1 día, y μ☉ (3.ª ley de Kepler con a y T de GMAT). Interpolación de Hermite en GPU. Caché en `resultados/efemerides_gmat.npz`. |
| `lambert_gpu.py` | Lambert vectorizado (variable universal, bisección con número fijo de iteraciones, 0 revoluciones, prógrado). Mismo código en CPU y GPU. |
| `propagacion_gpu.py` | GBS en lote: versión vectorizada (`propagar_lote`, reutiliza `richardson_extrapolation` de `active/numerical_engine/GBS.py` y `F_kepler` de `active/space_physics/kepler.py`) y **kernel CUDA propio con un hilo por trayectoria** (`propagar_lote_kernel`). |
| `gmat_paralelo.py` | Genera scripts de GMAT por lotes con el mismo modelo, propagador y DC que el de Rubén, y los ejecuta en paralelo. Modos `propagar` (solo valida) y `refinar` (Target). |
| `porkchop.py` | Programa principal: porkchop en GPU, figura, CSV y validación opcional en GMAT. |
| `../../tests/benchmark_paralelizacion.py` | CPU frente a GPU para N = 2294 … 7·10⁵, y GMAT con 1, 2 y 4 sesiones. |
| `../../tests/test_gpu.py` | Pruebas: Lambert (Curtis, ej. 5.2), GBS en lote = `GBS.py`, CPU = GPU y que el Lambert propagado llega al objetivo. |

## Requisitos (una sola vez)

```powershell
conda install -n <tu_entorno> -c conda-forge cupy "pydantic>=2.12" "platformdirs>=4" "mcp>=2" pywin32
python -m gmat_mcp.cli init --root "C:\ruta\SIN\acentos\gmat-win-R2026a"     # desde pei2completo/MCP-GMAT con PYTHONPATH=src
python -m gmat_mcp.cli doctor
```

- **GMAT tiene que estar en una ruta sin acentos ni `º`**. Con la ruta de OneDrive de la UPM («Politécnica») el worker de GMAT revienta al arrancar (access violation). Por eso el código escribe los ficheros de GMAT en `%TEMP%`; si tu `%TEMP%` también tiene acentos o `ñ` (usuario `José`...), usa `C:\Users\Public\pei2_tmp` o la carpeta que indiques en la variable de entorno `PEI2_TMP`.
- CuPy necesita las cabeceras CUDA del entorno conda. `comun.py` define `CUDA_PATH` solo si no existe.
- Sin GPU, todo funciona en CPU (`--dispositivo cpu`).

## Uso (desde la raíz del repo)

```powershell
python pei2completo/tests/test_gpu.py
python pei2completo/paralelizacion/GPU/porkchop.py                          # porkchop en GPU (malla de Rubén)
python pei2completo/paralelizacion/GPU/porkchop.py --gmat refinar --sesiones 4   # + DC de GMAT en todas las celdas
python pei2completo/paralelizacion/GPU/porkchop.py --paso-salida 0.25 --paso-llegada 0.125   # 7·10^5 celdas
python pei2completo/tests/benchmark_paralelizacion.py
```

## Resultados

Medido en un portátil con RTX 3050 Laptop (4 GB, float64) y GMAT R2026a.

**Porkchop (malla de Rubén, 31 × 74 = 2294 celdas)** — `resultados/porkchop_gpu.png`

- GPU: Lambert de las 2294 celdas en ~0,1 s y propagación GBS de todas (100 pasos × 6 niveles = 4800 evaluaciones de F por trayectoria) en 0,02 s. El miss máximo en Júpiter es de 0,011 km.
- C3 mínimo = 79,9 km²/s², con salida el 23/02/2031 y llegada el 17/03/2033 (TOF 753 d) y v∞ de llegada = 7,05 km/s.
- **GMAT, modo `refinar`, las 2294 celdas con 4 sesiones: 842 s (14 min), frente a las ~1,5–2,5 h del script en serie.** Convergen las 2294/2294 (miss máximo en GMAT de 0,011 km). El DC acepta la semilla GPU sin iterar (2 propagaciones por celda: la nominal y la final). La Δv y la v∞ de GMAT coinciden con las de la GPU por debajo de 1e-4 m/s.

**CPU frente a GPU** — `../../tests/resultados/benchmark.png`, `benchmark_gpu.csv`

| N celdas | Lambert CPU | Lambert GPU | GBS CPU (NumPy) | GBS GPU vectorizado | GBS GPU kernel (1 hilo/trayectoria) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 294 | 0,037 s | 0,16 s | 0,92 s | 1,5 s | **0,022 s** (×41) |
| 22 326 | 0,18 s | 0,11 s | 16,0 s | 1,4 s | **0,077 s** (×207) |
| 176 781 | 3,4 s | 0,24 s | 188 s | 6,1 s | **0,60 s** (×312) |
| 704 881 | — | 0,92 s | — | 23,8 s | **2,4 s** |

- La versión CuPy «tipo NumPy» lanza ~15 kernels pequeños por evaluación de F, y con N pequeño el coste lo domina el lanzamiento de kernels: es más lenta que la CPU. El kernel propio, que integra cada trayectoria entera en registros con un único lanzamiento, es la paralelización que de verdad compensa.
- La RTX 3050 calcula en float64 a 1/64 de su velocidad en float32, así que en una GPU de cálculo la ganancia sería bastante mayor.
- El Lambert hace solo 90 iteraciones de bisección: con N pequeño gana la CPU y desde N ≈ 10⁴ gana la GPU.

**GMAT en serie frente a en paralelo** — `benchmark_gmat.csv`: con 48 celdas en modo `propagar`, 1 sesión tarda 42 s, 2 sesiones 39 s y 4 sesiones 26 s (×1,6). Con tan pocas celdas pesa el arranque de cada proceso GMAT (unos segundos). En la ejecución completa (2294 celdas) el coste baja a 0,37 s/celda con 4 sesiones, frente a 0,87 s/celda con 1.
