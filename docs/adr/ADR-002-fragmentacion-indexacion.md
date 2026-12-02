---
id: adr-002-fragmentacion
titulo: "ADR-002 Fragmentación e indexación del corpus"
autor: "Miguel Ángel Rogelis Caballero"
---

# ADR-002 Fragmentación e indexación del corpus

- **Estado:** aceptado
- **Fecha:** 2026-11-24
- **Autor:** Miguel Ángel Rogelis Caballero

## Contexto

El corpus combina páginas web con encabezados (Microsoft Learn), reportes técnicos en PDF y registros de decisión propios en Markdown. Cada respuesta basada en el corpus debe citar el documento y la sección o página de origen. Las preguntas llegan en español y el modelo que redacta es pequeño, por lo que el contexto que recibe debe ser corto y preciso. Todo corre en CPU.

## Alternativas consideradas

Para fragmentar:

1. **Tamaño fijo** (por ejemplo, 500 tokens con solape). Es simple, pero corta secciones a la mitad y pierde el nombre de la sección, que es necesario para citar.
2. **Por sección** (encabezados del Markdown) con tamaño máximo y solape por párrafos. Conserva la sección para la cita y produce fragmentos con sentido completo.
3. **Fragmentación semántica** con embeddings. Mejor cohesión, pero más costosa y más difícil de explicar.

Para los embeddings:

1. **bge-m3** en Ollama: multilingüe, ventana de 8192 tokens, sin costo por uso.
2. **nomic-embed-text**: más liviano, pero orientado al inglés.
3. **Embeddings por API**: buena calidad, pero costo por uso y dependencia externa.

Para la base vectorial:

1. **Chroma** embebido: guarda vectores y metadatos en disco, sin servidor adicional.
2. **FAISS**: muy rápido, pero los metadatos (documento, sección, página) hay que guardarlos aparte.
3. **Qdrant o pgvector**: robustos, pero agregan un contenedor más al VPS.

## Decisión

- **Markdown:** un fragmento por sección. La sección es la ruta de encabezados sin el título del documento, por ejemplo `Solución > Enfoques de implementación de Saga`. Se descartan las secciones de navegación ("En este artículo", "Comentarios", "Recursos relacionados", "Pasos siguientes") y los textos de menos de 80 caracteres.
- **PDF:** un fragmento por página; la cita indica "página N" del PDF.
- **Tamaño máximo:** 1 200 caracteres. Una sección más larga se parte por párrafos y el último párrafo de cada trozo se repite al inicio del siguiente (solape de un párrafo).
- **Texto que se vectoriza:** título del documento + sección + contenido, para que el vector también represente de qué documento viene el fragmento.
- **Embeddings:** bge-m3 servido por Ollama.
- **Índice:** Chroma persistente con distancia coseno. Se reconstruye completo en la sección 4 del notebook (o con `python -m app.rag` en el VPS) cuando cambia el corpus.
- **Recuperación:** k = 4 fragmentos. Solo se usan los que superan una similitud coseno de 0.45; el umbral se calibra con el conjunto de evaluación.

## Consecuencias

- **Positivas:** la cita (documento + sección o página) sale directamente de los metadatos del fragmento; los fragmentos son unidades con sentido; no hay servicios adicionales.
- **Negativas:** los fragmentos tienen tamaños desiguales; una sección muy corta puede quedar fuera por el mínimo de caracteres.
- **Riesgo:** un umbral mal calibrado descarta fragmentos útiles o deja pasar ruido. Por eso se mide la recuperación (aciertos en los k primeros) con el conjunto de evaluación antes de fijarlo.
