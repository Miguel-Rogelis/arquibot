import html
import re
import threading
import time

import requests

from app import config
from app.agente import AYUDA, Agente
from app.trazas import ultima_traza_de

API = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}"
LIMITE = 4096 - 200
ALIAS_TIPO = {"rag": "conceptual", "calc": "calculo", "calculo": "calculo", "directo": "directo",
              "conceptual": "conceptual", "patron": "patron", "compromiso": "compromiso"}


def llamar(metodo, **parametros):
    return requests.post(f"{API}/{metodo}", json=parametros, timeout=60).json()


def a_html(texto):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(texto))


def enviar(chat_id, texto):
    for i in range(0, len(texto), LIMITE):
        trozo = texto[i:i + LIMITE]
        r = llamar("sendMessage", chat_id=chat_id, text=a_html(trozo), parse_mode="HTML", disable_web_page_preview=True)
        if not r.get("ok"):
            llamar("sendMessage", chat_id=chat_id, text=trozo, disable_web_page_preview=True)


class Escribiendo:
    def __init__(self, chat_id):
        self.chat_id = chat_id
        self.parar = threading.Event()

    def __enter__(self):
        threading.Thread(target=self.bucle, daemon=True).start()
        return self

    def bucle(self):
        while not self.parar.is_set():
            try:
                llamar("sendChatAction", chat_id=self.chat_id, action="typing")
            except requests.RequestException:
                pass
            self.parar.wait(4)

    def __exit__(self, *_):
        self.parar.set()


def interpretar(texto, usuario):
    if texto.startswith("/corregir"):
        partes = texto.split()
        tipo = ALIAS_TIPO.get(partes[1].lower()) if len(partes) > 1 else None
        anterior = ultima_traza_de(usuario)
        if not tipo or not anterior:
            return None, None, None
        return anterior["pregunta"], tipo, anterior["id"]
    m = re.match(r"^/(rag|calc|directo)(?:@\w+)?\s+(.+)", texto, re.S)
    if m:
        return m.group(2), ALIAS_TIPO[m.group(1)], None
    return texto, None, None


def manejar(agente, mensaje):
    chat_id = mensaje["chat"]["id"]
    texto = mensaje.get("text", "").strip()
    if not texto:
        return
    if config.TELEGRAM_CHATS_PERMITIDOS and str(chat_id) not in config.TELEGRAM_CHATS_PERMITIDOS:
        enviar(chat_id, "Este bot es privado.")
        return
    if texto in ("/start", "/ayuda", "/help"):
        enviar(chat_id, AYUDA)
        return
    pregunta, forzar, corrige_a = interpretar(texto, chat_id)
    if pregunta is None:
        enviar(chat_id, "Uso: /corregir rag | calc | directo  (repite tu última pregunta por ese camino)")
        return
    with Escribiendo(chat_id):
        respuesta, traza = agente.responder(pregunta, canal="telegram", usuario=chat_id, forzar=forzar, corrige_a=corrige_a)
    enviar(chat_id, respuesta)
    print(f"[{traza['id']}] chat {chat_id} · {traza.get('decision')} ({traza.get('tipo')}) · {traza['latencia_total_ms']} ms", flush=True)


def main():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("Falta TELEGRAM_TOKEN en el archivo .env")
    agente = Agente()
    yo = llamar("getMe")
    print(f"Bot @{yo['result']['username']} escuchando (long polling). Modelo: {agente.modelo}", flush=True)
    offset = None
    while True:
        try:
            r = requests.get(f"{API}/getUpdates", params={"timeout": 30, "offset": offset}, timeout=40)
            for update in r.json().get("result", []):
                offset = update["update_id"] + 1
                if "message" in update:
                    manejar(agente, update["message"])
        except requests.RequestException as e:
            print(f"Sin conexión con Telegram ({e}); reintento en 5 s", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
