"""Búsqueda y lectura de normas sobre el índice local, con la API de legalize.dev como respaldo."""
from __future__ import annotations

import re
import unicodedata

from . import api
from .corpus import RX_ARTICULO, carpeta_repo, conectar, leer_archivo
from .paises import nombre, validar

ESTADOS = {"in_force": "vigente", "repealed": "derogada", "partially_repealed": "derogada parcialmente",
           "annulled": "anulada", "expired": "caducada"}
VACIAS = set("""de la el los las del en y a o que por con para se un una al lo su sus es como sobre entre sin
son ser ley leyes norma normas articulo artículo cual cuales cuando donde qué que hay puede debe""".split())


def _plano(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def consulta_fts(q: str, modo: str = "AND") -> str:
    q = q.strip()
    frases = re.findall(r'"([^"]+)"', q)
    resto = re.sub(r'"[^"]+"', " ", q)
    pal = [w for w in re.findall(r"\w+", _plano(resto)) if w not in VACIAS and len(w) > 1]
    terms = [f'"{f}"' for f in frases] + [f'"{w}"*' if len(w) > 4 else f'"{w}"' for w in pal]
    return f" {modo} ".join(terms)


def _avisos(r) -> list[str]:
    a = []
    if r["estado"] and r["estado"] != "in_force":
        a.append(f"La norma figura como {ESTADOS.get(r['estado'], r['estado'])}.")
    if r["text_state"] == "as_enacted":
        a.append("Texto original sin las reformas incorporadas: revisá el historial.")
    if r["text_state"] == "current":
        a.append("Texto consolidado vigente según la fuente.")
    if r["calidad_reforma"] in ("partial", "bootstrap-only"):
        a.append("La reconstrucción del historial de reformas es parcial: confirmá en la fuente oficial.")
    return a


def norma_dict(r, pais) -> dict:
    return {"pais": pais, "id": r["id"], "titulo": r["titulo"], "rango": r["rango"],
            "estado": ESTADOS.get(r["estado"], r["estado"]), "publicacion": r["fecha_publicacion"],
            "ultima_reforma": r["ultima_reforma"], "fuente": r["fuente"], "resumen": r["resumen"],
            "avisos": _avisos(r)}


def buscar(pais: str, consulta: str, limite: int = 10, solo_vigentes: bool = True, rango: str | None = None) -> dict:
    pais = validar(pais)
    c = conectar(pais)
    if c is None:
        if api.disponible():
            return {"pais": pais, "origen": "api legalize.dev", "resultados": api.buscar(pais, consulta, limite, solo_vigentes)}
        raise FileNotFoundError(f"{nombre(pais)} no está descargado. Ejecutá `mcp-legal descargar {pais}` "
                                "o definí LEGALIZE_API_KEY para consultar la API de legalize.dev.")
    filtros, params = [], []
    if solo_vigentes:
        filtros.append("n.estado = 'in_force'")
    if rango:
        filtros.append("lower(n.rango) LIKE ?")
        params.append(f"%{rango.lower()}%")
    where = (" AND " + " AND ".join(filtros)) if filtros else ""
    q = consulta_fts(consulta, "OR")
    if not q:
        return {"pais": pais, "origen": "índice local", "consulta": consulta, "resultados": []}
    sql = f"""SELECT s.norma, s.encabezado, s.texto AS cuerpo, snippet(secciones, 2, '«', '»', ' … ', 28) AS frag,
              bm25(secciones, 0, 2.0, 1.0, 3.0) AS score, n.*
              FROM secciones s JOIN normas n ON n.id = s.norma
              WHERE secciones MATCH ?{where} ORDER BY score LIMIT ?"""
    pool = c.execute(sql, [q, *params, max(200, limite * 25)]).fetchall()
    terminos = [t.strip('"*') for t in re.findall(r'"[^"]+"\*?', q)]

    def cobertura(f):
        t = _plano(f["cuerpo"][:6000] + " " + f["titulo"])
        return sum(1 for w in terminos if w in t) / max(1, len(terminos))

    filas = sorted(pool, key=lambda f: (-round(cobertura(f), 2), f["score"]))
    vistos, res = {}, []
    for f in filas:
        k = f["norma"]
        if k in vistos:
            if len(vistos[k]["articulos"]) < 3:
                vistos[k]["articulos"].append({"articulo": f["encabezado"], "fragmento": f["frag"]})
            continue
        d = norma_dict(f, pais)
        d["articulos"] = [{"articulo": f["encabezado"], "fragmento": f["frag"]}]
        vistos[k] = d
        res.append(d)
        if len(res) >= limite:
            break
    return {"pais": pais, "origen": "índice local", "consulta": consulta, "resultados": res}


def _normalizar_id(c, nid: str) -> str | None:
    r = c.execute("SELECT id FROM normas WHERE id = ?", (nid,)).fetchone()
    if r:
        return r["id"]
    m = re.match(r"^\s*(ley|decreto|dnu|dec|dl)?\s*n?[°º.]?\s*([\d.]+)(?:[/-](\d{2,4}))?\s*$", nid.lower())
    if m:
        num = m.group(2).replace(".", "")
        pref = {"ley": "LEY", "decreto": "DEC", "dec": "DEC", "dnu": "DNU", "dl": "DL"}.get(m.group(1) or "ley")
        cand = f"{pref}-{num}" + (f"-{m.group(3)}" if m.group(3) else "")
        r = c.execute("SELECT id FROM normas WHERE id = ? OR id LIKE ?", (cand, cand + "-%")).fetchone()
        if r:
            return r["id"]
    r = c.execute("SELECT id FROM normas WHERE upper(id) = upper(?) OR titulo LIKE ? LIMIT 1", (nid, f"%{nid}%")).fetchone()
    if r:
        return r["id"]
    # forma genérica para otros países: «ley 18600» → UY-ley-18600, «Ley 39/2015» → id con 39 y 2015
    nums = re.findall(r"\d+", nid)
    tipo = (re.match(r"\s*([a-záéíóú]+)", nid.lower()) or [None, ""])[1]
    if nums:
        cand = c.execute("SELECT id, titulo FROM normas WHERE " + " AND ".join(["(id LIKE ? OR titulo LIKE ?)"] * len(nums)),
                         [x for n in nums for x in (f"%{n}%", f"%{n}%")]).fetchall()
        cand = [f for f in cand if all(re.search(rf"(?<!\d){n}(?!\d)", f["id"] + " " + f["titulo"]) for n in nums)]
        if tipo:
            cand.sort(key=lambda f: (tipo not in (f["id"] + " " + f["titulo"]).lower(), len(f["id"])))
        if cand:
            return cand[0]["id"]
    return None


def textos_ordenados(c, nid: str) -> list[str]:
    """Normas que aprueban un texto ordenado de esta ley (p. ej. Ley 20.744 → Decreto 390/76)."""
    m = re.search(r"(\d{4,6})", nid)
    if not m or not nid.upper().startswith("LEY"):
        return []
    n = m.group(1)
    con_punto = f"{n[:-3]}.{n[-3:]}" if len(n) > 3 else n
    filas = c.execute("""SELECT id, resumen FROM normas WHERE id != ? AND estado = 'in_force'
                         AND upper(coalesce(resumen,'')) LIKE '%TEXTO ORDENADO%' AND (resumen LIKE ? OR resumen LIKE ?)""",
                      (nid, f"%{con_punto}%", f"%{n} %")).fetchall()
    rx = re.compile(r"APRU[EÉ]BA(SE|NSE)?\s+(EL\s+)?TEXTO\s+ORDENADO", re.I)
    return [f["id"] for f in filas if rx.search(f["resumen"] or "")]


def extraer_articulo(cuerpo: str, articulo: str) -> str | None:
    art = re.sub(r"\s+", " ", str(articulo).lower().replace("art.", "").replace("artículo", "").replace("articulo", "")).strip()
    marcas = list(RX_ARTICULO.finditer(cuerpo))
    for i, m in enumerate(marcas):
        if re.sub(r"\s+", " ", m.group(2).lower()) == art:
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(cuerpo)
            return cuerpo[m.start():fin].strip()
    return None


def leer(pais: str, norma: str, articulo: str | None = None, max_caracteres: int = 12000) -> dict:
    pais = validar(pais)
    c = conectar(pais)
    if c is None:
        if api.disponible():
            return api.leer(pais, norma, articulo, max_caracteres)
        raise FileNotFoundError(f"{nombre(pais)} no está descargado (mcp-legal descargar {pais}) ni hay LEGALIZE_API_KEY.")
    nid = _normalizar_id(c, norma)
    if not nid:
        raise ValueError(f"No encontré la norma «{norma}» en {nombre(pais)}. Probá con buscar_normas.")
    r = c.execute("SELECT * FROM normas WHERE id = ?", (nid,)).fetchone()
    _, cuerpo = leer_archivo((carpeta_repo(pais) / r["ruta"]).read_text(encoding="utf-8", errors="ignore"))
    d = norma_dict(r, pais)
    to = textos_ordenados(c, nid)
    if to:
        d["avisos"].insert(0, f"Existe un texto ordenado posterior ({', '.join(to)}): la numeración y el texto vigentes "
                              "suelen estar ahí. Verificá el artículo en ese texto.")
        d["textos_ordenados"] = to
    if articulo:
        t = extraer_articulo(cuerpo, articulo)
        if t is None:
            raise ValueError(f"No encontré el artículo {articulo} en {nid}.")
        d["articulo"], d["texto"] = str(articulo), t
    else:
        d["texto"] = cuerpo if len(cuerpo) <= max_caracteres else cuerpo[:max_caracteres] + \
            f"\n\n[… texto recortado: {len(cuerpo):,} caracteres en total. Pedí un artículo puntual.]"
        d["articulos"] = [m.group(2) for m in RX_ARTICULO.finditer(cuerpo)][:400]
    return d
