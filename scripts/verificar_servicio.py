"""Prueba HTTP inicial del despliegue; no mide accuracy ni sustituye la prueba visual."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request


class SinRedirecciones(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Nunca reenviar la clave de la API a otro destino.
        return None


def verificar(url, key):
    parsed = urllib.parse.urlsplit(url)
    local = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    if parsed.scheme != "https" and not (parsed.scheme == "http" and local):
        raise ValueError("Usa HTTPS, o HTTP únicamente para el servidor local.")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Indica la URL base, sin credenciales, consulta ni fragmento.")
    if len(key) < 32:
        raise ValueError("Define API_KEY con la misma clave de al menos 32 caracteres del servidor.")
    base = url.rstrip("/")
    opener = urllib.request.build_opener(SinRedirecciones())
    results = []

    def call(name, path, expected, *, payload=None, auth=False, sid=None, validate=lambda body: True):
        headers = {"Accept": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + key
        if sid:
            headers["X-Session-ID"] = sid
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(base + path, data=data, headers=headers)
        start = time.perf_counter()
        body, status, error = {}, None, None
        try:
            try:
                response = opener.open(req, timeout=60)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                status = response.code
                body = json.loads(response.read(1_000_000))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            error = "No se obtuvo una respuesta JSON válida en el tiempo permitido."
        passed = status == expected and isinstance(body, dict) and validate(body) and error is None
        result = {"prueba": name, "http_esperado": expected, "http_obtenido": status,
                  "correcto": bool(passed), "latencia_cliente_ms": round((time.perf_counter()-start)*1000, 2)}
        if error:
            result["error"] = error
        results.append(result)
        return body if passed else None

    health = call("Modelos disponibles", "/health", 200,
                  validate=lambda b: b.get("modelos_listos") is True)
    call("Rechazo sin clave", "/state", 401, validate=lambda b: "error" in b)
    if health is not None:
        session = call("Creación de sesión", "/sessions", 201, payload={}, auth=True,
                       validate=lambda b: isinstance(b.get("session_id"), str) and bool(b["session_id"]))
        if session is not None:
            sid = session["session_id"]
            call("Consulta de estado", "/state", 200, auth=True, sid=sid,
                 validate=lambda b: isinstance(b.get("estado"), dict))
            call("Respuesta del chatbot", "/chat", 200, payload={"texto": "ayuda"}, auth=True, sid=sid,
                 validate=lambda b: isinstance(b.get("respuesta"), str) and bool(b["respuesta"]))
            call("Rechazo de mensaje vacío", "/chat", 400, payload={"texto": " "}, auth=True, sid=sid,
                 validate=lambda b: "error" in b)
    return {"fecha_utc": datetime.now(timezone.utc).isoformat(), "url_base": base,
            "alcance": "Disponibilidad, autenticación y conversación básica; no evalúa clasificación visual ni interfaz.",
            "correcto": len(results) == 6 and all(r["correcto"] for r in results), "pruebas": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="URL base local o HTTPS del túnel")
    parser.add_argument("--salida", type=Path, help="Guardar evidencia JSON sin claves ni identificadores de sesión")
    args = parser.parse_args()
    try:
        report = verificar(args.url, os.environ.get("API_KEY", ""))
    except ValueError as exc:
        parser.error(str(exc))
    content = json.dumps(report, ensure_ascii=False, indent=2)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(content + "\n", encoding="utf-8")
    print(content)
    raise SystemExit(0 if report["correcto"] else 1)


if __name__ == "__main__":
    main()
