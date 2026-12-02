import re
from dataclasses import dataclass, field

from app import config, llm, rag
from app.clasificador import clasificacion_forzada, clasificar, normalizar
from app.herramienta import AYUDA_FORMATO, ErrorEntrada, calcular_disponibilidad, extraer_expresion
from app.prompts import construir_mensajes, formatear_fuentes
from app.trazas import Traza

AYUDA = ("Hola, soy ArquiBot. Respondo preguntas de Arquitectura de Software con fuentes "
         "(estilos, patrones, atributos de calidad, ADR) y calculo disponibilidad compuesta.\n\n"
         "Ejemplos:\n"
         "• ¿Qué es el patrón Circuit Breaker?\n"
         "• ¿Qué patrón uso para migrar un monolito poco a poco?\n"
         "• ¿Qué se sacrifica al agregar redundancia activa-activa?\n"
         "• serie(lb=99.99%, web=paralelo(99.5%, 99.5%), db=99.95%)\n\n"
         "Si me equivoco de camino: /corregir rag | calc | directo")
SALUDO = re.compile(r"^(hola|buenas|buenos dias|hey|saludos|/start|/ayuda|ayuda|quien eres|que puedes hacer)\b")
SIN_CORPUS = ("No encontré información suficiente en el corpus para responder eso con fuentes. "
              "Prueba a reformular la pregunta o pregúntame por estilos, patrones, confiabilidad o ADR.")
PROMPT_TRADUCIR = ("Convierte la descripción en una expresión con este formato y responde SOLO la expresión:\n"
                   "serie(a, b), paralelo(a, b), kden(k, n, a). Usa porcentajes con %.\n"
                   "Ejemplo: 'dos servidores web de 99% en paralelo detrás de un balanceador de 99.99%' → "
                   "serie(99.99%, paralelo(99%, 99%))")


@dataclass
class Preparacion:
    pregunta: str
    tipo: str
    accion: str
    mensajes: list = field(default_factory=list)
    fragmentos: list = field(default_factory=list)
    herramienta: object = None
    respuesta_fija: str | None = None


class Agente:
    def __init__(self, modelo=None, banco=None):
        self.modelo = modelo or config.LLM_MODELO
        self.banco = banco
        if self.banco is None and config.FEWSHOT_ACTIVO:
            from app.fewshot import BancoEjemplos
            self.banco = BancoEjemplos()

    def preparar(self, pregunta, traza, forzar=None):
        clasif = clasificacion_forzada(forzar) if forzar else clasificar(pregunta)
        traza.paso("clasificacion", tipo=clasif.tipo, accion=clasif.accion, metodo=clasif.metodo,
                   reglas={t: r for t, r in clasif.coincidencias.items() if r})
        if clasif.accion == "herramienta":
            return self.preparar_calculo(pregunta, clasif, traza)
        if clasif.accion == "rag":
            return self.preparar_rag(pregunta, clasif.tipo, traza)
        return self.preparar_directo(pregunta, traza)

    def preparar_calculo(self, pregunta, clasif, traza):
        expresion = extraer_expresion(pregunta)
        if expresion is None and config.CLASIFICADOR_LLM:
            expresion = self.traducir_topologia(pregunta, traza)
        if expresion is None:
            alternativa = clasif.alternativa_rag()
            if alternativa:
                traza.paso("reencaminar", desde="herramienta", hacia="rag", tipo=alternativa,
                           motivo="no hay topología que calcular y la pregunta coincide con reglas de contenido")
                return self.preparar_rag(pregunta, alternativa, traza)
            traza.paso("herramienta_sin_expresion")
            return Preparacion(pregunta, "calculo", "herramienta",
                               respuesta_fija="No encontré una topología que calcular.\n\n" + AYUDA_FORMATO)
        try:
            resultado = calcular_disponibilidad(expresion)
        except ErrorEntrada as e:
            traza.paso("herramienta_error", entrada=expresion, error=str(e))
            return Preparacion(pregunta, "calculo", "herramienta", respuesta_fija=f"No pude calcular «{expresion}»: {e}")
        traza.paso("herramienta", nombre="calcular_disponibilidad", entrada=expresion, salida=resultado.como_dict())
        ejemplos = self.ejemplos("calculo", pregunta, traza)
        return Preparacion(pregunta, "calculo", "herramienta", herramienta=resultado,
                           mensajes=construir_mensajes("calculo", pregunta, herramienta=resultado, ejemplos=ejemplos))

    def preparar_rag(self, pregunta, tipo, traza):
        recuperados = rag.buscar(pregunta, config.RAG_K)
        relevantes = [f for f in recuperados if f.score >= config.RAG_UMBRAL]
        traza.paso("recuperacion", k=config.RAG_K, umbral=config.RAG_UMBRAL,
                   fragmentos=[f.como_dict() for f in recuperados], usados=len(relevantes))
        if not relevantes:
            return Preparacion(pregunta, tipo, "rag", respuesta_fija=SIN_CORPUS)
        ejemplos = self.ejemplos(tipo, pregunta, traza)
        return Preparacion(pregunta, tipo, "rag", fragmentos=relevantes,
                           mensajes=construir_mensajes(tipo, pregunta, fragmentos=relevantes, ejemplos=ejemplos))

    def preparar_directo(self, pregunta, traza):
        if SALUDO.search(normalizar(pregunta)):
            traza.paso("directo", modo="plantilla")
            return Preparacion(pregunta, "directo", "directo", respuesta_fija=AYUDA)
        traza.paso("directo", modo="modelo")
        ejemplos = self.ejemplos("directo", pregunta, traza)
        return Preparacion(pregunta, "directo", "directo", mensajes=construir_mensajes("directo", pregunta, ejemplos=ejemplos))

    def ejemplos(self, tipo, pregunta, traza):
        if not self.banco:
            return []
        ejemplos = self.banco.seleccionar(tipo, pregunta)
        traza.paso("few_shot", criterio=config.FEWSHOT_CRITERIO, ejemplos=[e["id"] for e in ejemplos])
        return ejemplos

    def traducir_topologia(self, pregunta, traza):
        try:
            salida = llm.chat([{"role": "system", "content": PROMPT_TRADUCIR}, {"role": "user", "content": pregunta}],
                              modelo=config.CLASIF_MODELO, base_url=config.CLASIF_BASE_URL,
                              api_key=config.CLASIF_API_KEY, temperatura=0, max_tokens=80)
        except llm.ErrorLLM:
            return None
        expresion = extraer_expresion(salida)
        traza.paso("traduccion_topologia", salida_modelo=salida, expresion=expresion)
        return expresion

    def generar(self, prep, modelo=None):
        if prep.respuesta_fija is not None:
            return prep.respuesta_fija
        texto = llm.chat(prep.mensajes, modelo=modelo or self.modelo)
        if prep.fragmentos:
            texto += "\n" + formatear_fuentes(prep.fragmentos, texto)
        return texto

    def responder(self, pregunta, canal="cli", usuario="local", forzar=None, corrige_a=None):
        traza = Traza(pregunta, canal, usuario)
        if corrige_a:
            traza.fijar(corrige_a=corrige_a)
        try:
            prep = self.preparar(pregunta, traza, forzar)
            inicio = traza.ms()
            respuesta = self.generar(prep)
            traza.paso("generacion", modelo=None if prep.respuesta_fija else self.modelo,
                       ms=traza.ms() - inicio, plantilla=prep.respuesta_fija is not None)
            traza.fijar(tipo=prep.tipo, decision=prep.accion)
        except llm.ErrorLLM as e:
            traza.paso("error_modelo", error=str(e))
            respuesta = "El modelo no está disponible en este momento. Intenta de nuevo en un minuto."
        except Exception as e:
            traza.paso("error", error=f"{type(e).__name__}: {e}")
            respuesta = "Ocurrió un error procesando la pregunta. Quedó registrado en las trazas."
        traza.fijar(respuesta=respuesta)
        traza.guardar()
        return respuesta, traza.datos
