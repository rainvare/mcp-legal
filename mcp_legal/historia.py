"""Historial de reformas, texto vigente a una fecha y diferencias entre versiones.

Fuente, en orden: el clon local con historial (`mcp-legal descargar <pais> --historial`) o la
API de legalize.dev (LEGALIZE_API_KEY). Cada commit de Legalize es una versión publicada,
con la fecha oficial en el trailer `Source-Date` y la norma modificatoria en `Source-Id`.
"""
from __future__ import annotations

import difflib
import re
import subprocess

from . import api
from .consultas import extraer_articulo
from .corpus import carpeta_repo, conectar, leer_archivo, tiene_historial
from .consultas import _normalizar_id
from .paises import nombre, validar

SEP = "\x1e"


def _git(pais, *args) -> str:
    r = subprocess.run(["git", "-C", str(carpeta_repo(pais)), *args], capture_output=True, text=True, check=True)
    return r.stdout


def _ruta(pais, norma) -> tuple[str, str]:
    c = conectar(pais)
    nid = _normalizar_id(c, norma) if c else None
    if not nid:
        raise ValueError(f"No encontré la norma «{norma}» en {nombre(pais)}.")
    return nid, c.execute("SELECT ruta FROM normas WHERE id = ?", (nid,)).fetchone()["ruta"]


def _trailer(cuerpo: str, clave: str) -> str | None:
    m = re.search(rf"^{clave}:\s*(.+)$", cuerpo, re.M)
    return m.group(1).strip() if m else None


def versiones(pais: str, norma: str) -> dict:
    """Lista de versiones de una norma: fecha oficial, tipo (original, reforma, derogación) y norma que la modificó."""
    pais = validar(pais)
    if tiene_historial(pais):
        nid, ruta = _ruta(pais, norma)
        out = _git(pais, "log", "--follow", f"--format=%H{SEP}%s{SEP}%b{SEP}%x00", "--", ruta)
        vs = []
        for bloque in out.split("\x00"):
            partes = bloque.strip().split(SEP)
            if len(partes) < 3:
                continue
            sha, asunto, cuerpo = partes[0], partes[1], partes[2]
            tipo = (re.match(r"\[(\w[\w-]*)\]", asunto) or [None, "cambio"])[1]
            fecha = _trailer(cuerpo, "Source-Date")
            fecha = None if not fecha or fecha[:4] in ("1900", "1970") else fecha
            vs.append({"sha": sha, "fecha": fecha, "tipo": tipo,
                       "modificada_por": _trailer(cuerpo, "Source-Id"), "descripcion": re.sub(r"^\[[^\]]+\]\s*", "", asunto)})
        vs.sort(key=lambda v: v["fecha"] or "")
        cal = conectar(pais).execute("SELECT calidad_reforma FROM normas WHERE id = ?", (nid,)).fetchone()[0]
        avisos = []
        if cal in ("partial", "bootstrap-only") or len(vs) <= 2:
            avisos.append("El historial publicado de esta norma puede estar incompleto (reconstrucción "
                          f"{'parcial' if cal == 'partial' else 'solo con el texto inicial' if cal == 'bootstrap-only' else 'con pocas versiones'}). "
                          "Para una fecha concreta, confirmá con la fuente oficial y las normas modificatorias.")
        return {"pais": pais, "id": nid, "origen": "historial local", "calidad": cal, "avisos": avisos, "versiones": vs}
    if api.disponible():
        cs = api.commits(pais, norma)
        return {"pais": pais, "id": norma, "origen": "api legalize.dev", "versiones": [
            {"sha": x.get("sha"), "fecha": x.get("source_date") or x.get("date"), "tipo": x.get("type"),
             "modificada_por": x.get("source_id"), "descripcion": x.get("message") or x.get("title")} for x in cs]}
    raise RuntimeError(f"No hay historial de {nombre(pais)}: descargalo con `mcp-legal descargar {pais} --historial` "
                       "o definí LEGALIZE_API_KEY.")


def texto_a_fecha(pais: str, norma: str, fecha: str, articulo: str | None = None) -> dict:
    """Texto de la norma (o de un artículo) tal como estaba vigente en una fecha: útil para la fecha del hecho."""
    pais = validar(pais)
    if not tiene_historial(pais) and api.disponible():
        d = api.a_fecha(pais, norma, fecha)
        t = d.get("content") or d.get("body") or ""
        return {"pais": pais, "id": norma, "fecha": fecha, "origen": "api legalize.dev",
                "texto": (extraer_articulo(t, articulo) if articulo else t) or ""}
    v = versiones(pais, norma)
    previas = [x for x in v["versiones"] if x["fecha"] and x["fecha"] <= fecha]
    if not previas:
        return {"pais": pais, "id": v["id"], "fecha": fecha, "texto": None,
                "mensaje": f"La norma no existía todavía en esa fecha (primera versión: {v['versiones'][0]['fecha'] if v['versiones'] else 'desconocida'})."}
    ver = previas[-1]
    _, ruta = _ruta(pais, norma)
    _, cuerpo = leer_archivo(_git(pais, "show", f"{ver['sha']}:{ruta}"))
    texto = extraer_articulo(cuerpo, articulo) if articulo else cuerpo
    return {"pais": pais, "id": v["id"], "fecha": fecha, "version_del": ver["fecha"], "version": ver, "avisos": v.get("avisos", []),
            "texto": texto if texto is not None else None,
            "mensaje": None if texto is not None else f"El artículo {articulo} no existía en esa versión."}


def diferencias(pais: str, norma: str, fecha_a: str, fecha_b: str, articulo: str | None = None) -> dict:
    """Qué cambió entre dos fechas (todo el texto o un artículo), en formato diff."""
    pais = validar(pais)
    if not tiene_historial(pais) and api.disponible():
        return {"pais": pais, "id": norma, "origen": "api legalize.dev", "diff": api.diff(pais, norma, fecha_a, fecha_b, articulo)}
    a = texto_a_fecha(pais, norma, fecha_a, articulo)
    b = texto_a_fecha(pais, norma, fecha_b, articulo)
    d = "\n".join(difflib.unified_diff((a["texto"] or "").splitlines(), (b["texto"] or "").splitlines(),
                                       fromfile=f"vigente al {fecha_a}", tofile=f"vigente al {fecha_b}", lineterm="", n=1))
    return {"pais": pais, "id": a["id"], "desde": a.get("version_del"), "hasta": b.get("version_del"), "avisos": a.get("avisos", []),
            "sin_cambios": not d, "diff": d or "Sin cambios entre esas fechas."}
