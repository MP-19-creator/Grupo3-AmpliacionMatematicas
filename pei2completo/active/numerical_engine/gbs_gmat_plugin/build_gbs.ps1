# Compila GBS.dll (MSVC x64 Release) y lo deja en <GMAT>\plugins\GBS.dll
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File build_gbs.ps1 -GmatSrc C:\ruta\GMAT-R2026a
#
# -GmatSrc : carpeta del codigo fuente de GMAT R2026a (GMAT-src-R2026a.tar.gz de SourceForge);
#            solo se usan las cabeceras de src\base y src\gmatutil.
# -GmatDir : instalacion de GMAT (por defecto, la del perfil activo en %LOCALAPPDATA%\gmat-mcp\config.toml
#            o, si no existe, la carpeta que contiene este repositorio).
param(
   [Parameter(Mandatory = $true)][string]$GmatSrc,
   [string]$GmatDir = ''
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $GmatDir) {
   $mcpCfg = Join-Path $env:LOCALAPPDATA 'gmat-mcp\config.toml'
   if (Test-Path $mcpCfg) {
      $m = Select-String -Path $mcpCfg -Pattern '^\s*root\s*=\s*"([^"]+)"' | Select-Object -First 1
      if ($m) { $GmatDir = $m.Matches[0].Groups[1].Value -replace '\\\\', '\' }
   }
}
if (-not $GmatDir) { $GmatDir = (Resolve-Path (Join-Path $here '..\..\..\..\..')).Path }

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vsPath  = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { throw 'No se encuentra MSVC (Visual Studio Build Tools con C++).' }
$vcvars = Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'

$build = Join-Path $env:TEMP 'gbs_gmat_build'
New-Item -ItemType Directory -Force $build | Out-Null
$out = Join-Path $GmatDir 'plugins\GBS.dll'

function Invoke-Msvc([string]$cmd) {
   $bat = Join-Path $build 'step.bat'
   Set-Content -Encoding ascii $bat "@echo off`r`ncall `"$vcvars`" >nul`r`n$cmd`r`n"
   cmd /c "`"$bat`""
   if ($LASTEXITCODE -ne 0) { throw "Fallo: $cmd" }
}

# 1) Bibliotecas de importacion (.lib) generadas a partir de las DLL de GMAT
foreach ($name in 'libGmatBase', 'libGmatUtil') {
   $dll  = Join-Path $GmatDir "bin\$name.dll"
   $dump = Join-Path $build "$name.exports.txt"
   $def  = Join-Path $build "$name.def"
   Invoke-Msvc "dumpbin /nologo /exports `"$dll`" > `"$dump`""
   $lines = @("LIBRARY $name", 'EXPORTS')
   $on = $false
   foreach ($l in Get-Content $dump) {
      if ($l -match '^\s+ordinal\s+hint') { $on = $true; continue }
      if ($on -and $l -match '^\s+Summary') { break }
      if ($on -and $l -match '^\s+\d+\s+[0-9A-F]+\s+[0-9A-F]+\s+(\S+)') { $lines += "    $($matches[1])" }
   }
   Set-Content -Encoding ascii $def $lines
   Invoke-Msvc "lib /nologo /def:`"$def`" /machine:x64 /out:`"$build\$name.lib`""
}

# 2) Compilacion del plugin
$dirs = @((Join-Path $GmatSrc 'src\base'), (Join-Path $GmatSrc 'src\gmatutil'))
$inc  = ($dirs + (Get-ChildItem $dirs -Directory -Recurse).FullName) | ForEach-Object { "/I`"$_`"" }
$rsp  = Join-Path $build 'includes.rsp'
Set-Content -Encoding ascii $rsp ($inc -join "`r`n")
$cpp  = Join-Path $here 'GBS_plugin.cpp'
Invoke-Msvc ("cl /nologo /O2 /MD /EHsc /std:c++17 /LD /wd4251 /D_DYNAMICLINK /DWIN32 /D_WINDOWS /DUNICODE /D_UNICODE /DNOMINMAX /DNDEBUG " +
             "/Fo`"$build\\`" /Fe`"$out`" @`"$rsp`" `"$cpp`" " +
             "/link /IMPLIB:`"$build\GBS.lib`" `"$build\libGmatBase.lib`" `"$build\libGmatUtil.lib`"")
Write-Host "OK -> $out"
