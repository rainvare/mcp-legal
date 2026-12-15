# mcp-legal

Servidor MCP de legislación para el asistente de IA de un estudio jurídico. Cubre más de 30 países y
trabaja artículo por artículo: busca por tema, lee normas y artículos, muestra el texto vigente a la
fecha del hecho, compara versiones y países y arma citas listas para usar.

Los datos vienen del proyecto [Legalize](https://github.com/legalize-dev/legalize): cada ley es un
archivo Markdown y cada reforma es un commit con la fecha de su publicación oficial.

## Herramientas

| Herramienta | Para qué |
|---|---|
| `paises_disponibles()` | Los 31 países, cuántas normas tiene cada uno y si ya están descargados |
| `buscar_normas(consulta, pais)` | Normas y artículos más relevantes, con fragmento resaltado; por defecto solo vigentes |
| `comparar_paises(consulta, paises)` | El mismo tema en varios países, para derecho comparado |
| `leer_norma(norma, pais, articulo?)` | Texto completo o de un artículo, con estado, publicación, fuente y avisos |
| `historial_norma(norma, pais)` | Cada versión con su fecha oficial y la norma que la modificó |
| `texto_a_fecha(norma, fecha, pais, articulo?)` | Lo que decía la norma el día del hecho |
| `comparar_versiones(norma, desde, hasta, pais, articulo?)` | Qué cambió entre dos fechas |
| `citar_norma(norma, pais, articulo?)` | Cita jurídica, cita con fuente y fecha de consulta, y atribución |

`norma` acepta el identificador (`LEY-20744`, `DNU-70-2023`, `UY-ley-18600`) o formas habituales
(`ley 20744`, `ley 20.744`, `decreto 390/1976`, `ley 18600`).

## Avisos que el asistente siempre transmite

- **Norma derogada o anulada.**
- **Texto ordenado posterior.** Ejemplo: el art. 245 de la Ley 20.744 en su texto original de 1974 no
  es la indemnización por despido. Esa numeración está en el texto ordenado del Decreto 390/76, y la
  herramienta lo avisa.
- **Historial incompleto.** Legalize marca qué tan fiel es la reconstrucción de las reformas de cada
  norma. Cuando es parcial, o tiene pocas versiones, el resultado lo dice.
- **Texto original sin reformas incorporadas**, en los países que publican así.

No es asesoramiento legal. Antes de usar un texto en un escrito, verificalo en la fuente oficial que
acompaña cada resultado.

## Instalación y datos

```bash
pip install -e .
mcp-legal descargar ar uy es            # texto vigente: búsqueda e índice por artículo
mcp-legal descargar ar --historial      # además todas las reformas (texto a fecha y diferencias)
mcp-legal paises
mcp-legal buscar "indemnización por despido" --pais ar
```

| País | Normas | Descarga sin historial | Índice | Con historial |
|---|---|---|---|---|
| Argentina | 31.326 | ~440 MB | ~460 MB, 40 s | +270 MB |
| Uruguay | 10.155 | ~80 MB | ~70 MB, 12 s | no medido |

Los datos quedan en `~/.mcp-legal` (se cambia con `MCP_LEGAL_DATOS`). Para actualizar un país, se vuelve
a ejecutar `mcp-legal descargar <país>`.

**Sin descargar nada:** con una clave gratuita de [legalize.dev](https://legalize.dev/api) en
`LEGALIZE_API_KEY`, el servidor consulta su API para los países que no están en la base local.

## Servidor MCP

```bash
mcp-legal mcp                                  # local (stdio)
mcp-legal mcp --http --host 0.0.0.0 --port 8000  # remoto: http://servidor:8000/mcp
```

```json
{"mcpServers": {"legal": {"command": "mcp-legal", "args": ["mcp"]}}}
```

Para un estudio jurídico, conviene un servidor remoto con los países descargados una vez y conectado
al asistente de todo el equipo, detrás de un proxy con autenticación.

## Licencias de los datos

Cada país publica bajo su propia licencia. Argentina: Ministerio de Justicia (SAIJ/InfoLEG), CC-BY 4.0,
con atribución obligatoria; `citar_norma` la incluye. El software de este repositorio es propietario.

## Pruebas

```bash
pip install -e ".[dev]" && pytest
```
