import hashlib
import json
import math
import re

from app import config


def acortar_entrada(texto, max_fragmento=350):
    def recorte(m):
        cuerpo = m.group(2)
        return m.group(1) + (cuerpo[:max_fragmento] + " […]" if len(cuerpo) > max_fragmento else cuerpo)
    return re.sub(r"(\[\d+\] \(.*?\)\n)(.*?)(?=\n\n\[\d+\] |\n\nPregunta:|\n\nResultado de)", recorte, texto, flags=re.S)


def coseno(a, b):
    prod = sum(x * y for x, y in zip(a, b))
    return prod / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1)


class BancoEjemplos:
    def __init__(self, carpeta=None):
        self.por_tipo = {}
        for archivo in sorted((carpeta or config.BANCO_DIR).glob("*.jsonl")):
            with open(archivo, encoding="utf-8") as f:
                for linea in f:
                    if linea.strip():
                        ej = json.loads(linea)
                        self.por_tipo.setdefault(ej["tipo"], []).append(ej)
        self._vectores = {}

    def total(self):
        return sum(len(v) for v in self.por_tipo.values())

    def seleccionar(self, tipo, pregunta, n=None, criterio=None):
        n = n or config.FEWSHOT_N
        candidatos = self.por_tipo.get(tipo, [])
        if (criterio or config.FEWSHOT_CRITERIO) == "similitud":
            elegidos = self.por_similitud(candidatos, pregunta)[:n]
        else:
            elegidos = sorted(candidatos, key=lambda e: hashlib.md5((pregunta + e["id"]).encode()).hexdigest())[:n]
        return [{"id": e["id"], "entrada": acortar_entrada(e["messages"][1]["content"]),
                 "respuesta": e["messages"][2]["content"]} for e in elegidos]

    def por_similitud(self, candidatos, pregunta):
        from app import llm
        faltan = [e for e in candidatos if e["id"] not in self._vectores]
        if faltan:
            for e, v in zip(faltan, llm.embeddings([e["pregunta"] for e in faltan])):
                self._vectores[e["id"]] = v
        q = llm.embeddings([pregunta])[0]
        return sorted(candidatos, key=lambda e: -coseno(q, self._vectores[e["id"]]))
