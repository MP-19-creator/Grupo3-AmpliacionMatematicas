# 03 — Plugin `GBS.dll` para GMAT R2026a

Implementación mínima del propagador GBS en C++17 para compilar `GBS.dll` y seleccionarlo en GMAT con `Prop.Type = GBS;`.

## Archivos

- `GBS.hpp` — Núcleo matemático puro del profesor (`modified_midpoint`, `richardson_extrapolation`, `gbs_step_adaptive`).
- `GBS_plugin.cpp` — Plugin completo para GMAT (`GBS : public Integrator`, `GBSFactory` y funciones `extern "C"`).

## Compilar `GBS.dll` (MSVC x64 Release)

Con Visual Studio Build Tools (`vcvars64.bat`), cabeceras de GMAT R2026a en `C:\Users\xmari\Downloads\gmat-src-R2026a` y las `.lib` generadas desde `libGmatBase.dll` / `libGmatUtil.dll` en `%TEMP%\gbs_gmat_build`:

```powershell
$inc = (Get-ChildItem C:\Users\xmari\Downloads\gmat-src-R2026a\src\base, C:\Users\xmari\Downloads\gmat-src-R2026a\src\gmatutil -Directory -Recurse).FullName | ForEach-Object { "/I`"$_`"" }
cmd /c "call `"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat`" >nul && cl /nologo /O2 /MD /EHsc /std:c++17 /LD /wd4251 /D_DYNAMICLINK /DWIN32 /D_WINDOWS /DUNICODE /D_UNICODE /DNOMINMAX /DNDEBUG /Fo`"$env:TEMP\gbs_gmat_build\\`" /Fe`"C:\Users\xmari\Downloads\gmat-win-R2026a\plugins\GBS.dll`" $inc pei2completo\03_gbs_cpp_dll\GBS_plugin.cpp /link `"$env:TEMP\gbs_gmat_build\libGmatBase.lib`" `"$env:TEMP\gbs_gmat_build\libGmatUtil.lib`""
```

## Registro en GMAT

Añadir en `C:\Users\xmari\Downloads\gmat-win-R2026a\bin\gmat_startup_file.txt`:

```text
PLUGIN                  = ../plugins/GBS
```
