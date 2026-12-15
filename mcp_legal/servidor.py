"""Servidor MCP de legislación: leyes de más de 30 países, artículo por artículo, con su historia.

Datos del proyecto Legalize (github.com/legalize-dev): cada ley es un archivo Markdown y cada
reforma un commit fechado con su publicación oficial. El servidor trabaja sobre una copia local
indexada (sin clave ni cuota) y, si se define LEGALIZE_API_KEY, usa la API de legalize.dev para
los países que no se descargaron.

    mcp-legal descargar ar es eu [--historial]   # baja e indexa países
    mcp-legal mcp                                # servidor local (stdio)
    mcp-legal mcp --http --port 8000             # servidor remoto, en /mcp
"""
from __future__ import annotations

import argparse
import json
import sys

try:
    from mcp.server.mcpserver import MCPServer as _Servidor
except ImportError:
    from mcp.server.fastmcp import FastMCP as _Servidor

from . import api, consultas, corpus, historia
from .citar import citar
from .paises import PAISES, nombre, validar

INSTRUCCIONES = (
    "Consulta de legislación por país y artículo. Citá siempre norma, artículo, estado (vigente o derogada) y "
    "fuente oficial. Transmití los avisos que devuelven las herramientas (texto ordenado posterior, historial "
    "incompleto, norma derogada). Para hechos pasados usá texto_a_fecha. No es asesoramiento legal: indicá "
    "verificar en la fuente oficial antes de usar un texto en un escrito.")

mcp = _Servidor("mcp-legal", instructions=INSTRUCCIONES)


@mcp.tool()
def paises_disponibles() -> list[dict]:
    """Países con legislación disponible, cuántas normas tiene cada uno y si ya están descargados (con o sin historial)."""
    out = []
    for p, (n, cant) in sorted(PAISES.items(), key=lambda x: -x[1][1]):
        out.append({"codigo": p, "pais": n, "normas_aprox": cant, "descargado": corpus.ruta_db(p).exists(),
                    "historial_local": corpus.tiene_historial(p)})
    return out


@mcp.tool()
def buscar_normas(consulta: str, pais: str = "ar", limite: int = 8, solo_vigentes: bool = True,
                  rango: str | None = None) -> dict:
    """Busca en la legislación de un país por tema o palabras (entre comillas para frases exactas).
    Devuelve las normas con los artículos más relevantes y un fragmento de cada uno.
    `rango` filtra por tipo (ley, decreto, dnu...). Por defecto solo normas vigentes."""
    return consultas.buscar(pais, consulta, limite, solo_vigentes, rango)


@mcp.tool()
def comparar_paises(consulta: str, paises: list[str], por_pais: int = 3) -> dict:
    """Busca el mismo tema en varios países (p. ej. ['ar', 'es', 'uy']) para comparar cómo lo regula cada uno."""
    res, faltan = {}, []
    for p in paises:
        try:
            res[validar(p)] = consultas.buscar(p, consulta, por_pais)["resultados"]
        except FileNotFoundError:
            faltan.append(p)
    return {"consulta": consulta, "resultados": res,
            "sin_datos": [f"{nombre(validar(p))}: descargalo con `mcp-legal descargar {validar(p)}`" for p in faltan]}


@mcp.tool()
def leer_norma(norma: str, pais: str = "ar", articulo: str | None = None) -> dict:
    """Texto de una norma o de un artículo, con sus datos (estado, publicación, fuente) y avisos.
    `norma` acepta el identificador ('LEY-20744', 'DNU-70-2023') o formas comunes ('ley 20744', 'decreto 390/1976')."""
    return consultas.leer(pais, norma, articulo)


@mcp.tool()
def historial_norma(norma: str, pais: str = "ar") -> dict:
    """Versiones de una norma: cada reforma con su fecha oficial y la norma que la modificó."""
    return historia.versiones(pais, norma)


@mcp.tool()
def texto_a_fecha(norma: str, fecha: str, pais: str = "ar", articulo: str | None = None) -> dict:
    """Texto vigente en una fecha (AAAA-MM-DD), de la norma o de un artículo: lo que regía el día del hecho."""
    return historia.texto_a_fecha(pais, norma, fecha, articulo)


@mcp.tool()
def comparar_versiones(norma: str, fecha_desde: str, fecha_hasta: str, pais: str = "ar",
                       articulo: str | None = None) -> dict:
    """Qué cambió en una norma o artículo entre dos fechas (diff)."""
    return historia.diferencias(pais, norma, fecha_desde, fecha_hasta, articulo)


@mcp.tool()
def citar_norma(norma: str, pais: str = "ar", articulo: str | None = None) -> dict:
    """Cita jurídica y cita con fuente y fecha de consulta, más la atribución de los datos."""
    return citar(consultas.leer(pais, norma, articulo), articulo)


def main(argv=None):
    a = argparse.ArgumentParser(prog="mcp-legal")
    sp = a.add_subparsers(dest="cmd", required=True)
    d = sp.add_parser("descargar", help="descarga e indexa países")
    d.add_argument("paises", nargs="+")
    d.add_argument("--historial", action="store_true", help="incluye todas las reformas (más espacio)")
    sp.add_parser("paises", help="lista los países disponibles")
    b = sp.add_parser("buscar")
    b.add_argument("consulta")
    b.add_argument("--pais", default="ar")
    l = sp.add_parser("leer")
    l.add_argument("norma")
    l.add_argument("--pais", default="ar")
    l.add_argument("--articulo")
    m = sp.add_parser("mcp", help="inicia el servidor MCP")
    m.add_argument("--http", action="store_true")
    m.add_argument("--host", default="127.0.0.1")
    m.add_argument("--port", type=int, default=8000)
    x = a.parse_args(argv)
    if x.cmd == "descargar":
        for p in x.paises:
            p = validar(p)
            print(f"Descargando {nombre(p)}…", file=sys.stderr)
            corpus.descargar(p, x.historial)
            print(json.dumps(corpus.indexar(p, lambda n: print(f"  {n} normas", file=sys.stderr)), ensure_ascii=False))
    elif x.cmd == "paises":
        for r in paises_disponibles():
            print(f"{r['codigo']}  {r['pais']:<16} {r['normas_aprox']:>7}  {'descargado' if r['descargado'] else ''}")
    elif x.cmd == "buscar":
        for r in consultas.buscar(x.pais, x.consulta)["resultados"]:
            print(f"{r['id']:<16} {r['titulo'][:60]}  [{r['articulos'][0]['articulo']}]")
    elif x.cmd == "leer":
        r = consultas.leer(x.pais, x.norma, x.articulo)
        print("\n".join(r["avisos"]), "\n", r["texto"])
    elif x.cmd == "mcp":
        if not x.http:
            mcp.run()
            return
        try:
            mcp.run(transport="streamable-http", host=x.host, port=x.port)
        except TypeError:
            mcp.settings.host, mcp.settings.port = x.host, x.port
            mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
