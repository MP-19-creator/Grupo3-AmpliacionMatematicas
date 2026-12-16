# Paralelización en CPU (GMAT en múltiples núcleos)

Orquestación mínima (~60 líneas, sin gráficas) para ejecutar las celdas del porkchop Tierra–Júpiter en `1, 2, 4, 8 y 16` procesos GMAT simultáneos y devolver los datos en JSON para pintarlos desde `active/gui_orchestrator/index.html`.

## Qué hace `gmat_cpu.py`

1. `preparar_celdas(n_celdas)`: selecciona `N_CELDAS` válidas con su semilla de Lambert.
2. `ejecutar_benchmark_cpu(...)`: para cada `k` en `NUCLEOS`, parte las celdas en lotes, llama a `ejecutar_en_gmat` (`../GPU/gmat_paralelo.py`, con cola dinámica `asyncio.Queue`), calcula `tiempo_s`, `speedup`, `eficiencia` y `s_por_celda`, y guarda `resultados/benchmark_cpu.json`.

## Uso

```powershell
python pei2completo/paralelizacion/CPU/gmat_cpu.py
```

O importándolo desde `active/gui_orchestrator/web_app.py`:

```python
from gmat_cpu import ejecutar_benchmark_cpu
datos = ejecutar_benchmark_cpu(n_celdas=240, nucleos=[1, 2, 4, 8, 16])
```
