"""Servidor web mínimo (librería estándar) conectado a MCP-GMAT."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from gmat_client import run_simulation

INDEX_FILE = Path(__file__).resolve().parent / "index.html"


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            html = INDEX_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)

    def do_POST(self) -> None:
        if self.path != "/api/simulate":
            self._send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            result = run_simulation(
                sma=float(data.get("sma", 7191.9388)),
                ecc=float(data.get("ecc", 0.0245)),
                inc=float(data.get("inc", 12.85)),
                raan=float(data.get("raan", 306.61)),
                aop=float(data.get("aop", 314.19)),
                ta=float(data.get("ta", 99.89)),
                propagator=str(data.get("propagator", "RungeKutta89")).strip(),
                duration_sec=float(data.get("duration_sec", 12000.0)),
            )
            self._send_json(result, status=200 if result["ok"] else 500)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self._send_json({"ok": False, "error": f"Parámetros inválidos: {exc}"}, status=400)


if __name__ == "__main__":
    host = "127.0.0.1"
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Web PEI2 (MCP-GMAT) disponible en http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
