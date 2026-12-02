import re
import unicodedata
from dataclasses import dataclass, field

from app import config
from app.herramienta import extraer_expresion

TIPOS = ("calculo", "conceptual", "patron", "compromiso", "directo")
ACCION = {"calculo": "herramienta", "conceptual": "rag", "patron": "rag", "compromiso": "rag", "directo": "directo"}
PRIORIDAD_EMPATE = ("compromiso", "patron", "conceptual")

PALABRAS_CALCULO = r"disponib|availability|uptime|\bsla\b|\bslo\b|nueves|inactividad|caida|downtime"
NUMERO = r"\d+(?:[.,]\d+)?\s*%|\b0\.\d+"

REGLAS = {
    "compromiso": [
        r"\bvs\b", r"\bversus\b", r"compromis", r"trade.?off", r"ventajas y desventajas", r"desventaja",
        r"pros y contras", r"sacrific", r"a costa de", r"equilibr", r"\bconviene\b", r"vale la pena",
        r"\bimpacto\b", r"\bafecta\b", r"\bperjudic", r"\bcompensa", r"\btensi",
        r"\bse (pierde|gana)\b", r"\bcostos?\b", r"\briesgos?\b", r"^(que|cual) es mejor\b",
    ],
    "patron": [
        r"\b(que|cual) (patron(es)?|estilos?|arquitecturas?|enfoques?|estrategias?)\b",
        r"\b(me|nos) recomienda(s|n)?\b", r"\brecomiendame\b", r"\brecomendarias\b",
        r"\bdeb(o|eria) usar\b", r"\bcomo (migr|desacopl|evit|manej|garantiz|integr)\w*",
        r"\btengo (un|una|que)\b", r"\bnecesito\b", r"\bescenario\b", r"\bme sirve\b",
        r"\bquiero (evitar|que|reducir|aislar|detectar|documentar|integrar)\b",
        r"\bpara mi (caso|sistema|proyecto)\b",
    ],
    "conceptual": [
        r"^(que|cual|cuales) (es|son|significa)\b(?! mejor)", r"\bque es\b(?! mejor)", r"\bdefin",
        r"\bexplica", r"\bpara que sirve", r"\ben que consiste", r"\bdiferencia", r"\bcomo funciona",
        r"\bcuales son\b", r"\bque significa", r"\bse recomienda(n)?\b", r"\bbuenas practicas\b",
        r"\bque (enfoques|tipos|estados|componentes|ventajas|desafios|elementos|pasos|partes)\b",
        r"^cuando\b", r"^que propone\b",
    ],
    "directo": [
        r"^(hola|buenas|buenos dias|buenas tardes|buenas noches|hey|saludos)\b",
        r"^(gracias|muchas gracias|ok|listo|perfecto|adios|chao)\b",
        r"quien eres", r"que puedes hacer", r"^/?ayuda\b", r"como te llamas",
    ],
}

DOMINIO = r"\b(" + "|".join([
    r"arquitect\w*", r"patron\w*", r"estilos?", r"microservic\w*", r"monolit\w*", r"servicios?",
    r"eventos?", r"colas?", r"mensaj\w*", r"cache", r"bases? de datos", r"api", r"gateway",
    r"puerta de enlace", r"escalab\w*", r"disponib\w*", r"confiab\w*", r"fiabilidad", r"resilien\w*",
    r"latencia", r"rendimiento", r"segurid\w*", r"acoplamiento", r"cohesion", r"modular\w*", r"adr",
    r"decision\w*", r"atam", r"atributos?", r"calidad", r"saga", r"cqrs", r"disyuntor", r"circuit",
    r"retry", r"reintent\w*", r"bulkhead", r"estrangul\w*", r"higuera", r"niveles", r"capas?",
    r"anticorrup\w*", r"contra danos", r"nube", r"azure", r"despliegue\w*", r"redundan\w*", r"slo",
    r"sla", r"rto", r"rpo", r"fallas?", r"fallos?", r"error\w*", r"sidecar", r"backend", r"frontend",
    r"transaccion\w*", r"consistencia", r"coherencia", r"replica\w*", r"particion\w*", r"monitore\w*",
    r"observab\w*", r"proxy", r"balanceador\w*", r"iot", r"arquibot", r"rag", r"corpus", r"vectorial",
    r"embeddings?", r"fragment\w*", r"umbral", r"modelo base", r"llm", r"c4", r"uml", r"diagramas?",
    r"software", r"sistemas?", r"carga de trabajo", r"mvc", r"hexagonal", r"singleton", r"worker",
    r"queue", r"activo-(activo|pasivo)", r"desastres", r"dependencias", r"document\w*", r"trafico",
    r"picos", r"postgres\w*", r"mongo\w*", r"sql", r"nosql", r"orquestacion", r"coreografia",
]) + r")\b"


def peso(regla):
    return 2 if regla.startswith("^") else 1


def puntos_por_tipo(coincidencias):
    return {t: sum(peso(r) for r in coincidencias.get(t, [])) for t in PRIORIDAD_EMPATE}


def ganador(puntos):
    return max(PRIORIDAD_EMPATE, key=lambda t: (puntos[t], -PRIORIDAD_EMPATE.index(t)))


@dataclass
class Clasificacion:
    tipo: str
    accion: str
    metodo: str
    coincidencias: dict = field(default_factory=dict)

    def alternativa_rag(self):
        puntos = puntos_por_tipo(self.coincidencias)
        mejor = ganador(puntos)
        return mejor if puntos[mejor] > 0 else None


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.lower().replace("¿", "").replace("¡", "")
    return re.sub(r"\s+", " ", texto).strip()


def clasificar(pregunta):
    texto = normalizar(pregunta)
    coinc = {tipo: [r for r in reglas if re.search(r, texto)] for tipo, reglas in REGLAS.items()}

    if extraer_expresion(pregunta):
        return Clasificacion("calculo", "herramienta", "regla:expresion_topologia", coinc)
    if re.search(PALABRAS_CALCULO, texto) and re.search(NUMERO, texto):
        return Clasificacion("calculo", "herramienta", "regla:palabra_calculo+numero", coinc)

    del_dominio = re.search(DOMINIO, texto) is not None
    puntos = puntos_por_tipo(coinc)
    hay_contenido = any(puntos.values())
    if coinc["directo"] and not hay_contenido:
        return Clasificacion("directo", "directo", "regla:directo", coinc)
    if hay_contenido and not del_dominio:
        return Clasificacion("directo", "directo", "regla:fuera_de_dominio", coinc)
    if hay_contenido:
        tipo = ganador(puntos)
        return Clasificacion(tipo, ACCION[tipo], f"regla:{tipo}", coinc)

    if config.CLASIFICADOR_LLM:
        tipo = clasificar_con_llm(pregunta)
        return Clasificacion(tipo, ACCION[tipo], "llm", coinc)
    if del_dominio:
        return Clasificacion("conceptual", "rag", "defecto:dominio", coinc)
    return Clasificacion("directo", "directo", "defecto:fuera_de_dominio", coinc)


def clasificacion_forzada(tipo):
    if tipo not in TIPOS:
        raise ValueError(f"Tipo desconocido: {tipo}")
    return Clasificacion(tipo, ACCION[tipo], "forzado:usuario", {})


PROMPT_CLASIFICADOR = """Clasifica la pregunta del usuario en UNA de estas etiquetas:
- conceptual: pide definir o explicar un concepto de arquitectura de software.
- patron: pide elegir un estilo o patrón para un caso.
- compromiso: pide evaluar ventajas, desventajas o compromisos entre atributos de calidad.
- calculo: pide calcular disponibilidad de componentes en serie, paralelo o con redundancia.
- directo: saludo, agradecimiento o algo que no es de arquitectura de software.
Responde solo con la etiqueta, sin explicación."""


def clasificar_con_llm(pregunta):
    from app import llm
    try:
        salida = llm.chat([{"role": "system", "content": PROMPT_CLASIFICADOR}, {"role": "user", "content": pregunta}],
                          modelo=config.CLASIF_MODELO, base_url=config.CLASIF_BASE_URL,
                          api_key=config.CLASIF_API_KEY, temperatura=0, max_tokens=5)
    except llm.ErrorLLM:
        return "conceptual"
    etiqueta = normalizar(salida).split()[0] if salida.strip() else ""
    return etiqueta if etiqueta in TIPOS else "conceptual"
