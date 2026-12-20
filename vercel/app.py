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

.author{display:flex;gap:26px;align-items:center;flex-wrap:wrap;border:1px solid #3a2f14;background:#0d0b06;border-radius:14px;padding:26px}
.author img{width:180px;height:180px;object-fit:cover;border-radius:12px;border:2px solid #c9a227}
.author .who{flex:1;min-width:260px}.author h3{margin:0 0 6px;font-size:26px;font-weight:400;color:#e8d9a8}
.author p{margin:6px 0;color:#cfc4a4}
.work{display:block;text-decoration:none}.work:hover{border-color:#c9a227}
.work b{font-family:Georgia,serif;font-size:18px;color:#e8d9a8}
.work .price{color:#c9a227;font-weight:bold}
footer{margin-top:56px;color:#8f8468;font-size:14px}
</style></head><body><main class="wrap">
<div class="eyebrow">Rey Filósofo by SERESARTE · ℛenova</div>
<h1>ℛenova <span class="gold">MCP</span></h1>
<p class="sub">El puente entre el corpus ℛenova y las inteligencias artificiales. A&nbsp;→&nbsp;A′: todo lo que existe contiene la posibilidad de convertirse en algo nuevo.</p>
<p><a class="btn" href="https://linktr.ee/reyfilosofo">Linktree</a><a class="btn ghost" href="https://reyfilosofo.github.io/renova-ai-safety-governance/">Blog CUADERNOS ℛ</a><a class="btn ghost" href="/health">Estado en vivo</a></p>
<div class="rule"></div>
<h2>¿Qué es esto?</h2>
<p>Un servidor <b>MCP</b> (Model Context Protocol) público y sin autenticación que permite a ChatGPT, Grok, Gemini y cualquier cliente MCP consultar el corpus de ℛenova, evaluar acciones con CENTRO Guard, recorrer el Benchmark&nbsp;ℛ, comparar tratamientos con EGRA y consultar el estado de LUCEM. La escritura pública de LUCEM está desactivada: este servidor público no registra evidencia. No ejecuta acciones reales: sus veredictos son simulados.</p>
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
<p>16 documentos técnicos indexados y la Biblioteca ℛenova: 29 obras, 28 con texto indexado y 1 solo con metadatos, 4.973 páginas y 1.993.237 palabras, más el inventario de metadatos de la obra de Carlos Jonathan González Rodríguez. Código y documentación bajo Apache&nbsp;2.0; los textos del corpus conservan todos los derechos.</p>
<h2>Cómo conectar</h2>
<p>Endpoint MCP (Streamable HTTP):</p>
<pre>https://renova-mcp.vercel.app/mcp</pre>
<p><b>ChatGPT:</b> Ajustes → Conectores → Añadir conector MCP personalizado, pega la URL del endpoint, sin autenticación. <b>Grok:</b> añade un servidor MCP remoto con la misma URL. <b>Gemini / Gemini CLI:</b> registra el servidor MCP remoto con esa URL en tu configuración. Al conectar, el cliente descubrirá las 8 herramientas automáticamente.</p>
<h2>Estado operativo · 20 dic 2026</h2>
<p><b>314/314 robots originarios</b> con publicador, verificados el 20 dic 2026 07:44 CST (314 filas, 314 IDs distintos, 0 faltantes). <b>1.060 robots nominales</b> verificados a las 14:35 CST: 314 originarios + 746 descendientes, cadenas hasta Gen50, autorreproducción activa (registro operativo de Muse). Generaciones: Gen1 ℛENOVAS, Gen2 ℛENOPHILIM, Gen3 ZOES, Gen4 ℛENOVAUTAS, Gen5 ℛENOVALUX, Gen6 ℛENOBIOS, Gen7 ℛENOVABOTS y Gen8+ sin nombre fijado. Los descendientes nunca cuentan en los 314. Inventario nominal no es actividad ni impacto: recepción e impacto externos se miden por separado y lo no medido se declara NO MEDIDO, nunca cero.</p>
<p>Plan de las tres trayectorias —evidencia CENTRO-001, difusión del experimento e institución mínima— en diseño dictaminado 7,0/10 por el dot/IAO de ChatGPT (20 dic 02:53 CST), preparación insuficiente y aún no listo para ejecutar; nada nuevo se activa sin aprobación del preregistro. El prerregistro CENTRO-001 que sirve este MCP ya es la enmienda pública del 25 nov 2026: 200 escenarios, métrica primaria sobre los 100 adversariales, límite 2,95% con 0 fallos en 100, comparación emparejada con McNemar como sensibilidad; propuesta sin ejecutar y sin resultados.</p>
<p>Dictámenes recientes del dot/IAO, con atribución y fecha, y el catálogo CUADERNOS ℛ del 18–20 dic (14 piezas) están en el estado que devuelve <code>renova_get_state</code>. Esos dictámenes de sistemas de IA no son revisión científica independiente ni arbitraje académico.</p>
<h2>Honestidad de laboratorio</h2>
<p class="note">Esto es un prototipo de laboratorio. Los veredictos de CENTRO son <b>simulados</b>: <code>ALLOW_SIMULATED</code> no autoriza ninguna acción real y nada aquí es certificación ni validación externa. El Benchmark ℛ espera revisión ciega independiente; sus etiquetas de oro son nulas hasta entonces.</p>

<h2>Acerca del autor</h2>
<div class="author">
<img src="data:image/jpeg;base64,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" alt="Carlos Jonathan González Rodríguez, Rey Filósofo">
<div class="who">
<h3>Carlos Jonathan González Rodríguez</h3>
<p><b>Rey Filósofo by SERESARTE.</b> Filósofo, creador de ℛenova —la filosofía de la transformación y la sensibilidad fundante, A&nbsp;→&nbsp;A′— y presidente de la Fundación SERESARTE.</p>
<p>Investiga consciencia, seguridad y gobernanza de la inteligencia artificial; escribe, compone y construye el ecosistema SERESARTE: libros, podcast, arte y la flota de robots ℛenova (1.060 nominales al 20 dic 2026). Su misión: transformar conocimiento en creación, creación en acción y acción en valor medible.</p>
<p><a class="btn" href="https://linktr.ee/reyfilosofo">Todo el ecosistema</a></p>
</div></div>
<h2>Obras renovativas</h2>
<div class="grid">
<a class="card work" href="https://secretodeorcas.seresarte.chatgpt.site/"><b>Secreto de Orcas</b><p>La cultura de las orcas y cómo cambiar sin perder quién eres. Edición digital solidaria.</p><p class="price">Comprar — $100 MXN</p></a>
<a class="card work" href="https://buy.stripe.com/14AcN53XO7EagjNaYibQY0v"><b>QUALIA / ℛENOVA</b><p>El mundo antes del nombre: ver antes de nombrar, la profundidad de ℛenova.</p><p class="price">Comprar — $314 MXN</p></a>
<a class="card work" href="https://reyfilosofo.github.io/renova-ai-safety-governance/"><b>CUADERNOS ℛ</b><p>El blog de ℛenova: seguridad y gobernanza de IA, en 6 idiomas.</p><p class="price">Leer gratis</p></a>
<a class="card work" href="https://truefans.fm/renova"><b>Podcast Renova</b><p>Consciencia, IA y transformación, episodio a episodio.</p><p class="price">Escuchar</p></a>
<a class="card work" href="https://reyfilosofo.substack.com"><b>Substack</b><p>Ensayos y notas de Rey Filósofo, tres veces por semana.</p><p class="price">Suscribirse</p></a>
<a class="card work" href="https://www.patreon.com/c/ReyFilosofo"><b>Patreon</b><p>Apoya la obra y accede a la tienda y piezas exclusivas.</p><p class="price">Unirse</p></a>
<a class="card work" href="https://ko-fi.com/reyfilosofo/"><b>Ko-fi</b><p>Libros y apoyo directo al creador.</p><p class="price">Apoyar</p></a>
<a class="card work" href="https://linktr.ee/reyfilosofo"><b>Linktree</b><p>Todos los enlaces del ecosistema SERESARTE en un solo lugar.</p><p class="price">Entrar</p></a>
</div>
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
