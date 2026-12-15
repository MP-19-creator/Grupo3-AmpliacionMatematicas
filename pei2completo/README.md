# PEI2 — Propagación Orbital con GMAT, MCP-GMAT y GBS

Base limpia y modular para automatizar simulaciones orbitales en **NASA GMAT** reutilizando el servidor **MCP-GMAT**, con una interfaz web simple y estructura preparada para integrar nuestro propagador **GBS** (Gragg-Bulirsch-Stoer) y comparar su esfuerzo computacional.

## Requisitos mínimos

- **Python 3.11+**
- **NASA GMAT** instalado localmente y configurado con `MCP-GMAT` (`python -m gmat_mcp.cli init --root "C:\ruta\a\GMAT"`).

## Estructura de `pei2completo/`

| Carpeta | Contenido | Estado |
| :--- | :--- | :--- |
| `ArchivosNecesarios/` | Enunciado, rúbrica e hitos oficiales de la PEI2. | Intacto |
| `MCP-GMAT/` | Servidor MCP oficial para NASA GMAT (reutilizado sin modificar). | Intacto |
| `01_matematica_gbs/` | Formulación matemática e implementación del propagador GBS en Python (`GBS.py`). | **Implementado** |
| `02_interfaz/` | Generador de `.script` + ejecución vía `MCP-GMAT` + web simple (`index.html`). | **Implementado** |
| `03_gbs_cpp_dll/` | Portado de `GBS.py` → `GBS.hpp` + `GBS_plugin.cpp` → `GBS.dll` para integrarlo como propagador en GMAT. | **Implementado** |
| `04_esfuerzo_computacional/` | Comparativa de esfuerzo computacional (tiempo, pasos, precisión) entre propagadores. | Pendiente |
| `05_paralelizacion_gpu/` | Porkchop Tierra–Júpiter en GPU (Lambert + GBS con CuPy y kernel CUDA propio) y validación/refinado en GMAT con varias sesiones MCP-GMAT en paralelo. | **Implementado** |

## Inicio rápido

Consulta [02_interfaz/README.md](02_interfaz/README.md) para lanzar una simulación desde consola o abrir la web simple.
