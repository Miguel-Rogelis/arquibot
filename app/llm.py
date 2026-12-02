import requests

from app import config


class ErrorLLM(Exception):
    pass


def _post(url, api_key, cuerpo, timeout):
    try:
        r = requests.post(url, json=cuerpo, timeout=timeout, headers={"Authorization": f"Bearer {api_key}"})
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise ErrorLLM(f"Fallo al llamar {url}: {e}") from e


def chat(mensajes, modelo=None, base_url=None, api_key=None, temperatura=None, max_tokens=None):
    url = (base_url or config.LLM_BASE_URL).rstrip("/") + "/chat/completions"
    cuerpo = {
        "model": modelo or config.LLM_MODELO,
        "messages": mensajes,
        "temperature": config.LLM_TEMPERATURA if temperatura is None else temperatura,
        "max_tokens": max_tokens or config.LLM_MAX_TOKENS,
        "seed": 42,
    }
    datos = _post(url, api_key or config.LLM_API_KEY, cuerpo, config.LLM_TIMEOUT)
    return datos["choices"][0]["message"]["content"].strip()


def embeddings(textos):
    url = config.EMBED_BASE_URL.rstrip("/") + "/embeddings"
    datos = _post(url, config.EMBED_API_KEY, {"model": config.EMBED_MODELO, "input": textos}, 120)
    return [f["embedding"] for f in sorted(datos["data"], key=lambda d: d["index"])]
