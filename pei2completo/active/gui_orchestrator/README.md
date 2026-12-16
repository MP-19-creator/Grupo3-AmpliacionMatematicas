# 02 — Interfaz gráfica conectada a MCP-GMAT

Interfaz web (HTML/CSS/JS + three.js) y cliente de **`../../MCP-GMAT/`**, sin dependencias fuera de la librería estándar y de MCP-GMAT.

## Archivos

| Archivo | Qué hace |
| :--- | :--- |
| `web_app.py` | Servidor HTTP y cliente completo de MCP-GMAT (ejecución interactiva y por lotes en `K` sesiones simultáneas, reutilizado por `paralelizacion/`). Genera el `.script` de Customize, ejecuta los scripts de `../space_physics`, lee los `ReportFile` y lanza las simulaciones en segundo plano. |
| `index.html` | Estructura de las dos pantallas: menú principal y simulación. |
| `style.css` | Estilos (modo noche y modo día). |
| `app.js` | Escena 3D, barra superior, gráficas (porkchop, distancia frente al tiempo, traza) y panel de resultados. |
| `assets/` | Logos (MUSE, UPM, IDR), avatares del equipo (`equipo/mii_*.svg`), textura de la Tierra (Natural Earth II), mapa de estrellas (NASA) y fuente B612. |
| `vendor/three.bundle.min.js` | three.js r187 con OrbitControls, Line2 y CSS2DRenderer (funciona sin internet). |
| `resultados/` | Se crea solo: guarda en JSON la última ejecución de cada misión y propagador para mostrarla al instante. Se puede borrar. |

## Cómo arrancarlo

Igual que antes, desde la raíz del repositorio:

```powershell
python pei2completo/active/gui_orchestrator/web_app.py
```

Abre `http://127.0.0.1:8000`. Para otro puerto: `--puerto 8080` (o la variable `PORT`).

Prueba rápida por consola, sin navegador:

```powershell
python pei2completo/active/gui_orchestrator/web_app.py --consola
python pei2completo/active/gui_orchestrator/web_app.py --consola --mision europa --propagador PrinceDormand78
```

## Uso

1. **Menú principal**: elige **Júpiter** o **Customize**.
2. **Barra superior**, común a las dos misiones: menú, reproducir/pausar, volver al inicio, velocidad, vistas (planta, lateral, isométrica), rotación automática, zoom, encuadre, modo día/noche, propagador y **Ejecutar en GMAT**.
3. **Segunda fila**: en Júpiter se elige *Transferencia a Júpiter* u *Observación de Europa*; en Customize, los elementos keplerianos y la duración (Intro también ejecuta).

Ratón en la escena 3D: arrastrar gira, rueda acerca o aleja, botón derecho desplaza. Barra espaciadora: reproducir o pausar.

### Qué se ejecuta

- **Customize**: se genera un `.script` nuevo (el de siempre, con época, latitud, longitud y altitud añadidas al `ReportFile` para la traza).
- **Júpiter**: se ejecuta `active/space_physics/Mision_Europa_congelada.script` **sin modificarlo en disco**. Sobre una copia en memoria solo se cambia:
  - `Type` de los tres propagadores por el elegido en la barra;
  - la ruta de los `ReportFile` a `%TEMP%\pei2_interfaz\...` (GMAT falla con rutas no ASCII; si `%TEMP%` las tiene, usa `C:\Users\Public\pei2_tmp` o `PEI2_TMP`);
  - se añade un `ReportFile` de solo lectura (`PEI2_Vis`) con la posición de la sonda respecto al Sol, la Tierra, Júpiter y Europa para la escena 3D. Si GMAT no lo aceptara, se repite sin él y se dibujan Tierra, Júpiter y Europa con efemérides aproximadas (aparece un aviso).

  Una ejecución alimenta las dos vistas: la transferencia muestra la fase heliocéntrica y la observación de Europa la fase joviana.
- **Porkchop**: se dibuja con `paralelizacion/GPU/resultados/porkchop_gmat_refinar.csv` (misma malla que `Europa_Porkchop.script`; si no está, `porkchop_gpu.csv`). Solo se marca el mínimo.

### Modelo del porkchop

Δv total = v∞ de salida + JOI, con el JOI calculado como la inserción desde la hipérbola de llegada a una elipse de **8 × 150 RJ** (constantes `RP_CAPTURA_RJ` y `RA_CAPTURA_RJ` de `web_app.py`). Con esos valores se reproduce el porkchop de MATLAB de la misión: mínimo de 10,513 km/s con salida el 27/02/2031 y llegada el 21/05/2033.

## Reutilizar las funciones (`tests/`)

```python
import sys; sys.path.insert(0, "pei2completo/active/gui_orchestrator")
from web_app import build_script, parse_report, run_simulation, run_mision_europa

res = run_simulation(propagator="PrinceDormand78", duration_sec=86400)   # misma firma y salida que antes
eu = run_mision_europa(propagador="RungeKutta89")   # t_ejecucion, pasos, error final frente a la v23...
```

## Notas

- El propagador **GBS (plugin DLL)** solo funciona si `GBS.dll` está registrado en `gmat_startup_file.txt` (ver `active/numerical_engine/gbs_gmat_plugin`).
- `Mision_Europa_congelada.script` usa el kernel `../data/planetary_ephem/spk/jup365.bsp` (y `web_app.py` lo resuelve automáticamente desde la raíz de GMAT configurada en `MCP-GMAT`); asegúrate de tener `jup365.bsp` copiado en `<GMAT>\data\planetary_ephem\spk\`.
- Licencias de terceros: three.js (MIT), fuente B612 (SIL OFL, `assets/fonts/OFL-B612.txt`), Natural Earth II (dominio público) y mapa de estrellas de NASA (dominio público).
