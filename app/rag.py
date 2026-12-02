import re
import unicodedata
from dataclasses import dataclass

import yaml

from app import config, llm

SECCIONES_IGNORADAS = {
    "en este articulo", "comentarios", "recursos relacionados", "recurso relacionado",
    "pasos siguientes", "paso siguiente", "siguientes pasos", "colaboradores",
    "vinculos relacionados", "vinculo relacionado", "mas recursos", "contenido relacionado",
    "recursos de la comunidad", "lista de comprobacion de confiabilidad",
}
MIN_CARACTERES = 80


@dataclass
class Fragmento:
    id: str
    doc_id: str
    titulo: str
    seccion: str
    texto: str
    url: str = ""
    pagina: int = 0
    score: float = 0.0

    def referencia(self):
        return f"{self.titulo} — {self.seccion}"

    def como_dict(self):
        return {"id": self.id, "doc_id": self.doc_id, "seccion": self.seccion,
                "pagina": self.pagina, "score": round(self.score, 4)}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c)).lower().strip()


def leer_front_matter(texto):
    if texto.startswith("---"):
        partes = texto.split("---", 2)
        if len(partes) == 3:
            return yaml.safe_load(partes[1]) or {}, partes[2]
    return {}, texto


def partir_texto(texto, maximo):
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
    piezas = []
    for p in parrafos:
        if len(p) <= maximo:
            piezas.append(p)
            continue
        actual = ""
        for oracion in re.split(r"(?<=[.!?])\s+", p):
            if actual and len(actual) + len(oracion) + 1 > maximo:
                piezas.append(actual)
                actual = ""
            actual = f"{actual} {oracion}".strip()
        if actual:
            piezas.append(actual[:maximo * 2])
    trozos, actual = [], []
    for pieza in piezas:
        if actual and len("\n\n".join(actual + [pieza])) > maximo:
            trozos.append("\n\n".join(actual))
            solape = actual[-1]
            actual = [solape] if len(solape) + len(pieza) + 2 <= maximo else []
        actual.append(pieza)
    if actual:
        trozos.append("\n\n".join(actual))
    return trozos


def fragmentar_markdown(texto, meta, maximo=None):
    maximo = maximo or config.FRAGMENTO_MAX
    doc_id, titulo, url = meta["id"], meta.get("titulo", meta["id"]), meta.get("url", "")
    secciones, ruta, lineas, en_codigo = [], [], [], False
    for linea in texto.splitlines():
        if linea.strip().startswith("```"):
            en_codigo = not en_codigo
        m = None if en_codigo else re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", linea)
        if m:
            secciones.append((ruta, lineas))
            nivel = len(m.group(1))
            ruta = [(n, t) for n, t in ruta if n < nivel] + [(nivel, m.group(2))]
            lineas = []
        else:
            lineas.append(linea)
    secciones.append((ruta, lineas))

    fragmentos = []
    for encabezados, contenido in secciones:
        cuerpo = "\n".join(contenido).strip()
        if len(cuerpo) < MIN_CARACTERES:
            continue
        if any(_normalizar(t) in SECCIONES_IGNORADAS for _, t in encabezados):
            continue
        seccion = " > ".join(t for n, t in encabezados if n > 1) or "Introducción"
        for trozo in partir_texto(cuerpo, maximo):
            fragmentos.append(Fragmento(f"{doc_id}#{len(fragmentos)}", doc_id, titulo, seccion, trozo, url))
    return fragmentos


def fragmentar_pdf(ruta, meta, maximo=None):
    from pypdf import PdfReader
    maximo = maximo or config.FRAGMENTO_MAX
    fragmentos = []
    for numero, pagina in enumerate(PdfReader(str(ruta)).pages, start=1):
        texto = re.sub(r"[ \t]+", " ", pagina.extract_text() or "").strip()
        if len(texto) < MIN_CARACTERES:
            continue
        for trozo in partir_texto(texto, maximo):
            fragmentos.append(Fragmento(f"{meta['id']}#p{numero}-{len(fragmentos)}", meta["id"],
                                        meta.get("titulo", meta["id"]), f"página {numero}", trozo,
                                        meta.get("url", ""), numero))
    return fragmentos


def cargar_fuentes():
    with open(config.RAIZ / "corpus" / "fuentes.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["fuentes"]


def ruta_de(fuente):
    if fuente["tipo"] == "web":
        return config.RAIZ / "corpus" / "web" / f"{fuente['id']}.md"
    return config.RAIZ / fuente["archivo"]


def cargar_corpus():
    fragmentos, estado = [], []
    for fuente in cargar_fuentes():
        ruta = ruta_de(fuente)
        if not ruta.exists():
            estado.append({"id": fuente["id"], "tipo": fuente["tipo"], "fragmentos": 0, "estado": "falta"})
            continue
        if ruta.suffix.lower() == ".pdf":
            nuevos = fragmentar_pdf(ruta, fuente)
        else:
            meta, cuerpo = leer_front_matter(ruta.read_text(encoding="utf-8"))
            nuevos = fragmentar_markdown(cuerpo, {**fuente, **meta, "id": fuente["id"]})
        fragmentos += nuevos
        estado.append({"id": fuente["id"], "tipo": fuente["tipo"], "fragmentos": len(nuevos), "estado": "ok"})
    return fragmentos, estado


def _coleccion(crear=False):
    import chromadb
    from chromadb.config import Settings
    cliente = chromadb.PersistentClient(path=str(config.CHROMA_DIR), settings=Settings(anonymized_telemetry=False))
    if crear:
        if config.COLECCION in [c.name for c in cliente.list_collections()]:
            cliente.delete_collection(config.COLECCION)
        return cliente.create_collection(config.COLECCION, metadata={"hnsw:space": "cosine"}, embedding_function=None)
    return cliente.get_collection(config.COLECCION, embedding_function=None)


def texto_para_embedding(f):
    return f"{f.titulo}. {f.seccion}.\n{f.texto}"


def indexar(fragmentos, lote=16):
    coleccion = _coleccion(crear=True)
    for i in range(0, len(fragmentos), lote):
        grupo = fragmentos[i:i + lote]
        coleccion.add(
            ids=[f.id for f in grupo],
            embeddings=llm.embeddings([texto_para_embedding(f) for f in grupo]),
            documents=[f.texto for f in grupo],
            metadatas=[{"doc_id": f.doc_id, "titulo": f.titulo, "seccion": f.seccion,
                        "url": f.url, "pagina": f.pagina} for f in grupo],
        )
    return len(fragmentos)


def buscar(pregunta, k=None):
    r = _coleccion().query(query_embeddings=llm.embeddings([pregunta]), n_results=k or config.RAG_K)
    return [Fragmento(id_, m["doc_id"], m["titulo"], m["seccion"], texto, m.get("url", ""), m.get("pagina", 0), 1 - d)
            for id_, texto, m, d in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])]


if __name__ == "__main__":
    fragmentos, estado = cargar_corpus()
    print(f"{indexar(fragmentos)} fragmentos indexados de {sum(e['estado'] == 'ok' for e in estado)} documentos")
