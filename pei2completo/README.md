# PEI2 — Propagación Orbital con GMAT, MCP-GMAT y GBS

Base limpia y modular para automatizar simulaciones orbitales en **NASA GMAT** reutilizando el servidor **MCP-GMAT**, con una interfaz web simple y estructura preparada para integrar nuestro propagador **GBS** (Gragg-Bulirsch-Stoer) y comparar su esfuerzo computacional.

## Requisitos mínimos

- **Python 3.11+**
- **NASA GMAT** instalado localmente y configurado con `MCP-GMAT` (`python -m gmat_mcp.cli init --root "C:\ruta\a\GMAT"`).

## Estructura de `pei2completo/`

```text
pei2completo/
  ArchivosNecesarios/   MCP-GMAT/            (sin tocar)
  active/
    space_physics/      kepler.py, Europa_Porkchop.script, Mision_Europa_congelada.script
    numerical_engine/   GBS.py, README.md
      gbs_gmat_plugin/  GBS.hpp, GBS_plugin.cpp, build_gbs.ps1, Guia_Visual_GBS_GMAT_v2.pdf, README.md
    gui_orchestrator/   web_app.py, index.html, style.css, app.js,
                        assets/, vendor/, resultados/, README.md
  paralelizacion/       README.md
    GPU/                comun.py, lambert_gpu.py, propagacion_gpu.py, efemerides_gmat.py,
                        gmat_paralelo.py, porkchop.py, README.md, resultados/ (porkchop_*, efemerides_gmat.npz)
    CPU/                gmat_cpu.py, README.md
  esfuerzo_computacional/  comparativa.py, README.md, resultados/
  tests/                README.md, test_gbs.py, test_gpu.py, benchmark_paralelizacion.py,
                        resultados/ (benchmark.png, benchmark_gpu.csv, benchmark_gmat.csv)
```

## Inicio rápido

Consulta [active/gui_orchestrator/README.md](active/gui_orchestrator/README.md) para lanzar una simulación desde consola o abrir la interfaz web.
