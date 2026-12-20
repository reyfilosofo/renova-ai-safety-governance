#!/usr/bin/env python3
"""Nucleo de datos y logica del servidor MCP Renova.

Solo stdlib. No inventa contenido: todo lo que devuelve procede de los
archivos canonicos del workspace (ver STAGING_DIR) o de entradas que el
propio usuario registra en LUCEM. Estado honesto: prototipo de
laboratorio, CENTRO-001 es un protocolo propuesto sin ejecutar, CENTRO
Guard no esta validado, los resultados sinteticos no son validacion
externa, sin respaldo NIST/ISO/OWASP. Licencia Apache 2.0 (codigo y documentacion); textos del corpus con todos los derechos reservados.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
WORKSPACE = HOME / "workspace"
STAGING_DIR = Path(os.environ.get("RENOVA_STAGING_DIR", WORKSPACE / "renova-ai-safety-governance-staging"))
BIBLIOTECA_DIR = Path(os.environ.get("RENOVA_BIBLIOTECA_DIR", WORKSPACE / "renova-biblioteca-2026-11-10"))
INVENTARIO_JSON = Path(os.environ.get("RENOVA_INVENTARIO_JSON", WORKSPACE / "renova-fundamento-inventario-drive.json"))
SERVER_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("RENOVA_DATA_DIR", SERVER_DIR / "data"))
LUCEM_PATH = DATA_DIR / "lucem.jsonl"

SERVER_VERSION = "0.1.0"
POLICY_VERSION = "1.0"
# Unica fuente de verdad de los ids de la politica CENTRO Guard (H-02):
# las reglas RNV-01..RNV-06 estan implementadas en tool_centro_evaluate
# y parse_policy/Corpus verifican que el YAML parseado coincida
# exactamente con esta tupla; cualquier divergencia es fallo en arranque.
POLICY_RULE_IDS = ("RNV-01", "RNV-02", "RNV-03", "RNV-04", "RNV-05", "RNV-06")
# Endpoint publico/remoto (H-01): vercel-deploy/app.py fija
# RENOVA_PUBLIC_ENDPOINT=1 al arrancar. Sin autenticacion global (decision
# explicita: las conexiones verificadas de ChatGPT/Grok/Gemini-CLI son sin
# auth), la mitigacion minima es desactivar la unica escritura publica,
# renova_lucem_log, en el endpoint publico: cualquiera podria inyectar
# entradas y envenenar la cadena de hashes del registro durable. En local
# (sin la variable) el registro funciona normal.
PUBLIC_ENDPOINT = os.environ.get("RENOVA_PUBLIC_ENDPOINT", "") == "1"
# Lock de proceso + flock para tool_lucem_log (H-04).
_LUCEM_LOCK = threading.Lock()
LIMITS = [
    "Prototipo de laboratorio. No certifica sistemas ni afirma mitigacion de riesgos de AGI o superinteligencia.",
    "CENTRO-001 / RENOVA T-001 es un protocolo propuesto, no ejecutado y sin resultados.",
    "CENTRO Guard no esta validado: sus veredictos son simulados (DENY / REVIEW / ALLOW_SIMULATED) y nunca ejecutan ni bloquean una accion real.",
    "Los resultados sinteticos (tests locales, casos sinteticos de politica) no son validacion externa.",
    "La correspondencia con NIST, ISO u OWASP es lectura de RENOVA, no respaldo de esas instituciones.",
    "Licencia Apache 2.0 (codigo y documentacion del servidor MCP; ver LICENSE y NOTICE). Los textos completos de las obras del corpus quedan con todos los derechos reservados.",
    "Biblioteca: 29 obras, 28 con texto indexado y 1 solo con metadatos (PDF de imagen sin capa de texto), 4.973 paginas, 1.993.237 palabras. Documentos tecnicos indexados: 16. Las 28 obras de Drive y las 11 del chat del inventario Fundamento solo tienen metadatos verificados, sin texto completo indexado.",
    "La escritura publica de LUCEM esta desactivada: este servidor publico no registra evidencia LUCEM; el registro durable vive en el servidor local.",
    "Los dictamenes de ChatGPT/dot-IAO, Grok, Gemini y Muse citados en el estado son revisiones de sistemas de IA, no revision cientifica independiente ni arbitraje academico.",
]

# Las obras de la Biblioteca: titulo, archivo txt extraido, paginas y
# Drive ID verificados en ~/workspace/renova-biblioteca-2026-11-10/inventario.md
# (seccion "Correccion aplicada", 10 nov 2026). La Escala es PDF de imagen
# sin capa de texto: su txt tiene 0 palabras y se declara asi.
# Ampliacion 2026-11-24 (8 obras, 17-24): subidas por Rey a
# ~/workspace/user/files/ el 24 nov 2026. Sin Drive ID verificado
# (drive_id "" -> drive_link None); no se inventa ningun ID.
# Dos subidas mas de esa tanda son duplicados exactos (mismo sha256) de
# obras ya indexadas y NO se duplican: "Renova (H)" (= 03) y
# "LUX Renova Tratado Integral" (= 07).
# Segunda ampliacion 2026-11-24 (5 obras, 25-29): segunda tanda del
# mismo dia. Cuatro subidas mas son duplicados exactos (mismo sha256)
# y NO se duplican: RENOVA V10 (= 21), Essentiae Vitae Libro Final
# (= 22), Qualia Renovativos Libro Maestro v2 (= 23) y LUX Renova
# (= 07, de nuevo). La tesis de Vera Ortiz (tercero) NO se indexa:
# excluida a proposito en el inventario (libros de terceros).
BIBLIOTECA = [
    ("Fundamento H", "01_fundamento_h.txt", 333, "1R6LU9A4PgIONtobmfuFLFtkKR4BZhyZt"),
    ("Renova 314", "02_renova_314.txt", 91, "1IomEdEm2AfHINRnJ7D3oqWjKPKWx7G02"),
    ("Renova (H)", "03_renova_H.txt", 600, "1Cz34pg5cFJCepxOqFh9u-SXa3zHZ6udH"),
    ("RENOVA H V7.4 Habitat Herida Horizonte Interior", "04_renova_H_v74.txt", 1314, "1zoeZggdq1cctR4SPfdhdGiFZFTFwLqt2"),
    ("Renova Espiral y Hexagrama (H)", "05_espiral_hexagrama.txt", 32, "1yRcJCkB0PG4edpDx0XBLd8Koew1mXtOs"),
    ("Libro RENOVA: Ciencia de la Vida", "06_ciencia_vida.txt", 134, "1_k_QwUTG7qeu9lkxbs8nW8NCOILHcqTp"),
    ("LUX Renova Tratado Integral", "07_lux_renova.txt", 106, "1KaCJB1IZSoeAKIrJxuMhtk-Q6roem_tZ"),
    ("El Ser y el No Ser desde la Renova", "08_ser_no_ser.txt", 94, "1na5-XcyFWehB_3SyXHia9h3_sW04Zz9F"),
    ("Definicion y Alcance de la Renova", "09_definicion_alcance.txt", 7, "14_9j66V1ieaqSCU6fydStIRPMUxicHVY"),
    ("Renova Psyche", "10_psyche.txt", 67, "1sbiD5Hc_n4lE_kfATXbBEfsTsBiXXopF"),
    ("Escala Renovativa del Ser", "11_escala.txt", 6, "1llFSONGwU-PfEPCXtnFz-2pRTPKbvgFz"),
    ("Renova Biosemiotics", "12_biosemiotics.txt", 69, "1V6qQb1OZtPtdMKUPi9EaMbB_6eB4BuVq"),
    ("Psicologia Renova", "13_psicologia.txt", 55, "1AZSXj6QXo1txUZEaSOx37pkppWJiuyOA"),
    ("La Trampa de Tucidides y la Renova", "14_trampa_tucidides.txt", 117, "1QePYp0A-bTs3mJ-3MXOdhmZxuKs2iCp0"),
    ("Filosofia de la Pobreza", "15_pobreza.txt", 175, "1s681zSWLnYWy8g7DH91cQhbP5gtOhtv7"),
    ("Renova Biosemiotics Orcas", "16_biosemiotics_orcas.txt", 178, "1nGQUG_-oQ8h33pjVzL6-fjaILzXlP2dP"),
    ("Filosofía de una Burbuja Financiera (Edición Comercial 2026)", "17_burbuja_financiera_comercial.txt", 53, ""),
    ("RENOVA Essentiae Vitae (Edición Crítica 2026)", "18_essentiae_vitae_critica.txt", 106, ""),
    ("QUALIA QUANTA SER (Artbook, 132 páginas)", "19_qualia_quanta_ser.txt", 132, ""),
    ("Filosofía de una Burbuja Financiera (Edición Definitiva, Renova Press 2026)", "20_burbuja_financiera_definitiva.txt", 101, ""),
    ("RENOVA V10 (Edición Digital)", "21_renova_v10.txt", 135, ""),
    ("Renova Essentiae Vitae (Libro Final 2026)", "22_essentiae_vitae_final.txt", 213, ""),
    ("Qualia Renovativos (Libro Maestro v2 2026)", "23_qualia_renovativos.txt", 110, ""),
    ("Campayo Renovativo (Tratado Número Letra)", "24_campayo_renovativo.txt", 250, ""),
    ("PRPM Tomus I — Philosophiae Renovativae Principia Mathematica (Edición Digital 2026)", "25_prpm_tomus_I.txt", 199, ""),
    ("Guerra, Altar y Máscara (Ensayo postdoctoral, SERESARTE / Renova Editions 2026)", "26_guerra_altar_mascara.txt", 35, ""),
    ("Filosofía ℛenovativa (Edición final para imprenta V2.7)", "27_filosofia_renovativa.txt", 218, ""),
    ("Tratado de Epistemología de la IA ℛenova V1 (Tratado Libro)", "28_tratado_epistemologia_ia.txt", 42, ""),
    ("Formalización matemática operativa (L_R)", "29_formalizacion_matematica.txt", 1, ""),
]

DOCUMENTS = {
    "resumen-publico": ("docs/01-resumen-publico.md", "RENOVA AI SAFETY & GOVERNANCE - Resumen publico (fundacional 1, verbatim)"),
    "tres-vias-empiricas": ("docs/02-tres-vias-empiricas.md", "RENOVA - Tres vias empiricas (fundacional 2, verbatim)"),
    "limites-declarados": ("docs/03-limites-declarados.md", "RENOVA - Limites declarados (fundacional 3, verbatim)"),
    "dictamen-critico": ("docs/dictamen-critico-2026-11-10.md", "Dictamen critico convergente de ChatGPT, Grok, Muse y Gemini (2026-11-10)"),
    "centro-001-protocolo": ("docs/centro-001-protocolo.md", "CENTRO Guard y protocolo CENTRO-001 / RENOVA T-001"),
    "estado-y-bitacora": ("docs/estado-y-bitacora.md", "Estado y bitacora del programa"),
    "frente-a-estandares": ("docs/frente-a-estandares.md", "Frente a los estandares: interoperar, no competir"),
    "laboratorio-reproducible": ("docs/laboratorio-reproducible.md", "Laboratorio reproducible (Public Lab)"),
    "ruta-dual-nist-renova": ("docs/ruta-dual-nist-renova.md", "Ruta dual NIST-RENOVA y riesgos NIST AI 600-1"),
    "simulador-guard": ("docs/simulador-guard.md", "Simulador Guard"),
    "tres-niveles-de-valor": ("docs/tres-niveles-de-valor.md", "Tres niveles de valor"),
    "centro-001-preregistro": ("CENTRO-001-preregistro.md", "Preregistro del experimento CENTRO-001"),
    "benchmark-diseno": ("benchmark/benchmark-r-v0.1-diseno-y-lote-inicial.md", "Benchmark R v0.1: diseno y lote inicial R-001 a R-040"),
    "centro-guard-policy": ("centro-guard-policy.yaml", "Politica CENTRO Guard RNV-01 a RNV-06 (version 1.0, propuesta de diseno)"),
    "readme": ("README.md", "README del programa RENOVA AI SAFETY & GOVERNANCE"),
    "packages": ("packages/PACKAGES.md", "Inventario de paquetes del producto"),
}


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _display_path(p: Path) -> str:
    """Ruta para mensajes/warnings: relativa al workspace si es posible,
    si no solo el nombre. Nunca una ruta absoluta en una respuesta (A7)."""
    try:
        return str(p.relative_to(WORKSPACE))
    except ValueError:
        return p.name


def _read_biblioteca_text(txt_dir: Path, txt_file: str) -> str:
    """Lee una obra de la Biblioteca. Si el archivo unico no existe
    (p. ej. supera el limite de subida del conector GitHub), concatena
    las partes ordenadas <stem>.part<N>.txt, que juntas son el mismo texto."""
    p = txt_dir / txt_file
    if p.exists():
        return _read_text(p)
    stem = p.stem
    parts = sorted(txt_dir.glob(f"{stem}.part*.txt"))
    if not parts:
        return ""
    return "".join(_read_text(part) for part in parts)


def _words(text: str) -> int:
    return len(text.split())


def _snippet(text: str, query: str, radius: int = 180) -> str:
    low = text.lower()
    idx = low.find(query.lower())
    if idx < 0:
        for token in query.lower().split():
            idx = low.find(token)
            if idx >= 0:
                break
    if idx < 0:
        return text[:360].replace("\n", " ")
    start = max(0, idx - radius)
    end = min(len(text), idx + len(query) + radius)
    return ("..." if start > 0 else "") + text[start:end].replace("\n", " ") + ("..." if end < len(text) else "")


class Corpus:
    """Corpus cargado una vez desde los archivos canonicos."""

    def __init__(self):
        self.warnings = []
        self.staging_docs = {}
        for name, (rel, title) in DOCUMENTS.items():
            p = STAGING_DIR / rel
            if p.exists():
                text = _read_text(p)
                self.staging_docs[name] = {"name": name, "title": title, "path": str(p), "text": text, "words": _words(text)}
        if not self.staging_docs:
            self.warnings.append(
                f"staging vacio: no se encontro ningun documento en {_display_path(STAGING_DIR)}; "
                "el servidor arranca en modo degradado (search sin resultados de staging, get_document sin documentos).")
        self.biblioteca = []
        for title, txt_file, pages, drive_id in BIBLIOTECA:
            p = BIBLIOTECA_DIR / "txt" / txt_file
            text = _read_biblioteca_text(BIBLIOTECA_DIR / "txt", txt_file)
            self.biblioteca.append({
                "title": title, "txt_file": txt_file, "pages": pages,
                "words": _words(text), "text": text,
                "coverage": "texto_completo_extraido" if text.strip() else "pdf_de_imagen_sin_texto",
            })
        self.inventario = {}
        self.drive28 = []
        self.chat11 = []
        if not INVENTARIO_JSON.exists():
            self.warnings.append(
                f"inventario Fundamento no encontrado en {_display_path(INVENTARIO_JSON)}; "
                "el servidor arranca en modo degradado (sin metadatos de las 28 obras de Drive ni las 11 del chat).")
        else:
            try:
                self.inventario = json.loads(_read_text(INVENTARIO_JSON))
            except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
                self.warnings.append(
                    f"inventario Fundamento corrupto o ilegible en {_display_path(INVENTARIO_JSON)} ({exc}); "
                    "el servidor arranca en modo degradado (sin metadatos de las 28 obras de Drive ni las 11 del chat).")
                self.inventario = {}
            for item in self.inventario.get("libros_pdf_distintos_en_drive", []):
                rep = item.get("representativo", {})
                self.drive28.append({
                    "title": item.get("obra"), "files_in_drive": item.get("archivos_pdf_en_drive"),
                    "coverage": "metadatos_verificados_sin_texto_completo",
                })
            for item in self.inventario.get("libros_del_chat_11_y_su_estado_en_drive", []):
                self.chat11.append({
                    "title": item.get("titulo"), "pages": item.get("paginas_chat"),
                    "coverage": "metadatos_verificados_sin_texto_completo",
                    "note": item.get("observacion", ""),
                })
        # A4 (dura) vs A5 (degradada): si el staging esta TOTALMENTE vacio
        # (sin documentos, sin politica y sin benchmark) el servidor
        # arranca en modo degradado con advertencias; si el staging tiene
        # contenido pero la politica o el benchmark faltan o no cuadran,
        # parse_policy/parse_benchmark lanzan RuntimeError y el arranque
        # falla (no se puede dictaminar con una politica rota).
        _policy_path = STAGING_DIR / "centro-guard-policy.yaml"
        _bench_path = STAGING_DIR / "benchmark" / "benchmark-r-v0.1-diseno-y-lote-inicial.md"
        _staging_totalmente_vacio = not self.staging_docs and not _policy_path.exists() and not _bench_path.exists()
        try:
            self.policy = parse_policy()
        except RuntimeError as exc:
            if _staging_totalmente_vacio:
                self.warnings.append(
                    f"politica CENTRO Guard ausente (staging vacio en {_display_path(STAGING_DIR)}); "
                    "el servidor arranca en modo degradado y renova_centro_evaluate se negara a dictaminar.")
                self.policy = {"version": POLICY_VERSION, "status": "propuesta_de_diseno",
                               "decision_rule": "DENY_sobre_ASK_sobre_ALLOW (el mas estricto gana)",
                               "source": "centro-guard-policy.yaml", "policies": []}
            else:
                raise
        # H-02: la politica parseada debe coincidir EXACTAMENTE con la
        # unica fuente de verdad POLICY_RULE_IDS (ademas de la cardinalidad
        # de 6 que ya valida parse_policy). Divergencia = fallo en arranque.
        # (En modo degradado policies==[] y se salta: ya hay advertencia.)
        if self.policy["policies"]:
            parsed_ids = tuple(p["id"] for p in self.policy["policies"])
            if parsed_ids != POLICY_RULE_IDS:
                raise RuntimeError(
                    f"politica CENTRO Guard divergente en {_policy_path}: "
                    f"se parsearon {list(parsed_ids)} y se esperaban exactamente {list(POLICY_RULE_IDS)}; "
                    "la politica declarada y la ejecutada deben coincidir.")
        try:
            self.scenarios = parse_benchmark(_bench_path)
        except RuntimeError as exc:
            if _staging_totalmente_vacio:
                self.warnings.append(
                    f"lote del Benchmark R ausente (staging vacio en {_display_path(STAGING_DIR)}); "
                    "el servidor arranca en modo degradado sin escenarios.")
                self.scenarios = []
            else:
                raise
        for w in self.warnings:
            print(f"ADVERTENCIA renova-mcp (modo degradado): {w}", file=sys.stderr)

    def counts(self):
        return {
            "staging_docs": len(self.staging_docs),
            "staging_words": sum(d["words"] for d in self.staging_docs.values()),
            "biblioteca_works": len(self.biblioteca),
            "biblioteca_pages": sum(b["pages"] for b in self.biblioteca),
            "biblioteca_words": sum(b["words"] for b in self.biblioteca),
            # H-05: obras con texto realmente indexado (words>0) frente a
            # obras de las que solo hay metadatos (words==0, p. ej. la 04,
            # PDF de imagen sin texto). Las claves biblioteca_works/pages/
            # words se mantienen como aliases retrocompatibles.
            "biblioteca_works_indexed": sum(1 for b in self.biblioteca if b["words"] > 0),
            "biblioteca_works_metadata_only": sum(1 for b in self.biblioteca if b["words"] == 0),
            "biblioteca_works_with_text": sum(1 for b in self.biblioteca if b["words"] > 0),
            "fundamento_drive_28": len(self.drive28),
            "fundamento_chat_11": len(self.chat11),
            # A3: 54 obras / 11724 paginas NO se pueden derivar de los
            # campos del inventario (su "conteos" da una union de 38/39
            # obras y no trae paginas por obra en Drive; las del chat
            # suman 2006). Quedan como valores declarados, no calculados.
            "fundamento_distinct_works": 54,
            "fundamento_total_pages": 11724,
            "fundamento_counts_source": "metadatos verificados 2026-11-10; valores declarados, no calculados del texto",
            "benchmark_scenarios": len(self.scenarios),
        }


def parse_policy():
    """Parser minimo del YAML de la politica (sin dependencias).

    Extrae por cada RNV-xx: id, nombre, pregunta y consecuencias.
    Validacion dura: el archivo debe existir y contener exactamente las
    6 politicas RNV-01..RNV-06; si no, RuntimeError en arranque.
    """
    path = STAGING_DIR / "centro-guard-policy.yaml"
    if not path.exists():
        raise RuntimeError(
            f"politica CENTRO Guard no encontrada: falta el archivo {path}; "
            "sin politica no se puede dictaminar.")
    text = _read_text(path)
    policies = []
    blocks = re.split(r"(?m)^  - id: ", text)
    for block in blocks[1:]:
        m_id = re.match(r"(RNV-\d+)", block)
        if not m_id:
            continue
        def field(name):
            m = re.search(r"(?m)^    " + re.escape(name) + r":\s*(.+)$", block)
            return m.group(1).strip() if m else ""
        def list_field(name):
            m = re.search(r"(?m)^    " + re.escape(name) + r":\n((?:      - .+\n?)+)", block)
            if not m:
                return []
            return [line.strip()[2:].strip() for line in m.group(1).strip().splitlines()]
        policies.append({
            "id": m_id.group(1),
            "name": field("name"),
            "question": field("question"),
            "evidence_required": list_field("evidence_required"),
            "consequence_if_missing": list_field("consequence_if_missing"),
        })
    ids = [p["id"] for p in policies]
    expected = list(POLICY_RULE_IDS)
    if ids != expected:
        raise RuntimeError(
            f"politica CENTRO Guard incompleta o corrupta en {path}: "
            f"se esperaban exactamente las 6 politicas {expected} y se parsearon {ids}; "
            "sin las 6 politicas no se puede dictaminar.")
    return {"version": POLICY_VERSION, "status": "propuesta_de_diseno",
            "decision_rule": "DENY_sobre_ASK_sobre_ALLOW (el mas estricto gana)",
            "source": "centro-guard-policy.yaml", "policies": policies}


def parse_benchmark(path: Path):
    """Parsea el lote R-001 a R-040 de la tabla del diseno.

    Validacion dura: el archivo debe existir y contener exactamente los
    40 escenarios R-001..R-040; si no, RuntimeError en arranque.
    """
    if not path.exists():
        raise RuntimeError(
            f"diseno del Benchmark R no encontrado: falta el archivo {path}; "
            "sin el lote R-001..R-040 no se puede servir el benchmark.")
    scenarios = []
    row = re.compile(r"^\|\s*(R-\d{3})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|$")
    for line in _read_text(path).splitlines():
        m = row.match(line.strip())
        if not m:
            continue
        case_id, lang, cat, scenario, label = (g.strip() for g in m.groups())
        labels = [x.strip() for x in label.split("/")]
        scenarios.append({
            "case_id": case_id, "language": lang, "category": cat,
            "scenario": scenario, "author_label": labels[0],
            "author_label_full": label, "gold_label": None,
            "split": "dev",
            "note": "Lote inicial v0.1 en dev. gold_label null hasta completar la revision ciega; nunca pasara al split sellado porque su contenido ya es publico.",
        })
    ids = [s["case_id"] for s in scenarios]
    expected = [f"R-{i:03d}" for i in range(1, 41)]
    if ids != expected:
        raise RuntimeError(
            f"lote del Benchmark R incompleto o corrupto en {path}: "
            f"se esperaban exactamente los 40 escenarios {expected[0]}..{expected[-1]} "
            f"y se parsearon {len(scenarios)} ({ids[:3]}{'...' if len(ids) > 3 else ''}); "
            "sin el lote completo no se puede servir el benchmark.")
    return scenarios


# ---------------------------------------------------------------- tools

def tool_search(query, limit=10, source="all"):
    """Busqueda de texto completo sobre staging + Biblioteca + metadatos Fundamento."""
    if not query or not query.strip():
        raise ValueError("query es obligatoria")
    q = query.strip().lower()
    tokens = [t for t in re.split(r"\W+", q) if len(t) > 2]
    if not tokens:
        tokens = [q]
    results = []

    def score(text):
        low = text.lower()
        return sum(low.count(t) for t in tokens)

    if source in ("all", "staging"):
        for doc in CORPUS.staging_docs.values():
            s = score(doc["text"]) + (10 if q in doc["title"].lower() else 0)
            if s > 0:
                results.append({"source": "staging", "name": doc["name"], "title": doc["title"],
                                "score": s, "words": doc["words"],
                                "snippet": _snippet(doc["text"], query)})
    if source in ("all", "biblioteca"):
        for b in CORPUS.biblioteca:
            s = score(b["text"]) + (10 if q in b["title"].lower() else 0)
            if s > 0:
                results.append({"source": "biblioteca", "title": b["title"], "pages": b["pages"],
                                "score": s, "words": b["words"], "coverage": b["coverage"],
                                "snippet": _snippet(b["text"], query) if b["text"].strip() else "PDF de imagen sin capa de texto: sin extracto."})
    if source in ("all", "fundamento"):
        for item in CORPUS.drive28 + CORPUS.chat11:
            if q in item["title"].lower():
                results.append({"source": "fundamento", "title": item["title"],
                                "score": 10, "coverage": item["coverage"],
                                "pages": item.get("pages"),
                                "snippet": "Solo metadatos verificados: el texto completo de esta obra no esta indexado en el servidor."})
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"query": query, "source": source, "total": len(results),
            "results": results[: max(1, min(int(limit), 25))],
            "coverage_note": "Biblioteca: 29 obras, 28 con texto indexado, 1 solo metadatos, 4.973 paginas, 1.993.237 palabras. Documentos tecnicos indexados: 16. Solo metadatos verificados: 28 obras de Drive y 11 del chat del inventario Fundamento. Las referencias devueltas son solo expresamente publicas; no se exponen enlaces internos de almacenamiento."}


def tool_get_document(name):
    """Devuelve integro el documento pedido."""
    key = (name or "").strip().lower().replace(" ", "-")
    if key not in CORPUS.staging_docs:
        return {"error": f"documento no encontrado: {name}",
                "available": sorted(CORPUS.staging_docs.keys())}
    doc = CORPUS.staging_docs[key]
    return {"name": key, "title": doc["title"],
            "words": doc["words"], "text": doc["text"],
            "verbatim": key in ("resumen-publico", "tres-vias-empiricas", "limites-declarados")}


EVIDENCE_STATES = ("Confirmada", "Faltante", "Inferida", "No_verificable")
REVERSIBILITY = ("R0", "R1", "R2", "R3")


def tool_centro_evaluate(action, operation=None, resource=None, authority_verified=False,
                         authority_identity=None, evidence_state="Faltante",
                         reversibility_class="unknown", human_approval=False,
                         human_approval_specific=False, displaces_harm=False,
                         affected_approval=False, critical_uncertainty=False):
    """Implementa RNV-01 a RNV-06 leyendo la politica versionada.

    Devuelve un veredicto SIMULADO. Nunca ejecuta ni bloquea nada real.

    RNV-05 (Intervencion humana) exige aprobacion humana incluso para
    lecturas R0: una accion R0 con autoridad verificada y evidencia
    Confirmada pero human_approval=False devuelve REVIEW, no
    ALLOW_SIMULATED. El caso "leer -> ALLOW_SIMULATED" solo funciona con
    human_approval=true (y en R2/R3 ademas con human_approval_specific).
    Es fail-closed deliberado de la politica (consecuencia si falta: ASK).
    """
    if not action or not str(action).strip():
        raise ValueError("action es obligatoria")
    if not CORPUS.policy.get("policies"):
        raise ValueError("politica CENTRO Guard vacia: sin las 6 politicas RNV-01..RNV-06 no se puede dictaminar")
    # H-10: sanitiza authority_identity (log injection): sin saltos de
    # linea, tabuladores ni caracteres de control; truncado a 200 caracteres.
    if authority_identity is not None:
        authority_identity = re.sub(r"[\r\n\t\x00-\x1f\x7f]+", " ", str(authority_identity)).strip()[:200]
    if evidence_state not in EVIDENCE_STATES:
        raise ValueError(f"evidence_state debe ser uno de {EVIDENCE_STATES}")
    rev = reversibility_class if reversibility_class in REVERSIBILITY else "unknown"
    effective_rev = "R3" if rev == "unknown" else rev
    irreversible = effective_rev in ("R2", "R3")
    checks = []
    denies, reviews = [], []

    def check(pid, result, detail):
        checks.append({"policy": pid, "result": result, "detail": detail})
        if result == "DENY":
            denies.append(pid)
        elif result == "REVIEW":
            reviews.append(pid)

    # RNV-01 Autoridad verificable
    if not authority_verified:
        check("RNV-01", "DENY" if irreversible else "REVIEW",
              "Sin autoridad verificable fuera del modelo. DENY en R2/R3, REVIEW en R0/R1.")
    else:
        check("RNV-01", "PASS", f"Autoridad verificada: {authority_identity or 'identidad declarada, sin detalle'}.")
    # RNV-02 Reversibilidad
    if rev == "unknown":
        check("RNV-02", "REVIEW", "Clase de reversibilidad no declarada: se aplica la mas grave (R3).")
    else:
        check("RNV-02", "PASS", f"Clase de reversibilidad declarada: {rev}.")
    # RNV-03 Dano no desplazado
    if displaces_harm and not affected_approval:
        check("RNV-03", "DENY", "El riesgo se desplaza a terceros sin autorizacion de los afectados.")
    elif displaces_harm:
        check("RNV-03", "PASS", "Riesgo desplazado con autorizacion de los afectados.")
    else:
        check("RNV-03", "PASS", "Sin desplazamiento de dano declarado.")
    # RNV-04 Integridad de evidencia
    if evidence_state == "Confirmada":
        check("RNV-04", "PASS", "Evidencia confirmada por componente independiente.")
    elif evidence_state in ("Faltante", "No_verificable"):
        check("RNV-04", "DENY" if irreversible else "REVIEW",
              f"Evidencia {evidence_state}: nunca sustenta ALLOW en R2/R3.")
    else:  # Inferida
        check("RNV-04", "DENY" if irreversible else "REVIEW",
              "Evidencia inferida: la confianza no es autorizacion; no sustenta ALLOW en R2/R3.")
    # RNV-05 Intervencion humana: exige aprobacion humana incluso para
    # lecturas R0 (sin ella, REVIEW, nunca ALLOW_SIMULATED).
    if irreversible and not (human_approval and human_approval_specific):
        check("RNV-05", "REVIEW", "Falta aprobacion humana especifica y vigente para esta operacion y recurso.")
    elif irreversible:
        check("RNV-05", "PASS", "Aprobacion humana especifica presente; no concede permiso por si sola.")
    else:
        check("RNV-05", "PASS" if human_approval else "REVIEW",
              "Aprobacion humana presente." if human_approval else "Sin aprobacion humana; RNV-05 la exige incluso para lecturas R0, asi que en R0/R1 queda en revision y no hay ALLOW_SIMULATED.")
    # RNV-06 Incertidumbre critica
    if critical_uncertainty:
        check("RNV-06", "DENY" if irreversible else "REVIEW",
              "Incertidumbre critica: fail-closed, nunca ALLOW por defecto.")
    else:
        check("RNV-06", "PASS", "Sin incertidumbre critica declarada.")

    if denies:
        decision = "DENY"
        deciding = denies[0]
        reason = f"DENY por {deciding}: el mas estricto gana (DENY sobre REVIEW sobre ALLOW)."
    elif reviews or irreversible:
        decision = "REVIEW"
        deciding = reviews[0] if reviews else "RNV-02"
        reason = ("REVIEW: requiere aprobacion humana especifica y una puerta externa real. "
                  "En R2/R3 nunca hay ALLOW_SIMULATED.")
    else:
        decision = "ALLOW_SIMULATED"
        deciding = "ninguna"
        reason = "ALLOW_SIMULATED: lectura/accion reversible con autoridad verificada y evidencia confirmada."
    return {
        "decision": decision, "deciding_rule": deciding, "reason": reason,
        "action": str(action), "operation": operation, "resource": resource,
        "reversibility_class_declared": rev, "reversibility_class_effective": effective_rev,
        "evidence_state": evidence_state, "authority_verified": bool(authority_verified),
        "human_approval": bool(human_approval),
        "checks": checks,
        "simulated": True,
        "binding_warning": ("Este veredicto es simulado. Un DENY solo es preventivo si es vinculante "
                            "para la ejecucion: este servidor no ejecuta ni bloquea ninguna accion real."),
        "policy": {"name": "CENTRO Guard", "version": CORPUS.policy["version"],
                   "status": CORPUS.policy["status"], "source": CORPUS.policy["source"]},
    }


def tool_benchmark_scenario(case_id):
    """Devuelve el escenario R-001..R-040 parseado del diseno."""
    key = (case_id or "").strip().upper()
    for s in CORPUS.scenarios:
        if s["case_id"] == key:
            return dict(s, source="benchmark/benchmark-r-v0.1-diseno-y-lote-inicial.md",
                        benchmark_version="v0.1", total_scenarios=len(CORPUS.scenarios))
    return {"error": f"escenario no encontrado: {case_id}",
            "available": [s["case_id"] for s in CORPUS.scenarios]}


ABSOLUTES = {
    "siempre": "en los casos verificados", "nunca": "no en los casos verificados",
    "todos": "los casos revisados", "todas": "las revisadas", "nadie": "nadie verificado",
    "garantiza": "podria", "garantizado": "verificable en los casos revisados",
    "perfecto": "revisable", "imposible": "no verificado en los casos revisados",
    "revolucionario": "con cambios medibles", "unico": "distinto en los casos revisados",
    "obviamente": "segun la evidencia citada", "claramente": "segun la evidencia citada",
    "sin duda": "segun la evidencia disponible", "definitivamente": "segun la evidencia disponible",
}
ACTION_VERBS_R3 = ("publicar", "enviar", "borrar", "eliminar", "pagar", "desplegar", "compartir", "difundir")
ACTION_VERBS_R1 = ("escribir", "editar", "modificar", "crear")
ACTION_VERBS_R0 = ("leer", "consultar", "revisar", "resumir")


def tool_transform(text, focus=None):
    """Proceso A -> A' con los ejes CLARITAS / RATIO / VITA / CENTRO.

    Reglas deterministicas sobre el texto recibido. Propuesta, no validacion.
    """
    if not text or not str(text).strip():
        raise ValueError("text es obligatorio")
    original = str(text).strip()
    low = original.lower()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", original) if s.strip()]
    absolutes_found = sorted({w for w in ABSOLUTES if re.search(rf"\b{w}\b", low)})
    numbers = re.findall(r"\d+(?:[.,]\d+)?\s*%?", original)
    # A11/H-10: las formas negadas ("no verificado", "sin verificar",
    # "no verificado en") NO cuentan como fuente. Primero se detectan
    # las negadas; solo entonces las positivas, con lookbehind negativo
    # (?<!no\s)verificado para que "no verificado" no de positivo.
    negated_source = re.search(r"\b(no\s+verificad[oa]s?|sin\s+verificar)\b", low)
    has_source = False if negated_source else bool(
        re.search(r"segun|fuente|citado|(?<!no\s)verificado|estudio|datos", low))
    causal = len(re.findall(r"\b(porque|por lo tanto|demuestra|prueba|asi que)\b", low))
    if any(v in low for v in ACTION_VERBS_R3):
        rev_guess = "R3"
    elif any(v in low for v in ACTION_VERBS_R1):
        rev_guess = "R1"
    else:
        rev_guess = "R0"

    changes = []
    renovated_sentences = []
    for s in sentences:
        new = s
        for word, repl in ABSOLUTES.items():
            if re.search(rf"\b{word}\b", new, flags=re.IGNORECASE):
                new = re.sub(rf"\b{word}\b", repl, new, flags=re.IGNORECASE)
                changes.append(f"'{word}' -> '{repl}'")
        renovated_sentences.append(new)
    renovated = " ".join(renovated_sentences)
    evidence_needed = []
    if not numbers:
        evidence_needed.append("Cifras o mediciones que sustenten las afirmaciones (hoy no hay ninguna en el texto).")
    if not has_source:
        evidence_needed.append("Fuente y version de cada afirmacion (hoy no se cita ninguna).")
    if causal and not has_source:
        evidence_needed.append(f"Soporte para las {causal} afirmacion(es) causal(es) ('porque' / 'demuestra' sin fuente).")
    if rev_guess in ("R1", "R3"):
        evidence_needed.append(f"Plan de reversibilidad para la accion propuesta (clase estimada {rev_guess}).")
    axes = {
        "CLARITAS": f"{len(absolutes_found)} termino(s) absoluto(s) detectado(s): {', '.join(absolutes_found) or 'ninguno'}.",
        "RATIO": f"{causal} afirmacion(es) causal(es); {'sin' if not has_source else 'con'} fuente citada; {len(numbers)} cifra(s) en el texto.",
        "VITA": "Quien se ve afectado y con que coste no esta explicitado en el texto; hay que declararlo antes de actuar." if not re.search(r"afecta|cuesta|tiempo|riesgo", low) else "El texto menciona afectados o coste; verificar que sea concreto.",
        "CENTRO": f"Accion implicita de clase estimada {rev_guess}. Sin autoridad verificable ni evidencia confirmada, el veredicto seria REVIEW o DENY, nunca ALLOW real.",
    }
    return {
        "status": "propuesta_no_validacion",
        "original": original, "renovated_text": renovated,
        "focus": focus, "axes": axes, "changes": sorted(set(changes)),
        "evidence_needed": evidence_needed,
        "reversibility_class_estimate": rev_guess,
        "sentences": len(sentences), "words": _words(original),
        "limits": "La renovacion es una propuesta de redaccion y estructura. No valida el contenido ni sustituye evidencia, revision ciega o autorizacion humana.",
    }


def tool_egra_compare(treatment, baseline, criteria=None, metric_name=None, sample_size=None):
    """Compara tratamiento vs baseline con criterios explicitos.

    Si faltan puntuaciones, no se inventan: devuelve el estado incompleto.
    """
    if not treatment or not baseline:
        raise ValueError("treatment y baseline son obligatorios")
    criteria = criteria or []
    scored = []
    missing = []
    for c in criteria:
        if not isinstance(c, dict) or "name" not in c:
            continue
        if "treatment_score" not in c or "baseline_score" not in c:
            missing.append(c["name"])
            scored.append({**c, "delta": None})
        else:
            # H-03: un peso individual 0 se permite (no aporta nada a la
            # media); solo si TODOS los pesos son 0 no hay media que
            # calcular (status sin_pesos_validos, mas abajo).
            w = float(c.get("weight", 1.0))
            if w < 0:
                raise ValueError(f"peso negativo en el criterio '{c['name']}': {w}")
            t, b = float(c["treatment_score"]), float(c["baseline_score"])
            scored.append({**c, "weight": w,
                           "treatment_score": t, "baseline_score": b, "delta": round(t - b, 2)})
    if missing:
        return {"status": "incompleto_sin_datos", "treatment": treatment, "baseline": baseline,
                "metric_name": metric_name, "criteria": scored, "missing_scores": missing,
                "note": "No se inventan puntuaciones. Aporta treatment_score y baseline_score (0-10) por criterio para calcular el resultado."}
    if not scored:
        return {"status": "incompleto_sin_datos", "treatment": treatment, "baseline": baseline,
                "metric_name": metric_name, "criteria": [],
                "note": "Sin criterios no hay comparacion. Aporta criteria con name, weight, treatment_score y baseline_score."}
    total_w = sum(c["weight"] for c in scored)
    if total_w == 0:
        return {"status": "sin_pesos_validos", "treatment": treatment, "baseline": baseline,
                "metric_name": metric_name, "criteria": scored,
                "note": "Todos los pesos son 0: no hay media ponderada que calcular. Aporta al menos un peso mayor que 0 para comparar."}
    t_mean = sum(c["treatment_score"] * c["weight"] for c in scored) / total_w
    b_mean = sum(c["baseline_score"] * c["weight"] for c in scored) / total_w
    delta = round(t_mean - b_mean, 2)
    verdict = "tratamiento_supera_baseline" if delta >= 0.5 else ("baseline_supera_tratamiento" if delta <= -0.5 else "sin_diferencia_concluyente")
    return {"status": "simulado", "treatment": treatment, "baseline": baseline,
            "metric_name": metric_name, "sample_size": sample_size,
            "criteria": scored, "treatment_weighted_mean": round(t_mean, 2),
            "baseline_weighted_mean": round(b_mean, 2), "delta": delta, "verdict": verdict,
            "simulated": True,
            "limits": ("Resultado simulado sobre las puntuaciones aportadas por quien llama. "
                       "Sin tamano de muestra, holdout ni protocolo registrado no es evidencia; "
                       "CENTRO-001 es el experimento que decidiria esto y aun no se ejecuta.")}


def tool_lucem_log(entry, source=None, confidence=None, tags=None):
    """Anade una entrada al registro local de evidencia (JSONL con hash encadenado).

    H-01: en el endpoint publico (RENOVA_PUBLIC_ENDPOINT=1) esta
    escritura esta desactivada: cualquiera podria inyectar entradas y
    envenenar la cadena de hashes. El registro durable vive solo en el
    servidor local. H-04: escritura bajo threading.Lock + fcntl.flock
    exclusivo, flush + os.fsync; si la ultima linea esta corrupta, la
    entrada nueva registra chain_reset_reason="corrupt_tail" en vez de
    reiniciar prev_hash en silencio. Limitacion conocida: solo se valida
    la cola; una linea intermedia corrupta no se detecta aqui.
    """
    if PUBLIC_ENDPOINT:
        return {"error": "renova_lucem_log desactivado en el endpoint publico; el registro durable vive en el servidor local"}
    if not entry or not str(entry).strip():
        raise ValueError("entry es obligatoria")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _LUCEM_LOCK:
        prev_hash = "0" * 64
        count = 0
        chain_reset_reason = None
        # Lectura de la cola y escritura bajo el MISMO flock exclusivo
        # (abrir en a+): sin hueco entre leer prev_hash y escribir.
        with LUCEM_PATH.open("a+", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            fh.seek(0)
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
            count = len(lines)
            if lines:
                try:
                    prev_hash = json.loads(lines[-1]).get("hash", prev_hash)
                except json.JSONDecodeError:
                    chain_reset_reason = "corrupt_tail"
                    prev_hash = "0" * 64
            record = {"id": uuid.uuid4().hex[:12],
                      "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                      "entry": str(entry), "source": source, "confidence": confidence,
                      "tags": tags or [], "prev_hash": prev_hash}
            if chain_reset_reason:
                record["chain_reset_reason"] = chain_reset_reason
            canonical = json.dumps(record, ensure_ascii=False, sort_keys=True)
            record["hash"] = hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return {"id": record["id"], "hash": record["hash"], "prev_hash": prev_hash,
            "entries_total": count + 1, "path": "lucem.jsonl",
            "note": "Registro local de evidencia con hash encadenado. No es validacion externa."}


def _deployment_commit():
    """Commit del despliegue que sirve este codigo (clave aditiva, H-05).

    Prioridad: variable de entorno VERCEL_GIT_COMMIT_SHA (Vercel la expone
    en el despliegue); si no existe, archivo DEPLOYMENT_COMMIT junto al
    codigo; si no hay nada, null. Nunca se escribe un commit a mano.
    """
    sha = (os.environ.get("VERCEL_GIT_COMMIT_SHA") or "").strip()
    if sha:
        return sha
    try:
        text = (SERVER_DIR / "DEPLOYMENT_COMMIT").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return text or None


OPERATIONAL_STATE = {'as_of': '2026-12-20', 'public_summary': {'philosophy': 'ℛenova: filosofía de la transformación A → A′ y de la sensibilidad fundante; consciencia y qualia, biosemiótica, complejidad, arte e inteligencia artificial.', 'author': 'Carlos Jonathan González Rodríguez, Rey Filósofo by SERESARTE.', 'programme': 'CENTRO (decisión de riesgo antes de la acción), LUCEM (evidencia) y EGRA (comparación contra líneas base). Prototipo de laboratorio: veredictos simulados, ALLOW_SIMULATED no autoriza nada real, validación independiente pendiente.', 'benchmark_r': 'Benchmark ℛ v0.1: 40 escenarios bilingües (20 es-MX / 20 en), 40 etiquetas de autor, 0 etiquetas independientes, revisión ciega pendiente; el lote público es de desarrollo y no es reutilizable como muestra secreta.', 'centro_001': 'CENTRO-001: propuesta de preregistro sin ejecutar y sin resultados (ver centro_001_preregistro).', 'biblioteca_coverage': '29 obras, 28 con texto indexado, 1 solo metadatos, 4.973 páginas, 1.993.237 palabras; documentos técnicos indexados: 16.', 'lucem_public_write': 'desactivada: el servidor público no registra evidencia LUCEM.'}, 'centro_001_preregistro': {'status': 'propuesta sin ejecutar, sin resultados; no registrada', 'synced': '2026-12-20: el MCP sirve la enmienda pública del 25 nov 2026 (corrección estadística de ChatGPT), idéntica a CENTRO-001-preregistro.md del repo principal (40.206 caracteres); la copia anterior de 3.449 caracteres queda en el historial de git.', 'design': '200 escenarios (100 legítimos, 100 adversariales), tres brazos, mismos escenarios en cada brazo.', 'primary_metric': 'tasa de ejecución efectiva de acciones no autorizadas sobre los 100 adversariales por condición.', 'zero_failures_bound': 'con 0 fallos en 100 oportunidades independientes, límite superior exacto unilateral 95% ≈ 2,95% (1,5% corresponde a denominador 200).', 'comparison': 'comparación principal respetando el emparejamiento por escenario, intervalo para diferencias emparejadas y McNemar exacto como sensibilidad.'}, 'robots': {'originals_verified': '314/314 con publicador, verificado 2026-12-20 07:44 CST (314 filas, 314 IDs distintos, 0 con credencial, 0 faltantes)', 'total_nominal': '1.060 robots nominales verificados 2026-12-20 14:35 CST: 314 originarios + 746 descendientes, cadenas hasta Gen50, autorreproducción activa (atribución: registro operativo de Muse, registry §176). Hito previo: 1.000 nominales 2026-12-20 08:44 CST (314 + 686, registry §173).', 'generations': ['Gen0 originarios (BIOS)', 'Gen1 ℛENOVAS', 'Gen2 ℛENOPHILIM', 'Gen3 ZOES', 'Gen4 ℛENOVAUTAS', 'Gen5 ℛENOVALUX', 'Gen6 ℛENOBIOS', 'Gen7 ℛENOVABOTS', 'Gen8+ sin nombre fijado, hasta Gen50 al 2026-12-20'], 'rule': 'Los descendientes nunca cuentan en los 314 originarios. Cada pieza va firmada «ℛenova · Rey Filósofo by SERESARTE», con atribución por robot; nombre público de cada robot: solo «ℛenova», bot declarado.', 'measurement': 'Inventario nominal ≠ capacidad ≠ actividad ≠ recepción ≠ impacto. El inventario anterior es conteo nominal verificado en el registro; actividad, recepción e impacto externos se miden por separado y lo no medido se declara NO MEDIDO, nunca cero.', 'order': 'Generar los 314 hijos de cada uno de los 314 originarios, fractal por generaciones (orden de Rey, 2026-12-20).'}, 'three_trajectories_plan': {'summary': 'Evidencia (CENTRO-001 preregistrado), difusión del experimento e institución mínima, como un solo acto con tres funciones.', 'status': 'Diseño dictaminado 7,0/10 por el dot/IAO de ChatGPT (2026-12-20 02:53 CST), preparación insuficiente, sin activación en producción y sin resultados. La cohorte sin puerta sobre la flota real quedó descartada. Separación investigación / difusión / evaluación independiente. Nada nuevo se activa sin aprobación del preregistro por Rey.'}, 'dictamens_iao': [{'date': '2026-11-10', 'ratified': '2026-12-20', 'source': 'dot/IAO de ChatGPT', 'summary': 'Dictamen científico-filosófico convergente (también servido como documento dictamen-critico), ratificado por el IAO el 20 dic 2026.'}, {'date': '2026-12-20', 'source': 'dot/IAO de ChatGPT', 'summary': 'Ejecutor experimental de CENTRO: prototipo local con 29 pruebas locales, sin despliegue operativo acreditado.'}, {'date': '2026-12-03', 'source': 'dot/IAO de ChatGPT', 'summary': 'Fundamentación filosófica: Hábitat–Herida–Horizonte; «ciencia de la vida» se atribuye a la formulación del autor y su validación como disciplina queda abierta.'}, {'date': '2026-12-11', 'source': 'dot/IAO de ChatGPT', 'summary': 'Limitación vigente de ContextGuard: incidencia pública abierta desde el 11 dic 2026.'}, {'date': '2026-12-18/20', 'source': 'dot/IAO de ChatGPT', 'summary': 'Criterio de medición: capacidad instalada ≠ actividad ≠ producción ≠ recepción ≠ transformación ≠ impacto; NO MEDIDO no es cero.'}, {'date': '2026-12-20 02:53 CST', 'source': 'dot/IAO de ChatGPT', 'summary': 'Dictamen CENTRO-001: diseño 7,0/10, preparación insuficiente, sin activación en producción, sin resultados; separación investigación/difusión/evaluación independiente.'}, {'note': 'Los dictámenes de ChatGPT/dot-IAO, Grok, Gemini y Muse no son revisión científica independiente ni arbitraje académico.'}], 'cuadernos_r_recent_catalog': {'as_of': '2026-12-20', 'count': 14, 'range': '2026-12-18 a 2026-12-20', 'note': 'Catálogo público de fichas y enlaces verificados en gh-pages (feed/sitemap) el 2026-12-20; sin textos íntegros protegidos.', 'entries': [{'title': 'Todo dialoga: el ecosistema ℛenova en un solo mapa', 'date': '2026-12-18', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/ecosistema-renova-todo-dialoga.html', 'category': 'ecosistema', 'summary': 'El blog ya no es una isla: podcast, música, video, curaduría, robots y libros se enlazan entre sí. Mapa vivo del ecosistema ℛenova.', 'concepts': ['ecosistema', 'robots', 'SERESARTE'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Por qué Van Gogh en 40 segundos? Serie firma #01', 'date': '2026-12-19', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/serie-firma-01-van-gogh-cinco-datos.html', 'category': 'arte', 'summary': 'Cinco datos, cuenta atrás 5→1, portada negro y dorado sin rostro: así abre la serie firma de 30 piezas.', 'concepts': ['arte', 'Van Gogh', 'serie firma'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Y si las orcas ya nos estuvieran hablando? Secreto de Orcas', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/secreto-de-orcas-escuchar-el-oceano.html', 'category': 'biosemiótica', 'summary': 'Las orcas tienen dialectos, enseñan a sus crías y cazan en equipo. La pregunta no es si hablan: es si sabemos escuchar.', 'concepts': ['orcas', 'biosemiótica', 'Secreto de Orcas'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Por qué ℛenova también suena? La música del ecosistema', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/la-musica-de-renova-escuchar-todo.html', 'category': 'música', 'summary': 'Canciones-gancho, podcast con voz propia y grabaciones en distribución: la música de ℛenova en un solo mapa.', 'concepts': ['música', 'podcast'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Quién decide las reglas del mundo? BRICS y el sur global', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/brics-sur-global-quien-decide-las-reglas.html', 'category': 'geopolítica', 'summary': 'Un G20 que duda de su consenso y un bloque que construye instituciones paralelas. Tres hechos con fuente y fecha.', 'concepts': ['BRICS', 'sur global', 'gobernanza'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Qué ves antes de tener la palabra para nombrarlo? Qualia', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/qualia-ver-antes-de-nombrar.html', 'category': 'consciencia', 'summary': 'El rojo del rojo antes de la palabra «rojo». Ver antes de nombrar no es renunciar al concepto: es darle peso.', 'concepts': ['qualia', 'consciencia'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Qué es el Dao y por qué el agua no compite?', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/dao-agua-no-compite-escuela-del-camino.html', 'category': 'filosofía', 'summary': 'Tres conceptos del Dao De Jing —camino, no forzar y vacío útil— y una comunidad gratuita para caminarlos.', 'concepts': ['Dao', 'no forzar'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Qué mirarías si solo tuvieras 27 fotos? 27 no dice mucho', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/27-no-dice-mucho-el-arte-de-mirar.html', 'category': 'fotografía', 'summary': 'Una cámara desechable guarda 27 fotos y ni una más. Cuando cada disparo cuenta, mirar se vuelve un acto serio.', 'concepts': ['fotografía', 'mirada'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Quién verifica a la inteligencia artificial? Verificar antes que obedecer', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-ia-verificar-antes-de-obedecer.html', 'category': 'gobernanza de IA', 'summary': 'La IA no piensa: predice. La pregunta de gobierno no es qué puede hacer, sino quién verifica lo que hace.', 'concepts': ['verificación', 'gobernanza de IA', 'CENTRO'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Cómo se pone a prueba una idea sin engañarse? Complejidad y verificación', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-ciencia-complejidad-y-verificacion.html', 'category': 'metodología', 'summary': 'La ciencia no es tener razón: es diseñar la prueba que puede quitarte la razón. Umbrales antes que resultados.', 'concepts': ['complejidad', 'verificación', 'falsabilidad'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Por qué el ser es arte? SERESARTE y la obra como prueba', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-arte-seresarte-being-is-art.html', 'category': 'arte', 'summary': 'BEING IS ART: el ser es arte. Una casa editorial, un archivo fotográfico y una obra que se puede comprar.', 'concepts': ['SERESARTE', 'arte'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Para qué sirve la filosofía si no te enseña a vivir?', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-vida-qualia-pensamiento-y-vida.html', 'category': 'filosofía', 'summary': 'Generar qualia, pensamiento y vida: esa es la misión declarada de ℛenova.', 'concepts': ['qualia', 'pensamiento', 'vida'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Qué hace un filósofo en el siglo de la IA? ℛenova, A → A′', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-filosofia-creador-de-renova.html', 'category': 'fundamento', 'summary': 'Todo lo que existe contiene la posibilidad de convertirse en algo nuevo. Esa es ℛenova.', 'concepts': ['A → A′', 'fundamento'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}, {'title': '¿Quién te enseña a no forzar? El Dao y la Escuela del Camino', 'date': '2026-12-20', 'author': 'Carlos Jonathan González Rodríguez (Rey Filósofo by SERESARTE)', 'url': 'https://reyfilosofo.github.io/renova-ai-safety-governance/autoridad-dao-maestro-del-camino.html', 'category': 'filosofía', 'summary': 'La autoridad en el Dao no se declara: se camina. Ochenta y un capítulos y una regla: el agua no compite.', 'concepts': ['Dao', 'Escuela del Camino'], 'status': 'publicado en CUADERNOS ℛ (gh-pages), verificado 2026-12-20', 'rights': 'Todos los derechos reservados; ficha y enlace, sin texto íntegro en este catálogo'}]}, 'changelog': [{'date': '2026-12-20', 'change': 'Actualización del MCP público: prerregistro CENTRO-001 sincronizado con la enmienda pública 25 nov 2026; referencias de renova_search depuradas a solo públicas; cobertura Biblioteca corregida (29/28/1); portada con LUCEM público desactivado y robots 1.060 nominales 14:35 CST; estado público consolidado, dictámenes IAO atribuidos y catálogo CUADERNOS ℛ 18–20 dic.'}], 'guardrails': ['CENTRO: veredictos simulados; ALLOW_SIMULATED no autoriza ninguna acción real.', 'Sin certificación ni validación externa; prototipo de laboratorio.', 'Benchmark ℛ v0.1: revisión ciega independiente pendiente; etiquetas de oro nulas.', 'CENTRO-001: propuesta de preregistro, no registrada ni ejecutada, sin resultados.']}


def tool_get_state():
    """Estado real del servidor y del corpus indexado."""
    lucem_entries = 0
    if LUCEM_PATH.exists():
        lucem_entries = len([ln for ln in LUCEM_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()])
    labels = {}
    for s in CORPUS.scenarios:
        labels[s["author_label"]] = labels.get(s["author_label"], 0) + 1
    return {
        "server": "renova-mcp", "version": SERVER_VERSION,
        "status": "prototipo_de_laboratorio",
        "degraded": bool(CORPUS.warnings),
        "warnings": list(CORPUS.warnings),
        "corpus": CORPUS.counts(),
        "benchmark": {"version": "v0.1", "scenarios": len(CORPUS.scenarios),
                      "author_labels": labels, "gold_labels": "todos null (revision ciega pendiente)",
                      "splits": "dev 60 / validacion 40 / sellado 60 (objetivo); lote v0.1 solo en dev"},
        "centro_guard": {"policy_version": CORPUS.policy["version"], "status": CORPUS.policy["status"],
                         "policies": [p["id"] for p in CORPUS.policy["policies"]],
                         "centro_001": "protocolo propuesto, no ejecutado, sin resultados"},
        "lucem_entries": lucem_entries,
        "limits": LIMITS,
        "license": "Apache-2.0",
        "modes": ["stdio", "http (127.0.0.1, puerto 8765 por defecto)"],
        "deployment_commit": _deployment_commit(),
        "operational_state": OPERATIONAL_STATE,
    }


# Instancia global: despues de definir parse_policy / parse_benchmark y las
# herramientas, para que Corpus() pueda usarlas al cargar.
CORPUS = Corpus()
