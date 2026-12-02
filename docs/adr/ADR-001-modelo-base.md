---
id: adr-001-modelo-base
titulo: "ADR-001 Selección del modelo base"
autor: "Miguel Ángel Rogelis Caballero"
---

# ADR-001 Selección del modelo base

- **Estado:** aceptado
- **Fecha:** 2026-11-24
- **Autor:** Miguel Ángel Rogelis Caballero

## Contexto

El agente debe redactar sus respuestas finales con un modelo de pesos abiertos ajustado con LoRA o QLoRA (Ruta 1). Las restricciones son:

- El modelo base debe tener entre 1 000 y 4 000 millones de parámetros.
- Debe ejecutarse cuantizado en un VPS sin GPU de 4 vCPU y 8 GB de RAM, junto con el modelo de embeddings, la base vectorial y el agente.
- Las respuestas son en español y se construyen sobre fragmentos recuperados, no sobre el conocimiento del modelo.
- El entrenamiento se hace en Google Colab con una GPU T4 gratuita.
- La comparación exige servir el modelo base y el ajustado en las mismas condiciones.

## Alternativas consideradas

1. **Qwen2.5-1.5B-Instruct.** Licencia Apache 2.0, soporte multilingüe que incluye español, contexto de 32 768 tokens, cuantizaciones GGUF disponibles y soporte directo en Unsloth y Ollama.
2. **Qwen2.5-3B-Instruct.** Mejor calidad de redacción, pero cerca del doble de cómputo por token en CPU y licencia Qwen Research, más restrictiva.
3. **Llama-3.2-3B-Instruct.** Buena calidad, pero acceso condicionado en Hugging Face (aceptar la licencia comunitaria de Llama 3.2) y mayor costo en CPU.
4. **Gemma-3-1B-it.** Muy liviano, pero con menos capacidad para seguir un formato estructurado en español.
5. **Qwen3-1.7B.** Comparable en tamaño, pero su modo de razonamiento ("thinking") agrega complejidad al formato de entrenamiento y a la plantilla de chat.

## Decisión

Se usa **Qwen2.5-1.5B-Instruct** como modelo base.

- Ajuste: QLoRA con Unsloth (adaptador de rango 16) sobre la versión cuantizada a 4 bits, en Colab.
- Servicio: el adaptador se fusiona con el modelo base y se exporta a GGUF Q4_K_M (≈ 1 GB) para Ollama.
- El modelo base de la comparación se sirve con la misma cuantización (Q4_K_M), la misma temperatura (0.2), la misma semilla (42) y el mismo tamaño de contexto (8192).

Función de cada modelo en el sistema:

| Modelo | Función | Dónde corre |
|---|---|---|
| Qwen2.5-1.5B-Instruct ajustado (`arqui-ft`) | Redacta la respuesta final a partir de fragmentos o del resultado de la herramienta | Ollama en el VPS |
| Qwen2.5-1.5B-Instruct base (`arqui-base`) | Línea base para la comparación | Ollama en el VPS |
| bge-m3 | Convierte fragmentos y preguntas en vectores para el RAG (multilingüe) | Ollama en el VPS |
| Reglas en Python (`app/clasificador.py`) | Clasifica la pregunta y decide la acción | Proceso del agente |
| LLM de respaldo (opcional) | Clasifica solo cuando ninguna regla coincide | Configurable: el mismo Ollama o una API |

## Consecuencias

- **Positivas:** cabe con holgura en 8 GB de RAM junto al resto del sistema; la inferencia en CPU es viable; la licencia permite publicar el adaptador.
- **Negativas:** poco conocimiento paramétrico y redacción más simple que un modelo grande. Por eso el contenido sale siempre de los fragmentos del RAG y el fine-tuning se usa solo para la forma de la respuesta.
- **Riesgo:** si la calidad no alcanza, la alternativa es Qwen2.5-3B-Instruct con el mismo pipeline. Ese cambio exige reentrenar el adaptador, porque el fine-tuning queda atado al modelo base.
