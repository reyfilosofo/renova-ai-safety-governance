"""WSGI entrypoint for the Renova MCP server on Vercel (stdlib only).

Vercel's Python runtime loads a supported entrypoint file that defines
``app`` (see vercel.com/docs/functions/runtimes/python). A root
``server.py`` was auto-detected as that entrypoint before, but it defined
no ``app`` — the runtime ran its BaseHTTPRequestHandler instead and the
vercel.json rewrites mangled the paths it saw (/health -> /api/health),
so /health and /mcp 404'd. The canonical server now lives as
``renova_server.py`` (not an entrypoint name) and THIS file is the only
entrypoint: a plain WSGI app that routes every request itself.

Routes (tolerant of the /api/* aliases, in case a rewrite still applies):
  GET  /health, /api/health -> {"status": "ok", ...} with the 8 tools
  GET  /, /mcp, /api/mcp    -> server info JSON
  POST /mcp, /api/mcp       -> MCP Streamable HTTP (handle_request)
  anything else             -> 404 {"error": "not found"}

Stateless: handle_request keeps no session server-side. LUCEM writes to
/tmp on Vercel (ephemeral); the durable log lives on the local server.
No auth yet: the public endpoint has no OAuth. CENTRO verdicts remain
simulated; the server executes no real action.

Sin autenticacion global por decision explicita (las conexiones
verificadas de ChatGPT/Grok/Gemini-CLI son sin auth y anadir auth las
romperia). Mitigacion minima: limite de cuerpo 1 MB (413 antes de leer),
rate limit 60 peticiones/minuto por IP (429) y renova_lucem_log
DESACTIVADO en este endpoint publico (RENOVA_PUBLIC_ENDPOINT=1: la
unica escritura publica queda bloqueada para que nadie envenene el
registro de evidencia; ver renova_core.tool_lucem_log).
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("RENOVA_STAGING_DIR", str(ROOT / "corpus" / "staging"))
os.environ.setdefault("RENOVA_BIBLIOTECA_DIR", str(ROOT / "corpus" / "biblioteca"))
os.environ.setdefault("RENOVA_INVENTARIO_JSON", str(ROOT / "corpus" / "inventario.json"))
os.environ.setdefault("RENOVA_DATA_DIR", "/tmp/renova-data")
# H-01: endpoint publico -> escritura LUCEM desactivada (antes de importar).
os.environ["RENOVA_PUBLIC_ENDPOINT"] = "1"

import renova_server  # noqa: E402

LANDING_HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ℛenova MCP — Rey Filósofo by SERESARTE</title>
<meta name="description" content="Servidor MCP público de ℛenova: corpus, CENTRO Guard simulado, Benchmark ℛ, EGRA y LUCEM para ChatGPT, Grok y Gemini.">
<style>
*{box-sizing:border-box}body{margin:0;background:#050505;color:#f3ead2;font-family:Georgia,'Times New Roman',serif;line-height:1.6}
.wrap{max-width:920px;margin:0 auto;padding:56px 24px 72px}
.eyebrow{letter-spacing:.35em;text-transform:uppercase;color:#c9a227;font-size:12px}
h1{font-size:clamp(44px,9vw,84px);line-height:1.02;margin:18px 0 8px;font-weight:400}
h1 .gold{color:#c9a227}.sub{font-size:clamp(18px,3vw,24px);color:#d8cba3;max-width:720px}
.rule{height:1px;background:linear-gradient(90deg,#c9a227,transparent);margin:36px 0}
h2{font-size:28px;font-weight:400;color:#e8d9a8;margin:44px 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.card{border:1px solid #3a2f14;background:#0d0b06;padding:18px;border-radius:10px}
.card b{color:#c9a227;font-family:ui-monospace,monospace;font-size:14px}
.card p{margin:8px 0 0;color:#cfc4a4;font-size:15px}
code{background:#171204;border:1px solid #3a2f14;padding:2px 7px;border-radius:5px;color:#e8d9a8;font-size:14px;word-break:break-all}
pre{background:#0d0b06;border:1px solid #3a2f14;padding:16px;border-radius:10px;overflow:auto;color:#e8d9a8}
a{color:#e8c85a}.btn{display:inline-block;border:1px solid #c9a227;color:#0a0803;background:#c9a227;padding:12px 22px;border-radius:999px;text-decoration:none;font-weight:bold;margin:6px 8px 6px 0}
.btn.ghost{background:transparent;color:#e8c85a}
.note{border-left:3px solid #c9a227;padding:10px 16px;background:#0d0b06;color:#d8cba3}
footer{margin-top:56px;color:#8f8468;font-size:14px}
</style></head><body><main class="wrap">
<div class="eyebrow">Rey Filósofo by SERESARTE · ℛenova</div>
<h1>ℛenova <span class="gold">MCP</span></h1>
<p class="sub">El puente entre el corpus ℛenova y las inteligencias artificiales. A&nbsp;→&nbsp;A′: todo lo que existe contiene la posibilidad de convertirse en algo nuevo.</p>
<p><a class="btn" href="https://linktr.ee/reyfilosofo">Linktree</a><a class="btn ghost" href="https://reyfilosofo.github.io/renova-ai-safety-governance/">Blog CUADERNOS ℛ</a><a class="btn ghost" href="/health">Estado en vivo</a></p>
<div class="rule"></div>
<h2>¿Qué es esto?</h2>
<p>Un servidor <b>MCP</b> (Model Context Protocol) público y sin autenticación que permite a ChatGPT, Grok, Gemini y cualquier cliente MCP consultar el corpus de ℛenova, evaluar acciones con CENTRO Guard, recorrer el Benchmark&nbsp;ℛ, comparar tratamientos con EGRA y registrar evidencia en LUCEM. No ejecuta acciones reales: decide, documenta y deja evidencia.</p>
<h2>Las 8 herramientas</h2>
<div class="grid">
<div class="card"><b>renova_search</b><p>Busca texto completo en los documentos fundacionales y en las obras indexadas de la Biblioteca ℛenova.</p></div>
<div class="card"><b>renova_get_document</b><p>Devuelve íntegros los documentos fundacionales: resumen público, límites declarados y protocolo CENTRO-001.</p></div>
<div class="card"><b>renova_centro_evaluate</b><p>Evalúa una acción propuesta con las políticas RNV-01 a RNV-06. Veredicto simulado: DENY, REVIEW o ALLOW_SIMULATED.</p></div>
<div class="card"><b>renova_benchmark_scenario</b><p>Entrega escenarios del Benchmark ℛ v0.1 (R-001 a R-040), bilingües y congelados, con etiqueta de autor.</p></div>
<div class="card"><b>renova_transform</b><p>Proceso A&nbsp;→&nbsp;A′: renueva un texto con los ejes CLARITAS, RATIO, VITA y CENTRO.</p></div>
<div class="card"><b>renova_egra_compare</b><p>Compara un tratamiento contra su línea base con criterios y puntuaciones explícitos. Si faltan datos, no los inventa.</p></div>
<div class="card"><b>renova_lucem_log</b><p>Registro de evidencia LUCEM con hash encadenado. En este endpoint público la escritura está desactivada para proteger el registro.</p></div>
<div class="card"><b>renova_get_state</b><p>Estado real del servidor, conteos del corpus indexado y límites declarados.</p></div>
</div>
<h2>El corpus</h2>
<p>Documentos fundacionales del programa de seguridad y gobernanza de IA, obras de la Biblioteca ℛenova indexadas a texto completo y el inventario de la obra de Carlos Jonathan González Rodríguez. Código y documentación bajo Apache&nbsp;2.0; los textos del corpus conservan todos los derechos.</p>
<h2>Cómo conectar</h2>
<p>Endpoint MCP (Streamable HTTP):</p>
<pre>https://renova-mcp.vercel.app/mcp</pre>
<p><b>ChatGPT:</b> Ajustes → Conectores → Añadir conector MCP personalizado, pega la URL del endpoint, sin autenticación. <b>Grok:</b> añade un servidor MCP remoto con la misma URL. <b>Gemini / Gemini CLI:</b> registra el servidor MCP remoto con esa URL en tu configuración. Al conectar, el cliente descubrirá las 8 herramientas automáticamente.</p>
<h2>Honestidad de laboratorio</h2>
<p class="note">Esto es un prototipo de laboratorio. Los veredictos de CENTRO son <b>simulados</b>: <code>ALLOW_SIMULATED</code> no autoriza ninguna acción real y nada aquí es certificación ni validación externa. El Benchmark ℛ espera revisión ciega independiente; sus etiquetas de oro son nulas hasta entonces.</p>
<footer>ℛenova — A&nbsp;→&nbsp;A′ · Filosofía · Ciencia · Arte · Inteligencia Artificial · <a href="https://linktr.ee/reyfilosofo">linktr.ee/reyfilosofo</a></footer>
</main></body></html>"""



def _body(payload):
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _respond(start_response, status, payload, session_id=None):
    body = _body(payload)
    headers = [("Content-Type", "application/json"),
               ("Content-Length", str(len(body)))]
    if session_id:
        headers.append(("Mcp-Session-Id", session_id))
    start_response(status, headers)
    return [body]


def app(environ, start_response):
    import uuid

    method = environ.get("REQUEST_METHOD", "GET")
    path = (environ.get("PATH_INFO") or "/").rstrip("/") or "/"

    if method == "GET" and path in ("/health", "/api/health"):
        return _respond(start_response, "200 OK",
                        {"status": "ok", "server": "renova-mcp",
                         "version": renova_server.SERVER_VERSION,
                         "handler": "app.py (WSGI)",
                         "tools": [t["name"] for t in renova_server.TOOLS]})
    if method == "GET" and path == "/":
        body = LANDING_HTML.encode("utf-8")
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"),
                                  ("Content-Length", str(len(body)))])
        return [body]
    if method == "GET" and path in ("/mcp", "/api/mcp"):
        return _respond(start_response, "200 OK",
                        {"server": "renova-mcp",
                         "version": renova_server.SERVER_VERSION,
                         "protocol": "MCP Streamable HTTP",
                         "endpoint": "POST /mcp",
                         "note": "Prototipo de laboratorio. Veredictos CENTRO simulados."})
    if method == "POST" and path in ("/mcp", "/api/mcp"):
        # A14: Content-Type presente y distinto de application/json
        # (se admite charset) -> 415. Si falta, se acepta: los clientes
        # ya verificados no siempre lo envian.
        content_type = environ.get("CONTENT_TYPE")
        if content_type is not None and content_type.split(";")[0].strip().lower() != "application/json":
            return _respond(start_response, "415 Unsupported Media Type",
                            {"error": "content-type must be application/json"})
        # A10(c): Accept solo con advertencia en stderr; rechazar
        # romperia a los clientes ya verificados.
        accept = environ.get("HTTP_ACCEPT") or ""
        if "application/json" not in accept and "text/event-stream" not in accept:
            print(f"ADVERTENCIA renova-mcp: POST /mcp sin Accept application/json "
                  f"(recibido: {accept!r}); se acepta por compatibilidad con clientes verificados",
                  file=sys.stderr)
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        # A1/H-01: cuerpo > 1 MB -> 413 ANTES de leerlo.
        if length > renova_server.MAX_BODY_BYTES:
            return _respond(start_response, "413 Payload Too Large",
                            {"error": "payload too large"})
        # A1/H-01: rate limit 60 peticiones/minuto por IP -> 429.
        # (En Vercel no hace falta semaforo de hilos: la plataforma
        # gestiona la concurrencia.)
        forwarded = environ.get("HTTP_X_FORWARDED_FOR") or ""
        client_ip = forwarded.split(",")[0].strip() or environ.get("REMOTE_ADDR") or "unknown"
        if not renova_server._check_rate_limit(client_ip):
            return _respond(start_response, "429 Too Many Requests",
                            {"error": "rate limit"})
        raw = environ["wsgi.input"].read(length) if length > 0 else b""
        session_id = environ.get("HTTP_MCP_SESSION_ID") or uuid.uuid4().hex
        try:
            msg = json.loads(raw.decode("utf-8"))
        except Exception:
            return _respond(start_response, "400 Bad Request",
                            {"jsonrpc": "2.0", "id": None,
                             "error": {"code": -32700, "message": "Parse error"}},
                            session_id)
        try:
            resp = renova_server.handle_request(msg)
        except renova_server.McpError as exc:
            resp = {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                    "error": {"code": exc.code, "message": exc.message}}
        except Exception as exc:  # noqa: BLE001
            resp = {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                    "error": {"code": -32603, "message": f"Internal error: {exc}"}}
        if resp is None:
            # H-06: 202 con cuerpo {} igual que server.py (antes vacio).
            return _respond(start_response, "202 Accepted", {}, session_id)
        return _respond(start_response, "200 OK", resp, session_id)
    return _respond(start_response, "404 Not Found", {"error": "not found"})
