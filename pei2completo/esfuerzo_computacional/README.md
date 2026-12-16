# Esfuerzo computacional y comparativa de paralelización

Módulo independiente de `pei2completo/` que reúne y ejecuta las comparativas visualizadas en la pestaña **Esfuerzo y paralelización** de `active/gui_orchestrator/`:

1. **Nuestro `GBS` vs propagadores de GMAT** (`RungeKutta89`, `PrinceDormand78`, `RungeKutta68`, `PrinceDormand45`, `BulirschStoer`, `AdamsBashforthMoulton`), tanto en `Mision_Europa_congelada.script` como en órbita LEO de referencia.
2. **1 núcleo vs varios núcleos en CPU** (sesiones GMAT paralelas vía `MCP-GMAT`, leyendo `tests/resultados/benchmark_gmat.csv` y `paralelizacion/CPU/resultados/benchmark_cpu.json`).
3. **Paralelización en GPU (CUDA/CuPy)** (leyendo `tests/resultados/benchmark_gpu.csv` y comparando el porkchop de 2 294 celdas entre 1 núcleo GMAT, K núcleos GMAT, CPU NumPy y GPU CUDA).

## Uso desde consola (raíz del repositorio)

```powershell
python pei2completo/esfuerzo_computacional/comparativa.py
python pei2completo/esfuerzo_computacional/comparativa.py --ejecutar leo
python pei2completo/esfuerzo_computacional/comparativa.py --ejecutar europa
python pei2completo/esfuerzo_computacional/comparativa.py --ejecutar cpu --celdas 48 --nucleos 1,2,4
```

La interfaz web (`active/gui_orchestrator/web_app.py`) importa directamente `cargar_rendimiento`, `ejecutar_comparativa_propagadores` y `ejecutar_escalado_cpu` desde `comparativa.py`.
