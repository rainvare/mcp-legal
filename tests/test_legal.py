import subprocess
import textwrap

import pytest

from mcp_legal import consultas, corpus, historia
from mcp_legal.citar import citar, numero_legible
from mcp_legal.corpus import RX_ARTICULO, secciones

LEY = textwrap.dedent("""\
    ---
    title: "LEY DE PRUEBA"
    identifier: "LEY-12345"
    country: "ar"
    rank: "ley"
    publication_date: "2001-05-10"
    last_updated: "1900-01-01"
    status: "in_force"
    source: "https://ejemplo.gob.ar/12345"
    ---
    # LEY DE PRUEBA

    **ARTICULO 1º**— Del contrato de locación. El plazo mínimo es de dos años.

    ###### Art. 2. — Indemnización por despido sin justa causa equivalente a un mes por año.

    ARTICULO 14 bis.- Derechos del trabajador.
    """)
TO = textwrap.dedent("""\
    ---
    title: "TEXTO ORDENADO"
    identifier: "DEC-9-2002"
    country: "ar"
    rank: "decreto"
    status: "in_force"
    source: "https://ejemplo.gob.ar/9"
    texto_resumido: "APRUEBASE EL TEXTO ORDENADO DE LA LEY N° 12.345"
    ---
    ARTICULO 1 - Texto ordenado.
    """)


@pytest.fixture
def corpus_falso(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, "DATOS", tmp_path)
    repo = tmp_path / "repos" / "ar"
    (repo / "ar").mkdir(parents=True)
    g = lambda *a, **kw: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, **kw)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    (repo / "ar" / "LEY-12345.md").write_text(LEY.replace("dos años", "un año"))
    g("add", "-A")
    g("commit", "-q", "-m", "[bootstrap] LEY DE PRUEBA\n\nSource-Id: 1\nSource-Date: 2001-05-10\nNorm-Id: LEY-12345")
    (repo / "ar" / "LEY-12345.md").write_text(LEY)
    (repo / "ar" / "DEC-9-2002.md").write_text(TO)
    g("add", "-A")
    g("commit", "-q", "-m", "[reform] LEY DE PRUEBA — art. 1\n\nSource-Id: 777\nSource-Date: 2020-07-01\nNorm-Id: LEY-12345")
    corpus.indexar("ar")
    return repo


def test_articulos_y_secciones():
    assert [m.group(2) for m in RX_ARTICULO.finditer(LEY)] == ["1", "2", "14 bis"]
    assert [s[0] for s in secciones(LEY)][-3:] == ["Artículo 1", "Artículo 2", "Artículo 14 bis"]


def test_buscar_leer_y_avisos(corpus_falso):
    r = consultas.buscar("ar", "despido justa causa")
    assert r["resultados"][0]["id"] == "LEY-12345" and r["resultados"][0]["articulos"][0]["articulo"] == "Artículo 2"
    d = consultas.leer("ar", "ley 12.345", "14 bis")
    assert "Derechos del trabajador" in d["texto"]
    assert any("texto ordenado" in a for a in d["avisos"]) and d["textos_ordenados"] == ["DEC-9-2002"]
    assert d["ultima_reforma"] is None  # 1900-01-01 es un marcador, no una fecha


def test_texto_a_fecha_y_diferencias(corpus_falso):
    assert historia.tiene_historial("ar")
    v = historia.versiones("ar", "LEY-12345")
    assert [x["fecha"] for x in v["versiones"]] == ["2001-05-10", "2020-07-01"] and v["versiones"][1]["modificada_por"] == "777"
    assert "un año" in historia.texto_a_fecha("ar", "LEY-12345", "2010-01-01", "1")["texto"]
    assert "dos años" in historia.texto_a_fecha("ar", "LEY-12345", "2021-01-01", "1")["texto"]
    assert historia.texto_a_fecha("ar", "LEY-12345", "1990-01-01")["texto"] is None
    d = historia.diferencias("ar", "LEY-12345", "2010-01-01", "2021-01-01", "1")
    assert "-" in d["diff"] and "+" in d["diff"] and not d["sin_cambios"]


def test_citas():
    assert numero_legible("LEY-20744") == "Ley 20.744"
    assert numero_legible("DEC-390-1976") == "Decreto 390/76"
    assert numero_legible("UY-ley-18600") == "Ley 18.600"
    c = citar({"pais": "ar", "id": "LEY-25506", "titulo": "FIRMA DIGITAL", "publicacion": "2001-12-14",
               "fuente": "https://x", "estado": "vigente"}, "3")
    assert c["cita_juridica"] == "Ley 25.506, art. 3, «Firma digital» (B.O. 2001-12-14)."
    assert "CC-BY 4.0" in c["atribucion"]


def test_pais_sin_datos(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, "DATOS", tmp_path)
    monkeypatch.delenv("LEGALIZE_API_KEY", raising=False)
    with pytest.raises(FileNotFoundError, match="mcp-legal descargar es"):
        consultas.buscar("es", "contrato")
    with pytest.raises(ValueError):
        consultas.buscar("zz", "contrato")
