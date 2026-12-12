# 04 — Estudio de esfuerzo computacional

En esta carpeta se medirá y comparará el rendimiento y la precisión de distintos propagadores de GMAT (`RungeKutta89`, `PrinceDormand78`, `AdamsBashforthMoulton`, etc.) y, a futuro, nuestro propagador propio `GBS.dll`.

## Métricas a medir

- **Tiempo de ejecución:** tiempo real que tarda GMAT en propagar la misma órbita y duración.
- **Pasos / evaluaciones:** esfuerzo numérico necesario para alcanzar una tolerancia dada.
- **Precisión / error:** error en posición y velocidad frente a una órbita de referencia o deriva de energía/semieje mayor tras varias revoluciones.

## Cómo reutiliza `02_interfaz/`

Los experimentos de esta carpeta importarán directamente las funciones de `02_interfaz/gmat_client.py` para variar el propagador, la duración o las tolerancias sin duplicar lógica de conexión con `MCP-GMAT`.
