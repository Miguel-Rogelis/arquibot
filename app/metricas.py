import re

from app.prompts import citas_en

ETIQUETAS = {
    "conceptual": ["Definición", "Puntos clave", "En resumen"],
    "patron": ["Recomendación", "Por qué encaja", "Cuidado con"],
    "compromiso": ["Compromiso", "Se gana", "Se sacrifica", "Recomendación"],
    "calculo": ["Resultado", "Cálculo", "Puntos únicos de falla", "Interpretación"],
}
CON_VINETAS = {"conceptual": "Puntos clave", "patron": "Por qué encaja", "compromiso": "Se gana", "calculo": "Cálculo"}
PALABRAS_MIN, PALABRAS_MAX = 60, 300


def posicion(texto, etiqueta):
    m = re.search(r"\*\*" + re.escape(etiqueta) + r"\s*:?\s*\*\*\s*:?", texto, re.IGNORECASE)
    return m.start() if m else -1


def formato(texto, tipo):
    if tipo not in ETIQUETAS:
        return None
    return int(all(posicion(texto, e) >= 0 for e in ETIQUETAS[tipo]))


def estructura(texto, tipo):
    if tipo not in ETIQUETAS:
        return None
    posiciones = [posicion(texto, e) for e in ETIQUETAS[tipo]]
    en_orden = all(p >= 0 for p in posiciones) and posiciones == sorted(posiciones)
    inicio = posicion(texto, CON_VINETAS[tipo])
    con_vinetas = inicio >= 0 and re.search(r"^\s*[-•*] ", texto[inicio:], re.MULTILINE) is not None
    palabras = len(re.findall(r"\w+", texto))
    return int(en_orden and con_vinetas and PALABRAS_MIN <= palabras <= PALABRAS_MAX)


def uso_herramienta(texto, disponibilidad):
    if disponibilidad is None:
        return None
    valor = disponibilidad * 100
    for decimales in (4, 3, 2):
        cifra = f"{valor:.{decimales}f}"
        if cifra in texto or cifra.replace(".", ",") in texto:
            return 1
    return 0


def citacion(texto, n_fragmentos):
    if n_fragmentos == 0:
        return None
    citas = citas_en(texto)
    return int(bool(citas) and all(1 <= c <= n_fragmentos for c in citas))


def evaluar(texto, tipo, n_fragmentos=0, disponibilidad=None):
    m = {"formato": formato(texto, tipo), "estructura": estructura(texto, tipo),
         "herramienta": uso_herramienta(texto, disponibilidad), "citacion": citacion(texto, n_fragmentos)}
    aplican = [v for v in m.values() if v is not None]
    m["puntaje"] = round(sum(aplican) / len(aplican), 3) if aplican else None
    return m
