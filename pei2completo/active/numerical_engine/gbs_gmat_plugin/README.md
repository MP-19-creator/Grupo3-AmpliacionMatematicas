# 03 — Plugin `GBS.dll` para GMAT R2026a

Implementación mínima del propagador GBS en C++17 para compilar `GBS.dll` y seleccionarlo en GMAT con `Prop.Type = GBS;`.

## Archivos

- `GBS.hpp` — Núcleo matemático puro del profesor (`modified_midpoint`, `richardson_extrapolation`, `gbs_step_adaptive`).
- `GBS_plugin.cpp` — Plugin completo para GMAT (`GBS : public Integrator`, `GBSFactory` y funciones `extern "C"`).

## Control de paso

`GBS_plugin.cpp` adapta el paso igual que los RungeKutta de GMAT: usa `Prop.Accuracy` como error **relativo** (el de `ODEModel::EstimateError`), rechaza y reduce el paso si se supera, y lo aumenta hasta `Prop.MaxStep` si sobra precisión. Los niveles de extrapolación (1..8) se cortan en cuanto converge. Se integra el incremento `U - U0` para que el redondeo del estado (~10⁶ km) no impida llegar a `Accuracy = 1e-12`.

La versión anterior mantenía fijo el `InitialStepSize` (60 s) toda la propagación y siempre agotaba los 8 niveles: la misión Europa (~años) necesitaba millones de pasos y no terminaba.

## Compilar `GBS.dll` (MSVC x64 Release)

Forma rápida (requiere Visual Studio Build Tools con C++ y las cabeceras de `GMAT-src-R2026a.tar.gz`); deja el resultado en `<GMAT>\plugins\GBS.dll` detectando automáticamente `<GMAT>` desde `%LOCALAPPDATA%\gmat-mcp\config.toml` (o pasando `-GmatDir`):

```powershell
powershell -ExecutionPolicy Bypass -File pei2completo\active\numerical_engine\gbs_gmat_plugin\build_gbs.ps1 -GmatSrc C:\Users\xmari\Downloads\gmat-src-R2026a
```

Forma manual:

Con Visual Studio Build Tools (`vcvars64.bat`), cabeceras de GMAT R2026a en `C:\Users\xmari\Downloads\gmat-src-R2026a` y las `.lib` generadas desde `libGmatBase.dll` / `libGmatUtil.dll` en `%TEMP%\gbs_gmat_build`:

```powershell
$inc = (Get-ChildItem C:\Users\xmari\Downloads\gmat-src-R2026a\src\base, C:\Users\xmari\Downloads\gmat-src-R2026a\src\gmatutil -Directory -Recurse).FullName | ForEach-Object { "/I`"$_`"" }
cmd /c "call `"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat`" >nul && cl /nologo /O2 /MD /EHsc /std:c++17 /LD /wd4251 /D_DYNAMICLINK /DWIN32 /D_WINDOWS /DUNICODE /D_UNICODE /DNOMINMAX /DNDEBUG /Fo`"$env:TEMP\gbs_gmat_build\\`" /Fe`"C:\Users\xmari\Downloads\gmat-win-R2026a\plugins\GBS.dll`" $inc pei2completo\active\numerical_engine\gbs_gmat_plugin\GBS_plugin.cpp /link `"$env:TEMP\gbs_gmat_build\libGmatBase.lib`" `"$env:TEMP\gbs_gmat_build\libGmatUtil.lib`""
```

## Registro en GMAT

Añadir en `C:\Users\xmari\Downloads\gmat-win-R2026a\bin\gmat_startup_file.txt`:

```text
PLUGIN                  = ../plugins/GBS
```
