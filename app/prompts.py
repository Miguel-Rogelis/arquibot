import re

SISTEMA = """Eres ArquiBot, asistente de la asignatura Arquitectura de Software.
Reglas:
1. Responde siempre en español.
2. Si recibes fragmentos recuperados, usa solo esa información y cita cada afirmación con [n], donde n es el número del fragmento.
3. Si los fragmentos no contienen la respuesta, dilo claramente; no inventes.
4. Si recibes el resultado de la herramienta, explícalo usando exactamente sus cifras, sin recalcular."""


def construir_entrada(tipo, pregunta, fragmentos=None, herramienta=None):
    partes = [f"Tipo de pregunta: {tipo}"]
    if fragmentos:
        partes.append("Fragmentos recuperados:")
        for i, f in enumerate(fragmentos, start=1):
            partes.append(f"[{i}] ({f.referencia()})\n{f.texto}")
    if herramienta is not None:
        partes.append("Resultado de la herramienta calcular_disponibilidad:\n" + herramienta.como_texto())
    partes.append(f"Pregunta: {pregunta}")
    return "\n\n".join(partes)


def construir_mensajes(tipo, pregunta, fragmentos=None, herramienta=None, ejemplos=None):
    mensajes = [{"role": "system", "content": SISTEMA}]
    for ej in ejemplos or []:
        mensajes.append({"role": "user", "content": ej["entrada"]})
        mensajes.append({"role": "assistant", "content": ej["respuesta"]})
    mensajes.append({"role": "user", "content": construir_entrada(tipo, pregunta, fragmentos, herramienta)})
    return mensajes


def citas_en(texto):
    numeros = set()
    for grupo in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", texto):
        numeros.update(int(n) for n in grupo.split(","))
    return numeros


def formatear_fuentes(fragmentos, respuesta):
    citados = citas_en(respuesta)
    lineas = ["", "Fuentes:"]
    for i, f in enumerate(fragmentos, start=1):
        marca = "" if i in citados else " (consultado, no citado)"
        url = f" {f.url}" if f.url else ""
        lineas.append(f"[{i}] {f.referencia()}{marca}{url}")
    return "\n".join(lineas)
