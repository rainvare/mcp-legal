"""Citas listas para usar y atribución de la fuente."""
from __future__ import annotations

import re
from datetime import date

from .paises import nombre

RANGOS = {"ley": "Ley", "decreto": "Decreto", "dnu": "Decreto de Necesidad y Urgencia", "law": "Ley",
          "constitucion": "Constitución", "codigo": "Código"}
ATRIBUCION = {"ar": "Datos: Ministerio de Justicia de la República Argentina (SAIJ/InfoLEG), CC-BY 4.0, vía Legalize."}


def numero_legible(nid: str) -> str:
    g = re.match(r"^(?:[A-Z]{2}-)?(ley|decreto-ley|decreto)-(\d+)(?:-(\d{4}))?$", nid, re.I)
    if g and not nid.isupper():
        t = {"ley": "Ley", "decreto": "Decreto", "decreto-ley": "Decreto-ley"}[g.group(1).lower()]
        n = f"{int(g.group(2)):,}".replace(",", ".")
        return f"{t} {n}" + (f"/{g.group(3)}" if g.group(3) else "")
    m = re.match(r"^(LEY|DEC|DNU|DL)-(\d+)(?:-(\d{4}))?$", nid)
    if not m:
        return nid
    tipo, n, anio = m.groups()
    n = f"{int(n):,}".replace(",", ".") if tipo == "LEY" else n
    t = {"LEY": "Ley", "DEC": "Decreto", "DNU": "DNU", "DL": "Decreto-ley"}[tipo]
    return f"{t} {n}" + (f"/{anio[2:]}" if anio else "")


def citar(norma: dict, articulo: str | None = None) -> dict:
    pais = norma["pais"]
    base = numero_legible(norma["id"])
    titulo = (norma.get("titulo") or "").strip()
    titulo = re.sub(r"^(Ley|Decreto(?: Ley)?)\s+N[º°]\s*\d+\s*-\s*", "", titulo)
    titulo = titulo[:1].upper() + titulo[1:].lower() if titulo.isupper() else titulo
    art = f", art. {articulo}" if articulo else ""
    pub = f" (B.O. {norma['publicacion']})" if norma.get("publicacion") else ""
    hoy = date.today().isoformat()
    return {
        "cita_juridica": f"{base}{art}, «{titulo}»{pub}.",
        "cita_con_fuente": f"{base}{art}, «{titulo}». {nombre(pais)}. Recuperado el {hoy} de {norma.get('fuente') or 'fuente oficial'}.",
        "estado": norma.get("estado"),
        "atribucion": ATRIBUCION.get(pais, f"Datos: fuente oficial de {nombre(pais)}, vía Legalize (github.com/legalize-dev)."),
    }
