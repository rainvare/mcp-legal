"""Cliente mínimo de la API de legalize.dev (opcional, con LEGALIZE_API_KEY gratuita).

Se usa para países que no se descargaron y para el historial de reformas cuando el corpus
local no tiene historial."""
from __future__ import annotations

import os

import httpx

BASE = os.environ.get("LEGALIZE_API_URL", "https://legalize.dev/api/v1")


def disponible() -> bool:
    return bool(os.environ.get("LEGALIZE_API_KEY"))


def _get(ruta: str, **params):
    k = os.environ["LEGALIZE_API_KEY"]
    k = k if k.lower().startswith("bearer ") else f"Bearer {k}"
    r = httpx.get(BASE + ruta, params={k_: v for k_, v in params.items() if v is not None},
                  headers={"Authorization": k}, timeout=30)
    r.raise_for_status()
    return r.json()


def _lista(d):
    for k in ("items", "laws", "results", "data", "commits", "reforms"):
        if isinstance(d, dict) and isinstance(d.get(k), list):
            return d[k]
    return d if isinstance(d, list) else []


def buscar(pais, consulta, limite=10, solo_vigentes=True):
    d = _get(f"/{pais}/laws", q=consulta, per_page=limite, status="in_force" if solo_vigentes else None)
    return [{"pais": pais, "id": x.get("identifier") or x.get("id"), "titulo": x.get("title"), "rango": x.get("rank"),
             "estado": x.get("status"), "publicacion": x.get("publication_date"), "fuente": x.get("source")} for x in _lista(d)]


def leer(pais, norma, articulo=None, max_caracteres=12000):
    d = _get(f"/{pais}/laws/{norma}")
    texto = d.get("content") or d.get("body") or d.get("markdown") or ""
    if articulo:
        from .consultas import extraer_articulo
        texto = extraer_articulo(texto, articulo) or ""
    return {"pais": pais, "id": norma, "titulo": d.get("title"), "estado": d.get("status"), "fuente": d.get("source"),
            "origen": "api legalize.dev", "texto": texto[:max_caracteres]}


def commits(pais, norma):
    return _lista(_get(f"/{pais}/laws/{norma}/commits"))


def a_fecha(pais, norma, fecha):
    return _get(f"/{pais}/laws/{norma}/at", date=fecha)


def diff(pais, norma, fecha_a, fecha_b, articulo=None):
    return _get(f"/{pais}/laws/{norma}/diff", date_a=fecha_a, date_b=fecha_b, article=articulo)
