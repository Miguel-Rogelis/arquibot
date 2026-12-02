import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def _texto(nombre, defecto):
    return os.getenv(nombre, defecto).strip()


def _entero(nombre, defecto):
    return int(_texto(nombre, str(defecto)))


def _decimal(nombre, defecto):
    return float(_texto(nombre, str(defecto)))


def _booleano(nombre, defecto):
    return _texto(nombre, str(defecto)).lower() in ("1", "true", "si", "sí", "yes")


LLM_BASE_URL = _texto("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = _texto("LLM_API_KEY", "ollama")
LLM_MODELO = _texto("LLM_MODELO", "arqui-base")
LLM_MODELO_BASE = _texto("LLM_MODELO_BASE", "arqui-base")
LLM_MODELO_FT = _texto("LLM_MODELO_FT", "arqui-ft")
LLM_TEMPERATURA = _decimal("LLM_TEMPERATURA", 0.2)
LLM_MAX_TOKENS = _entero("LLM_MAX_TOKENS", 600)
LLM_TIMEOUT = _entero("LLM_TIMEOUT", 300)

EMBED_BASE_URL = _texto("EMBED_BASE_URL", LLM_BASE_URL)
EMBED_API_KEY = _texto("EMBED_API_KEY", LLM_API_KEY)
EMBED_MODELO = _texto("EMBED_MODELO", "bge-m3")

CLASIFICADOR_LLM = _booleano("CLASIFICADOR_LLM", False)
CLASIF_BASE_URL = _texto("CLASIF_BASE_URL", LLM_BASE_URL)
CLASIF_API_KEY = _texto("CLASIF_API_KEY", LLM_API_KEY)
CLASIF_MODELO = _texto("CLASIF_MODELO", LLM_MODELO)

CHROMA_DIR = RAIZ / _texto("CHROMA_DIR", "data/chroma")
COLECCION = _texto("COLECCION", "corpus_arquitectura")
RAG_K = _entero("RAG_K", 4)
RAG_UMBRAL = _decimal("RAG_UMBRAL", 0.45)
FRAGMENTO_MAX = _entero("FRAGMENTO_MAX", 1200)

FEWSHOT_ACTIVO = _booleano("FEWSHOT_ACTIVO", False)
FEWSHOT_N = _entero("FEWSHOT_N", 2)
FEWSHOT_CRITERIO = _texto("FEWSHOT_CRITERIO", "tipo")
BANCO_DIR = RAIZ / "datos" / "banco_fewshot"

TRAZAS_ARCHIVO = RAIZ / _texto("TRAZAS_ARCHIVO", "trazas/trazas.jsonl")

TELEGRAM_TOKEN = _texto("TELEGRAM_TOKEN", "")
TELEGRAM_CHATS_PERMITIDOS = {c.strip() for c in _texto("TELEGRAM_CHATS_PERMITIDOS", "").split(",") if c.strip()}
