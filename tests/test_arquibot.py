from app import agente as modulo_agente
from app import config
from app.agente import Agente
from app.clasificador import clasificar
from app.herramienta import ErrorEntrada, calcular_disponibilidad as calc, extraer_expresion
from app.metricas import evaluar
from app.rag import Fragmento
from app.rag import fragmentar_markdown, leer_front_matter, partir_texto
import math
import pytest


def test_serie_multiplica():
    assert math.isclose(calc("serie(0.99, 0.99)").disponibilidad, 0.9801)


def test_paralelo():
    assert math.isclose(calc("paralelo(99%, 99%)").disponibilidad, 0.9999)


def test_anidado_con_etiquetas_y_puntos_unicos():
    r = calc("serie(lb=99.99%, web=paralelo(99.5%, 99.5%), db=99.95%)")
    esperado = 0.9999 * (1 - 0.005 ** 2) * 0.9995
    assert math.isclose(r.disponibilidad, esperado)
    assert r.puntos_unicos_de_falla == ["lb", "db"]


def test_k_de_n():
    assert math.isclose(calc("kden(2, 3, 0.9)").disponibilidad, 0.972)


def test_k_igual_n_equivale_a_serie_y_avisa():
    r = calc("kden(3, 3, 0.9)")
    assert math.isclose(r.disponibilidad, 0.729)
    assert r.advertencias and r.puntos_unicos_de_falla


def test_coma_decimal_con_porcentaje():
    assert math.isclose(calc("serie(99,9%, 99,5%)").disponibilidad, 0.999 * 0.995)


def test_numero_mayor_que_uno_sin_porcentaje_se_interpreta_y_avisa():
    r = calc("serie(99.9, 0.99)")
    assert math.isclose(r.disponibilidad, 0.999 * 0.99)
    assert "Interpreté" in r.advertencias[0]


def test_un_solo_valor():
    r = calc("99.9%")
    assert math.isclose(r.disponibilidad, 0.999)
    assert r.puntos_unicos_de_falla


def test_caida_anual():
    assert math.isclose(calc("99.9%").caida_horas_anio, 8.76)


@pytest.mark.parametrize("entrada", [
    "", "   ", "serie()", "serie(0.9, 0.9", "serie(150%)", "serie(-0.5)", "nube(0.9)",
    "kden(4, 3, 0.9)", "kden(0, 3, 0.9)", "kden(2.5, 3, 0.9)", "kden(2, 60, 0.9)",
    "serie(0.9) 0.8", "serie(0.9 0.8)", "serie(0.9, $)", "x" * 600,
    "serie(" * 12 + "0.9" + ")" * 12,
])
def test_entradas_invalidas(entrada):
    with pytest.raises(ErrorEntrada):
        calc(entrada)


def test_extraer_dsl_dentro_de_un_mensaje():
    assert extraer_expresion("calcula serie(99%, paralelo(9%, 9%)) por favor") == "serie(99%, paralelo(9%, 9%))"


def test_extraer_lenguaje_natural():
    assert extraer_expresion("tres servicios en serie con 99.9%, 99.5% y 99.99%") == "serie(99.9%, 99.5%, 99.99%)"


def test_extraer_replicas_iguales():
    assert extraer_expresion("Dos servidores de 99% en paralelo, ¿qué disponibilidad dan?") == "paralelo(99%, 99%)"
    assert extraer_expresion("3 nodos de 99.5% en serie") == "serie(99.5%, 99.5%, 99.5%)"


def test_no_extrae_si_es_ambiguo_o_no_hay_numeros():
    assert extraer_expresion("¿qué significa 99.9% de disponibilidad?") is None
    assert extraer_expresion("componentes en serie y en paralelo de 99% y 98%") is None


@pytest.fixture(autouse=True)
def sin_llm(monkeypatch):
    monkeypatch.setattr(config, "CLASIFICADOR_LLM", False)


@pytest.mark.parametrize("pregunta, tipo", [
    ("¿Qué es el patrón CQRS?", "conceptual"),
    ("Explica el estilo de microservicios", "conceptual"),
    ("¿Qué patrón uso para migrar un monolito sin detener el negocio?", "patron"),
    ("Tengo un sistema con picos de tráfico, ¿qué me recomiendas?", "patron"),
    ("¿Microservicios vs monolito para un equipo pequeño?", "compromiso"),
    ("¿Qué se sacrifica al aumentar la redundancia?", "compromiso"),
    ("serie(99.9%, 99.5%)", "calculo"),
    ("¿Cuál es el SLA compuesto de 99.95% y 99.99% en serie?", "calculo"),
    ("Hola", "directo"),
    ("gracias!", "directo"),
    ("¿Quién ganó el mundial de 2022?", "directo"),
    ("Háblame del patrón saga", "conceptual"),
])
def test_tipos(pregunta, tipo):
    assert clasificar(pregunta).tipo == tipo


def test_saludo_con_pregunta_tecnica_no_es_directo():
    assert clasificar("Hola, ¿qué es un ADR?").tipo == "conceptual"


def test_calculo_sin_topologia_tiene_alternativa_rag():
    c = clasificar("¿Qué significa tener 99.9% de disponibilidad?")
    assert c.tipo == "calculo"
    assert c.alternativa_rag() == "conceptual"


DOC = """---
id: prueba
titulo: Patrón de prueba
---
# Patrón de prueba

Introducción con suficiente texto para superar el mínimo de caracteres de un fragmento útil del corpus.

## En este artículo

- Contexto y problema
- Solución

## Solución

La solución consiste en separar responsabilidades y aislar fallos para que no se propaguen al resto.

### Enfoques

Hay dos enfoques: coreografía, donde cada servicio reacciona a eventos, y orquestación con un coordinador.

```bash
# linea de codigo que no es encabezado
echo hola
```

## Comentarios

¿Fue útil esta página? Texto de relleno de la página que no aporta contenido técnico al corpus.
"""


def test_front_matter():
    meta, cuerpo = leer_front_matter(DOC)
    assert meta["id"] == "prueba" and cuerpo.strip().startswith("# Patrón")


def test_secciones_y_rutas():
    meta, cuerpo = leer_front_matter(DOC)
    secciones = [f.seccion for f in fragmentar_markdown(cuerpo, meta)]
    assert secciones == ["Introducción", "Solución", "Solución > Enfoques"]


def test_comentario_en_codigo_no_es_encabezado():
    meta, cuerpo = leer_front_matter(DOC)
    enfoques = [f for f in fragmentar_markdown(cuerpo, meta) if f.seccion.endswith("Enfoques")][0]
    assert "echo hola" in enfoques.texto


def test_partir_respeta_maximo_y_solapa():
    texto = "\n\n".join(f"Párrafo {i} " + "x" * 300 for i in range(6))
    trozos = partir_texto(texto, 700)
    assert len(trozos) > 1
    assert all(len(t) <= 700 for t in trozos)
    assert trozos[0].split("\n\n")[-1] == trozos[1].split("\n\n")[0]


BUENA = """**Definición:** El patrón Retry reintenta una operación que falló por un error transitorio, de forma transparente para quien la llama [1].

**Puntos clave:**
- Sirve para fallos temporales como pérdidas momentáneas de conexión o servicios ocupados [1].
- Conviene esperar entre intentos y aumentar la espera progresivamente [2].
- Hay que limitar el número de intentos para no agravar un servicio que ya está sobrecargado [2].

**En resumen:** reintentar con espera y con límite mejora la estabilidad frente a fallos que se corrigen solos."""

CALCULO = """**Resultado:** disponibilidad de 99.9375 % (≈ 5.47 h de caída al año).

**Cálculo:**
- web: paralelo = 1 − (1 − 99.5 %) · (1 − 99.5 %) = 99.9975 %
- serie = 99.99 % × 99.9975 % × 99.95 % = 99.9375 %

**Puntos únicos de falla:** lb y db, porque no tienen réplica.

**Interpretación:** el sistema queda cerca de tres nueves y medio; para mejorar conviene agregar redundancia a la base de datos, que es el componente más débil en serie."""


def test_respuesta_conceptual_correcta():
    m = evaluar(BUENA, "conceptual", n_fragmentos=2)
    assert m == {"formato": 1, "estructura": 1, "herramienta": None, "citacion": 1, "puntaje": 1.0}


def test_cita_inexistente_falla():
    assert evaluar(BUENA.replace("[2]", "[7]"), "conceptual", n_fragmentos=2)["citacion"] == 0


def test_sin_etiquetas_falla_formato():
    m = evaluar("El patrón Retry reintenta operaciones [1].", "conceptual", n_fragmentos=1)
    assert m["formato"] == 0 and m["estructura"] == 0


def test_calculo():
    m = evaluar(CALCULO, "calculo", disponibilidad=0.999375)
    assert m["formato"] == 1 and m["estructura"] == 1 and m["herramienta"] == 1 and m["citacion"] is None
    assert evaluar(CALCULO, "calculo", disponibilidad=0.9991)["herramienta"] == 0


@pytest.fixture
def entorno(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "TRAZAS_ARCHIVO", tmp_path / "trazas.jsonl")
    monkeypatch.setattr(config, "CLASIFICADOR_LLM", False)
    llamadas = []

    def chat_falso(mensajes, modelo=None, **_):
        llamadas.append(mensajes)
        return "**Definición:** respuesta de prueba [1]."

    def buscar_falso(pregunta, k=None):
        score = 0.1 if "inexistente" in pregunta else 0.8
        return [Fragmento(id="d#0", doc_id="doc", titulo="Documento", seccion="Solución",
                          texto="contenido del fragmento", url="https://ejemplo", score=score)]

    monkeypatch.setattr(modulo_agente.llm, "chat", chat_falso)
    monkeypatch.setattr(modulo_agente.rag, "buscar", buscar_falso)
    return llamadas


def pasos(traza):
    return [p["paso"] for p in traza["pasos"]]


def test_rag_agrega_fuentes_con_documento_y_seccion(entorno):
    respuesta, traza = Agente(banco=[]).responder("¿Qué es el patrón CQRS?")
    assert traza["decision"] == "rag"
    assert "Fuentes:" in respuesta and "Documento — Solución" in respuesta


def test_herramienta_entrega_resultado_al_modelo(entorno):
    _, traza = Agente(banco=[]).responder("serie(99.9%, 99.9%)")
    assert traza["decision"] == "herramienta" and "herramienta" in pasos(traza)
    assert "Resultado de la herramienta" in entorno[-1][-1]["content"]


def test_reencamina_a_rag_si_no_hay_topologia(entorno):
    _, traza = Agente(banco=[]).responder("¿Qué significa tener 99.9% de disponibilidad?")
    assert "reencaminar" in pasos(traza) and traza["decision"] == "rag"


def test_sin_fragmentos_relevantes_no_llama_al_modelo(entorno):
    respuesta, traza = Agente(banco=[]).responder("¿Qué es el patrón inexistente?")
    assert "No encontré información suficiente" in respuesta and not entorno


def test_entrada_invalida_de_la_herramienta(entorno):
    respuesta, traza = Agente(banco=[]).responder("kden(5, 3, 99%)")
    assert "herramienta_error" in pasos(traza) and "k ≤ n" in respuesta and not entorno


def test_saludo_usa_plantilla(entorno):
    respuesta, _ = Agente(banco=[]).responder("Hola")
    assert "ArquiBot" in respuesta and not entorno


def test_correccion_manual_queda_en_la_traza(entorno):
    _, traza = Agente(banco=[]).responder("kden(5, 3, 99%)", forzar="conceptual", corrige_a="abc123")
    assert traza["corrige_a"] == "abc123" and traza["decision"] == "rag"
