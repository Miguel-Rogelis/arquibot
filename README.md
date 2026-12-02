# ArquiBot — agente de IA para Arquitectura de Software

**Autor:** Miguel Ángel Rogelis Caballero · Universidad Católica de Colombia · Arquitectura de Software
**Ruta 1:** fine-tuning con QLoRA (few-shot dinámico implementado como plan B).

ArquiBot responde preguntas de arquitectura de software por Telegram. En cada consulta decide si recupera fragmentos de un corpus verificable (RAG), si ejecuta su herramienta de disponibilidad compuesta o si responde directamente. Las respuestas finales las redacta Qwen2.5-1.5B-Instruct ajustado con LoRA, servido en CPU con Ollama.

Todo el proyecto se construye y se ejecuta desde **`arquibot.ipynb`**. Sus celdas `%%writefile` generan el paquete `app/`, que es el código que corre el bot en el VPS.

## Cómo ejecutarlo (VS Code + entorno virtual)

Requisitos: Python 3.12, VS Code con las extensiones Python y Jupyter, Git y [Ollama](https://ollama.com/download).

```bash
git clone https://github.com/Miguel-Rogelis/arquibot.git
cd arquibot
py -3.12 -m venv .venv               # Linux/macOS: python3.12 -m venv .venv
.venv\Scripts\activate               # Linux/macOS: source .venv/bin/activate
pip install -r requirements-notebook.txt
copy .env.example .env               # Linux/macOS: cp .env.example .env
code .
```

En VS Code: abrir `arquibot.ipynb` → **Select Kernel** → `.venv` → **Run All**. La primera celda confirma que el entorno virtual está activo.

| Sección del notebook | Qué hace | Requiere |
|---|---|---|
| 0 | Verifica el entorno, instala dependencias, descarga modelos en Ollama | Ollama abierto |
| 1 | Configuración y cliente de modelos | — |
| 2 | Herramienta de disponibilidad: demostración, entradas inválidas y casos límite | — |
| 3 | Descarga el corpus y genera `corpus/FUENTES.md` | Internet |
| 4 | Fragmenta e indexa el corpus en Chroma | — |
| 5 | Evaluación top-k del RAG → `resultados/recuperacion.md` | — |
| 6 | Clasificador: exactitud y matriz de confusión | — |
| 7–8 | Agente, conversaciones de prueba y trazas → `resultados/trazas.md` | — |
| 9 | Pruebas automáticas (`pytest`) | — |
| 10 | Bot de Telegram (long polling) | `TELEGRAM_TOKEN` en `.env` |
| 11 | Métricas del criterio de comparación | — |
| 12 | Verificación de fuga y construcción del dataset y del banco few-shot | — |
| 13 | Fine-tuning QLoRA | **Google Colab con GPU T4** |
| 14 | Carga el modelo ajustado en Ollama | `modelos/arqui-ft-q4_k_m.gguf` |
| 15 | Comparación base vs. ajustado, latencia y plan B few-shot | — |
| 16 | Archivos de despliegue | — |

**Sección 13 en Colab:** abrir el notebook en Colab desde GitHub, elegir GPU T4 y ejecutar solo esa sección. La sección clona el repositorio, entrena y descarga `arqui-lora-evidencia.zip` y `arqui-ft-q4_k_m.gguf`.

## Arquitectura

| Componente | Archivo | Responsabilidad |
|---|---|---|
| Canal | `app/telegram_bot.py` | Bot API oficial con long polling, acción *typing* mientras responde, `/corregir` |
| Ciclo de decisión | `app/agente.py` | Clasificar → ejecutar la acción → generar → agregar fuentes → guardar traza |
| Clasificador | `app/clasificador.py` | Reglas con peso, filtro de dominio y respaldo opcional por LLM |
| RAG | `app/rag.py` | Fragmentación por sección o página, Chroma con coseno, k = 4, umbral 0.45 |
| Herramienta | `app/herramienta.py` | Disponibilidad en serie, paralelo y k-de-n, con validación de entradas |
| Prompts | `app/prompts.py` | Prompt de sistema único; el mismo armado de mensajes en producción y en el dataset |
| Few-shot | `app/fewshot.py` | Selección de ejemplos por tipo (por defecto) o por similitud |
| Comparación | `app/comparar.py`, `app/metricas.py` | Criterio declarado y reporte de latencia |

| Modelo | Función | Justificación |
|---|---|---|
| `arqui-ft` (Qwen2.5-1.5B-Instruct + LoRA, GGUF Q4_K_M) | Redacta la respuesta final | Cabe en CPU con 8 GB; el ajuste le da la forma de la respuesta (ADR-001) |
| `arqui-base` (Qwen2.5-1.5B-Instruct, Q4_K_M) | Línea base de la comparación | Mismo modelo, mismos parámetros, sin ajuste |
| `bge-m3` | Embeddings del RAG | Multilingüe: preguntas en español contra el corpus |
| Reglas en Python | Clasificación y decisión | Explicables y probadas (ADR-003) |

## Entregables

| Entregable | Dónde |
|---|---|
| Repositorio sin secretos y con `.env.example` | este repositorio (`.env` está en `.gitignore`) |
| ADR del agente | `docs/adr/ADR-001-modelo-base.md`, `ADR-002-fragmentacion-indexacion.md`, `ADR-003-logica-decision.md` |
| Corpus y fuentes | `corpus/fuentes.yaml`, `corpus/FUENTES.md`, `corpus/web/`; material no redistribuible: `corpus/local/README.md` |
| Conjunto de evaluación (18 preguntas) y tabla top-k (k = 4) | `datos/evaluacion/`, `resultados/recuperacion.md` |
| Trazas con una decisión corregida | `trazas/trazas.jsonl`, `resultados/trazas.md` |
| Criterio de comparación y tabla de las 10 preguntas | `docs/criterio_comparacion.md`, `resultados/comparacion_finetuning.md` |
| Dataset de fine-tuning (107 + 13 ejemplos) | `datos/entrenamiento/dataset.jsonl`, `dataset_val.jsonl` |
| Evidencia del fine-tuning | `finetuning/evidencia/` (curva de pérdida, log y configuración) |
| Banco few-shot por tipo (120 entradas) y comparación con y sin banco | `datos/banco_fewshot/`, `resultados/comparacion_fewshot_*.md` |
| Evidencias de Telegram y del VPS | `docs/evidencias/` |

## Declaración de separación entre entrenamiento y evaluación

1. Primero se escribieron y congelaron las 18 preguntas de evaluación y las 10 de comparación. Huellas SHA-256:
   - `datos/evaluacion/preguntas_eval.jsonl`: `29092a2f3928a691b374bc06a954e9b1fca7dd59116ff5386fcc5a67f7c22db9`
   - `datos/comparacion/preguntas_comparacion.jsonl`: `6810b00a5c28fd29d827fe92acf3ee06baa69d3567b2e9a4275d3d81484c2eff`
2. Después se escribieron las 120 preguntas de entrenamiento, evitando los temas puntuales de las protegidas (por ejemplo, no hay preguntas de entrenamiento sobre los estados del disyuntor, la definición de Sidecar ni los enfoques de una saga).
3. La sección 12 compara cada pregunta de entrenamiento con las 28 protegidas: coincidencia literal normalizada, similitud de Jaccard ≥ 0.5 entre palabras de contenido, misma topología en preguntas de cálculo y coseno ≥ 0.85 con bge-m3. El resultado queda en `resultados/reporte_fuga.md`.
4. Toda pregunta marcada se reescribe o se elimina y la verificación se repite hasta obtener cero marcas. Ejemplo: T011 («¿Qué desafíos tiene una arquitectura de n niveles?») se reescribió porque se parecía a E08 y E10.
5. El banco few-shot se arma con los mismos 120 ejemplos, así que hereda la verificación.
6. Las reglas del clasificador se ajustaron solo con las preguntas de entrenamiento, no con las de comparación.

**Sobre el contenido del dataset:** los fragmentos de los ejemplos de entrenamiento (`datos/entrenamiento/fragmentos_entrenamiento.jsonl`) son paráfrasis propias de los temas del corpus, escritas para enseñar la forma de responder: secciones por tipo, viñetas, citas `[n]` solo a fragmentos existentes y cifras exactas de la herramienta. Incluyen fragmentos irrelevantes (distractores) para que el modelo aprenda a no citarlos, y cuatro casos en que la respuesta correcta es decir que los fragmentos no tienen la información. Las respuestas de cálculo se generan con la salida real de la herramienta.

## Despliegue en el VPS

VPS con al menos 4 vCPU y 8 GB de RAM (Ubuntu 24.04).

```bash
curl -fsSL https://get.docker.com | sh
git clone https://github.com/Miguel-Rogelis/arquibot.git && cd arquibot
cp .env.example .env && nano .env    # TELEGRAM_TOKEN y LLM_MODELO=arqui-ft
# desde tu PC: scp modelos/arqui-ft-q4_k_m.gguf usuario@IP:~/arquibot/modelos/
#              scp corpus/local/*.pdf usuario@IP:~/arquibot/corpus/local/
docker compose up -d --build
docker compose exec ollama ollama pull bge-m3
docker compose exec ollama ollama pull qwen2.5:1.5b
docker compose exec ollama ollama create arqui-base -f /modelos/Modelfile.base
docker compose exec ollama ollama create arqui-ft -f /modelos/Modelfile.ft
docker compose exec bot python -m app.rag
docker compose restart bot
docker compose exec bot python -m app.comparar
docker compose logs -f bot
```

Los contenedores usan `restart: unless-stopped`. Ollama no publica puertos: solo el bot lo alcanza por la red interna de Docker.

## Licencias

Código: MIT. Páginas de Microsoft Learn en `corpus/web/`: CC BY 4.0, © Microsoft, con atribución en `corpus/FUENTES.md`. Los documentos de `corpus/local/` no se distribuyen.
