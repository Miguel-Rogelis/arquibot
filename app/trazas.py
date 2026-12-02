import hashlib
import json
import time
import uuid
from datetime import datetime

from app import config


def huella_usuario(usuario):
    return hashlib.sha256(str(usuario).encode()).hexdigest()[:10]


class Traza:
    def __init__(self, pregunta, canal, usuario):
        self._inicio = time.perf_counter()
        self.datos = {"id": uuid.uuid4().hex[:10], "fecha": datetime.now().isoformat(timespec="seconds"),
                      "canal": canal, "usuario": huella_usuario(usuario), "pregunta": pregunta, "pasos": []}

    def ms(self):
        return round((time.perf_counter() - self._inicio) * 1000)

    def paso(self, etapa, **detalle):
        self.datos["pasos"].append({"paso": etapa, "t_ms": self.ms(), **detalle})

    def fijar(self, **campos):
        self.datos.update(campos)

    def guardar(self):
        self.datos["latencia_total_ms"] = self.ms()
        config.TRAZAS_ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        with open(config.TRAZAS_ARCHIVO, "a", encoding="utf-8") as f:
            f.write(json.dumps(self.datos, ensure_ascii=False) + "\n")


def leer_trazas():
    if not config.TRAZAS_ARCHIVO.exists():
        return []
    with open(config.TRAZAS_ARCHIVO, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def ultima_traza_de(usuario):
    clave = huella_usuario(usuario)
    for traza in reversed(leer_trazas()):
        if traza["usuario"] == clave and not traza["pregunta"].startswith("/"):
            return traza
    return None
