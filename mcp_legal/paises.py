"""Países con legislación publicada por el proyecto Legalize (github.com/legalize-dev).

Cada país es un repositorio git: una ley por archivo Markdown con frontmatter YAML y una
reforma por commit, fechado con la publicación oficial. Cifras aproximadas según el README
del proyecto; la unidad varía por país (normas, leyes, actos, secciones).
"""
PAISES = {
    "pt": ("Portugal", 109411), "it": ("Italia", 86518), "co": ("Colombia", 71900), "us": ("Estados Unidos", 59765),
    "dk": ("Dinamarca", 45400), "pl": ("Polonia", 34115), "ar": ("Argentina", 30500), "at": ("Austria", 21832),
    "nl": ("Países Bajos", 20416), "lu": ("Luxemburgo", 19724), "cz": ("Chequia", 18340), "be": ("Bélgica", 17742),
    "eu": ("Unión Europea", 15784), "lv": ("Letonia", 15088), "lt": ("Lituania", 14945), "es": ("España", 12241),
    "uy": ("Uruguay", 10155), "se": ("Suecia", 8942), "gr": ("Grecia", 6803), "cl": ("Chile", 6401),
    "ch": ("Suiza", 5789), "de": ("Alemania", 5729), "ie": ("Irlanda", 4021), "fi": ("Finlandia", 4007),
    "uk": ("Reino Unido", 3970), "ad": ("Andorra", 3545), "li": ("Liechtenstein", 3504), "ee": ("Estonia", 1597),
    "no": ("Noruega", 779), "sk": ("Eslovaquia", 300), "fr": ("Francia", 83),
}
ORG = "legalize-dev"


def repo(pais: str) -> str:
    return f"https://github.com/{ORG}/legalize-{pais}"


def nombre(pais: str) -> str:
    return PAISES.get(pais, (pais.upper(), 0))[0]


def validar(pais: str) -> str:
    p = pais.strip().lower()
    alias = {"gb": "uk", "argentina": "ar", "españa": "es", "espana": "es", "chile": "cl", "uruguay": "uy",
             "colombia": "co", "méxico": "mx", "mexico": "mx", "ue": "eu", "usa": "us", "eeuu": "us"}
    p = alias.get(p, p)
    if p not in PAISES:
        raise ValueError(f"País sin corpus en Legalize: {pais}. Disponibles: {', '.join(sorted(PAISES))}")
    return p
