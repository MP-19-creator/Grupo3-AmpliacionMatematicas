# 03 — Plugin `GBS.dll` para GMAT R2026a

Implementación mínima del propagador GBS en C++17 para compilar `GBS.dll` y seleccionarlo en GMAT con `Prop.Type = GBS;`.

## Archivos

- `GBS.hpp` — Núcleo matemático puro del profesor (`modified_midpoint`, `richardson_extrapolation`, `gbs_step_adaptive`).
- `GBS_plugin.cpp` — Plugin completo para GMAT (`GBS : public Integrator`, `GBSFactory` y funciones `extern "C"`).

## Control de paso

`GBS_plugin.cpp` adapta el paso igual que los RungeKutta de GMAT: usa `Prop.Accuracy` como error **relativo** (el de `ODEModel::EstimateError`), rechaza y reduce el paso si se supera, y lo aumenta hasta `Prop.MaxStep` si sobra precisión. Los niveles de extrapolación (1..8) se cortan en cuanto converge. Se integra el incremento `U - U0` para que el redondeo del estado (~10⁶ km) no impida llegar a `Accuracy = 1e-12`.

La versión anterior mantenía fijo el `InitialStepSize` (60 s) toda la propagación y siempre agotaba los 8 niveles: la misión Europa (~años) necesitaba millones de pasos y no terminaba.

## Compilar `GBS.dll` (MSVC x64 Release)

Requisitos:

- Visual Studio 2019/2022 (Build Tools, Community, Professional o Enterprise) con la carga de trabajo «Desarrollo para el escritorio con C++». El script localiza `vcvars64.bat` con `vswhere`, sea cual sea la edición.
- Las cabeceras de GMAT R2026a: descomprime `GMAT-src-R2026a.tar.gz` (SourceForge) en cualquier carpeta, `<GMAT_SRC>`. Solo se usan `src\base` y `src\gmatutil`.
- GMAT R2026a instalado en una ruta **sin acentos**, `<GMAT>`, y configurado en MCP-GMAT (`python -m gmat_mcp.cli init --root "<GMAT>"`).

```powershell
powershell -ExecutionPolicy Bypass -File pei2completo\active\numerical_engine\gbs_gmat_plugin\build_gbs.ps1 -GmatSrc "<GMAT_SRC>"
```

El script hace todo: genera `libGmatBase.lib` y `libGmatUtil.lib` a partir de las DLL de `<GMAT>\bin` (`dumpbin` + `lib`), compila `GBS_plugin.cpp` y deja `<GMAT>\plugins\GBS.dll`. `<GMAT>` se toma de `%LOCALAPPDATA%\gmat-mcp\config.toml`; para otra instalación, añade `-GmatDir "<GMAT>"`.

Si no tienes Visual Studio, puedes copiar el `GBS.dll` de un compañero (misma versión de GMAT, R2026a x64) en `<GMAT>\plugins\`.

## Registro en GMAT

Añadir en `<GMAT>\bin\gmat_startup_file.txt`:

```text
PLUGIN                  = ../plugins/GBS
```

Sin estos dos pasos, la interfaz web muestra «GBS (plugin no instalado)» y no deja ejecutar con GBS (sí ver los resultados guardados).
