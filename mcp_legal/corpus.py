"""Corpus local: descarga los repositorios de Legalize y los indexa por artículo en SQLite (FTS5).

    datos/
      repos/<pais>/      clon git del país (superficial, o con historial si se pide)
      <pais>.db          índice: normas + secciones (artículos) con búsqueda de texto completo
"""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
from pathlib import Path

import yaml

from .paises import repo, validar

DATOS = Path(os.environ.get("MCP_LEGAL_DATOS", Path.home() / ".mcp-legal"))
FECHA_INVALIDA = {"1900-01-01", "1970-01-01"}

RX_ARTICULO = re.compile(
    r"^(?:#{1,6}\s*)?(?:\*\*)?\s*(ART[IÍ]CULO|Art[ií]culo|Art\.|ARTIGO|Artigo|ARTICOLO|Articolo|Article|ARTICLE|Artikel|§|Section|Sec\.)"
    r"\s*(?:N[°º]\s*)?([0-9]+(?:\s*(?:bis|ter|quater|quinquies)\b|[a-z](?![a-z]))?)(?![0-9])", re.M)


def carpeta_repo(pais: str) -> Path:
    return DATOS / "repos" / pais


def ruta_db(pais: str) -> Path:
    return DATOS / f"{pais}.db"


def descargar(pais: str, historial: bool = False) -> Path:
    """Clona el país. Sin historial: solo el texto vigente (más liviano). Con historial: todos los
    commits (cada reforma) y los textos se bajan a demanda (clon parcial)."""
    pais = validar(pais)
    dst = carpeta_repo(pais)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if (dst / ".git").exists():
        subprocess.run(["git", "-C", str(dst), "pull", "-q", "--ff-only"], check=False)
        return dst
    cmd = ["git", "clone", "-q"] + (["--filter=blob:none"] if historial else ["--depth", "1"]) + [repo(pais), str(dst)]
    subprocess.run(cmd, check=True)
    return dst


def tiene_historial(pais: str) -> bool:
    d = carpeta_repo(pais)
    if not (d / ".git").exists():
        return False
    r = subprocess.run(["git", "-C", str(d), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True)
    return r.stdout.strip() == "false"


def leer_archivo(texto: str) -> tuple[dict, str]:
    if texto.startswith("---"):
        fin = texto.find("\n---", 3)
        if fin > 0:
            try:
                meta = yaml.safe_load(texto[3:fin]) or {}
            except yaml.YAMLError:
                meta = {}
            return meta, texto[fin + 4:].lstrip("\n")
    return {}, texto


def secciones(cuerpo: str) -> list[tuple[str, str]]:
    """Parte el texto en artículos. Si no hay marcas de artículo, usa los títulos Markdown; si tampoco,
    bloques de ~1.500 caracteres."""
    marcas = list(RX_ARTICULO.finditer(cuerpo))
    if len(marcas) >= 2 or (marcas and marcas[0].start() < 2000):
        out = []
        if marcas[0].start() > 200:
            out.append(("Encabezado", cuerpo[: marcas[0].start()]))
        for i, m in enumerate(marcas):
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(cuerpo)
            out.append((f"Artículo {m.group(2).strip()}", cuerpo[m.start():fin]))
        return out
    partes = re.split(r"(?m)^(#{2,6}\s+.+)$", cuerpo)
    if len(partes) > 2:
        out, titulo = [], "Encabezado"
        for p in partes:
            if re.match(r"#{2,6}\s", p):
                titulo = p.strip("# ").strip()[:80]
            elif p.strip():
                out.append((titulo, p))
        return out
    return [(f"Parte {i // 1500 + 1}", cuerpo[i:i + 1500]) for i in range(0, len(cuerpo), 1500)] or [("Texto", cuerpo)]


def _fecha(x):
    s = str(x)[:10] if x else None
    return None if not s or s in FECHA_INVALIDA else s


def indexar(pais: str, progreso=None) -> dict:
    pais = validar(pais)
    base = carpeta_repo(pais)
    if not base.exists():
        raise FileNotFoundError(f"Primero descargá el país: mcp-legal descargar {pais}")
    db = ruta_db(pais)
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    c.executescript("""
    CREATE TABLE normas(id TEXT PRIMARY KEY, titulo TEXT, rango TEXT, estado TEXT, fecha_publicacion TEXT,
        ultima_reforma TEXT, fuente TEXT, ruta TEXT, jurisdiccion TEXT, text_state TEXT, calidad_reforma TEXT,
        resumen TEXT, veces_modificada TEXT);
    CREATE VIRTUAL TABLE secciones USING fts5(norma UNINDEXED, encabezado, texto, titulo,
        tokenize = "unicode61 remove_diacritics 2");
    """)
    n = s = 0
    for f in sorted(base.rglob("*.md")):
        rel = f.relative_to(base)
        if rel.parts[0].startswith(".") or len(rel.parts) < 2:
            continue
        meta, cuerpo = leer_archivo(f.read_text(encoding="utf-8", errors="ignore"))
        nid = str(meta.get("identifier") or f.stem)
        titulo = str(meta.get("title") or f.stem)
        c.execute("INSERT OR REPLACE INTO normas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            nid, titulo, meta.get("rank"), meta.get("status"), _fecha(meta.get("publication_date")),
            _fecha(meta.get("last_updated")), meta.get("source"), str(rel), meta.get("jurisdiction"),
            meta.get("text_state", "point_in_time"), meta.get("reform_quality"),
            meta.get("texto_resumido") or meta.get("summary"), str(meta.get("times_modified") or "")))
        for enc, txt in secciones(cuerpo):
            c.execute("INSERT INTO secciones VALUES (?,?,?,?)", (nid, enc, txt, titulo))
            s += 1
        n += 1
        if progreso and n % 2000 == 0:
            progreso(n)
    c.commit()
    c.close()
    tmp.replace(db)
    return {"pais": pais, "normas": n, "secciones": s, "indice": str(db)}


def conectar(pais: str) -> sqlite3.Connection | None:
    db = ruta_db(validar(pais))
    if not db.exists():
        return None
    c = sqlite3.connect(db, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c
