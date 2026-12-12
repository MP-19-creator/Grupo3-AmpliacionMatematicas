# 02 — Conexión con MCP-GMAT y web simple

Módulo mínimo que genera archivos `.script` de GMAT, los valida y ejecuta reutilizando el servidor **`../MCP-GMAT/`** y ofrece una interfaz web simple en HTML/CSS/JS puro.

## Archivos

- `gmat_client.py` — Genera el `.script`, lo valida y ejecuta usando `gmat_mcp.core.Manager` (de `../MCP-GMAT/`) y lee el `ReportFile`.
- `web_app.py` — Servidor HTTP mínimo (solo librería estándar) que sirve `index.html` y `POST /api/simulate`.
- `index.html` — Formulario simple para configurar la órbita y lanzar simulaciones.

## Requisitos previos (solo la primera vez)

Si aún no has configurado `MCP-GMAT` en tu ordenador:

```powershell
pip install -e pei2completo/MCP-GMAT
python -m gmat_mcp.cli init --root "C:\ruta\a\GMAT"
python -m gmat_mcp.cli doctor
```

## Cómo arrancarlo y probarlo

### 1. Prueba directa por consola
```powershell
python pei2completo/02_interfaz/gmat_client.py
```

### 2. Interfaz web simple
```powershell
python pei2completo/02_interfaz/web_app.py
```
Abre `http://127.0.0.1:8000` en el navegador y pulsa **"Crear y ejecutar simulación"**.

### 3. Servidor MCP (desde `MCP-GMAT`)
Para conectarlo con un cliente MCP (Antigravity, Claude, etc.):
```powershell
python -m gmat_mcp.cli serve
```
