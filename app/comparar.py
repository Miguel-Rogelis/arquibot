import argparse
import hashlib
import json
import os
import platform
import statistics
import time
from datetime import datetime

from app import config, llm, metricas
from app.agente import Agente
from app.prompts import construir_mensajes
from app.trazas import Traza

PREGUNTAS = config.RAIZ / "datos" / "comparacion" / "preguntas_comparacion.jsonl"
CRITERIO = config.RAIZ / "docs" / "criterio_comparacion.md"
CLAVES = ("formato", "estructura", "herramienta", "citacion")


def info_servidor():
    cpu, ram = platform.processor() or "?", "?"
    try:
        with open("/proc/cpuinfo") as f:
            cpu = next((l.split(":", 1)[1].strip() for l in f if l.startswith("model name")), cpu)
        with open("/proc/meminfo") as f:
            ram = f"{int(next(l for l in f if l.startswith('MemTotal')).split()[1]) / 1024 / 1024:.1f} GB"
    except (OSError, StopIteration):
        pass
    return {"sistema": f"{platform.system()} {platform.release()}", "vcpu": os.cpu_count(), "ram": ram, "cpu": cpu}


def cronometrar(mensajes, modelo):
    inicio = time.perf_counter()
    texto = llm.chat(mensajes, modelo=modelo)
    return texto, time.perf_counter() - inicio


def comparar(fewshot=False, criterio="tipo", modelos=None):
    preguntas = [json.loads(l) for l in open(PREGUNTAS, encoding="utf-8") if l.strip()]
    agente = Agente(banco=[])
    if fewshot:
        from app.fewshot import BancoEjemplos
        banco = BancoEjemplos()
        versiones = [("sin_banco", config.LLM_MODELO), (f"con_banco_{criterio}", config.LLM_MODELO)]
    else:
        versiones = [(m, m) for m in (modelos or [config.LLM_MODELO_BASE, config.LLM_MODELO_FT])]
    arranque = {nombre: cronometrar([{"role": "user", "content": "Hola"}], modelo)[1] for nombre, modelo in versiones}

    filas = []
    for p in preguntas:
        prep = agente.preparar(p["pregunta"], Traza(p["pregunta"], "comparacion", "comparacion"))
        fila = {"id": p["id"], "tipo": prep.tipo, "pregunta": p["pregunta"],
                "fragmentos": [f.referencia() for f in prep.fragmentos], "versiones": {}}
        for nombre, modelo in versiones:
            mensajes = prep.mensajes
            if fewshot and nombre.startswith("con_banco"):
                ejemplos = banco.seleccionar(prep.tipo, p["pregunta"], criterio=criterio)
                mensajes = construir_mensajes(prep.tipo, p["pregunta"], prep.fragmentos, prep.herramienta, ejemplos)
            if prep.respuesta_fija is not None:
                texto, segundos = prep.respuesta_fija, 0.0
            else:
                texto, segundos = cronometrar(mensajes, modelo)
            disponibilidad = prep.herramienta.disponibilidad if prep.herramienta else None
            fila["versiones"][nombre] = {
                "modelo": modelo, "respuesta": texto, "segundos": round(segundos, 2),
                "llamo_modelo": prep.respuesta_fija is None,
                "tokens_prompt_aprox": sum(len(m["content"]) for m in mensajes) // 4,
                "metricas": metricas.evaluar(texto, prep.tipo, len(prep.fragmentos), disponibilidad)}
        filas.append(fila)
    resultado = {"etiqueta": f"fewshot_{criterio}" if fewshot else "finetuning", "fecha": datetime.now().isoformat(timespec="seconds"),
                 "servidor": info_servidor(), "versiones": versiones, "arranque": arranque,
                 "criterio_sha256": hashlib.sha256(CRITERIO.read_bytes()).hexdigest(), "filas": filas}
    guardar(resultado)
    return resultado


def marca(v):
    return "—" if v is None else ("✓" if v else "✗")


def totales(resultado):
    salida = {}
    for nombre, _ in resultado["versiones"]:
        datos = [f["versiones"][nombre] for f in resultado["filas"]]
        fila = {}
        for k in CLAVES:
            valores = [d["metricas"][k] for d in datos if d["metricas"][k] is not None]
            fila[k] = f"{sum(valores)}/{len(valores)}"
        puntajes = [d["metricas"]["puntaje"] for d in datos if d["metricas"]["puntaje"] is not None]
        tiempos = [d["segundos"] for d in datos if d["llamo_modelo"]] or [0.0]
        fila.update({"puntaje_medio": round(statistics.mean(puntajes), 3),
                     "latencia_promedio_s": round(statistics.mean(tiempos), 2), "latencia_max_s": max(tiempos),
                     "arranque_s": round(resultado["arranque"][nombre], 2),
                     "tokens_prompt_promedio": round(statistics.mean(d["tokens_prompt_aprox"] for d in datos))})
        salida[nombre] = fila
    return salida


def guardar(resultado):
    nombres = [n for n, _ in resultado["versiones"]]
    s = resultado["servidor"]
    lineas = [f"# Comparación ({resultado['etiqueta']})", "",
              f"- Fecha: {resultado['fecha']}",
              f"- Servidor: {s['sistema']} · {s['vcpu']} vCPU · {s['ram']} RAM · {s['cpu']}",
              "- Versiones: " + " vs ".join(f"`{n}` ({m})" for n, m in resultado["versiones"]),
              f"- Criterio: `docs/criterio_comparacion.md` (sha256 {resultado['criterio_sha256'][:16]}…)",
              "- Mismo prompt de sistema, mismos fragmentos, temperatura 0.2 y semilla 42 para ambas versiones", "",
              "F = formato · E = estructura · H = herramienta · C = citación · — = no aplica", "",
              "| id | tipo | " + " | ".join(f"{n} F/E/H/C" for n in nombres) + " | " + " | ".join(f"{n} s" for n in nombres) + " |",
              "|---|---|" + "---|" * (2 * len(nombres))]
    for f in resultado["filas"]:
        celdas = [" ".join(marca(f["versiones"][n]["metricas"][k]) for k in CLAVES) for n in nombres]
        tiempos = [f"{f['versiones'][n]['segundos']:.1f}" for n in nombres]
        lineas.append(f"| {f['id']} | {f['tipo']} | " + " | ".join(celdas) + " | " + " | ".join(tiempos) + " |")
    t = totales(resultado)
    lineas += ["", "## Totales y latencia", "", "| métrica | " + " | ".join(nombres) + " |", "|---|" + "---|" * len(nombres)]
    for clave in list(CLAVES) + ["puntaje_medio", "latencia_promedio_s", "latencia_max_s", "arranque_s", "tokens_prompt_promedio"]:
        lineas.append(f"| {clave} | " + " | ".join(str(t[n][clave]) for n in nombres) + " |")
    lineas += ["", "## Respuestas", ""]
    for f in resultado["filas"]:
        lineas += [f"### {f['id']} · {f['tipo']} · {f['pregunta']}", ""]
        for n in nombres:
            lineas += [f"**{n}** ({f['versiones'][n]['segundos']:.1f} s)", "", "```", f["versiones"][n]["respuesta"], "```", ""]
    base = config.RAIZ / "resultados" / f"comparacion_{resultado['etiqueta']}"
    base.parent.mkdir(exist_ok=True)
    base.with_suffix(".md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    base.with_suffix(".json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fewshot", action="store_true")
    parser.add_argument("--criterio", default="tipo", choices=["tipo", "similitud"])
    parser.add_argument("--modelos", nargs=2)
    args = parser.parse_args()
    r = comparar(args.fewshot, args.criterio, args.modelos)
    for nombre, fila in totales(r).items():
        print(nombre, fila)
