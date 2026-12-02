# Criterio de comparación (declarado antes de medir)

- **Autor:** Miguel Ángel Rogelis Caballero
- **Fecha de declaración:** 2026-12-01 (la fecha del commit de este archivo es anterior a la de `resultados/comparacion_*.md`)

## Qué se compara

- **Ruta 1:** el modelo base `arqui-base` (Qwen2.5-1.5B-Instruct, Q4_K_M) contra el modelo ajustado `arqui-ft` (el mismo modelo con el adaptador LoRA fusionado, Q4_K_M).
- **Ruta 2 (plan B):** el mismo modelo sin banco de ejemplos contra el mismo modelo con few-shot dinámico seleccionado por tipo de pregunta.

## Qué se mide (y qué no)

Se mide la **forma** de la respuesta, no el conocimiento factual. Con un dataset de este tamaño, ni el fine-tuning ni el few-shot aportan conocimiento confiable; esa función la cumple el corpus del RAG.

Cada respuesta recibe 0 o 1 en cada métrica que aplica a su tipo. Las métricas se calculan con código (`app/metricas.py`) sobre el texto del modelo, antes de que el agente agregue la lista de fuentes.

| Métrica | Aplica a | Vale 1 si… |
|---|---|---|
| **Formato** | conceptual, patron, compromiso, calculo | contiene todas las etiquetas de su tipo definidas en `docs/formato_respuesta.md` |
| **Estructura** | conceptual, patron, compromiso, calculo | las etiquetas están en el orden prescrito, hay viñetas en la sección que las exige y la respuesta tiene entre 60 y 300 palabras |
| **Uso correcto de la herramienta** | calculo | la respuesta reporta la disponibilidad total exacta que devolvió la herramienta (con al menos 2 decimales) |
| **Citación de fuentes** | conceptual, patron, compromiso | cita al menos un fragmento con `[n]` y todas sus citas corresponden a fragmentos entregados |

El **puntaje** de una respuesta es el promedio de sus métricas aplicables. Se reportan los totales por métrica, el puntaje medio y la latencia de cada versión.

## Condiciones

- Las mismas 10 preguntas (`datos/comparacion/preguntas_comparacion.jsonl`), que no aparecen literalmente ni reformuladas en el dataset ni en el banco (sección 12 del notebook y `resultados/reporte_fuga.md`).
- El mismo prompt de sistema (`app/prompts.py`).
- Los mismos fragmentos recuperados: cada pregunta se prepara una sola vez y esa preparación se entrega a ambas versiones.
- La misma temperatura (0.2), la misma semilla (42), el mismo límite de tokens (600) y el mismo tamaño de contexto (8192).
- Solo varía el elemento evaluado: los pesos (Ruta 1) o la presencia de ejemplos en el prompt (Ruta 2).

## Latencia

Se reporta la latencia promedio de las 10 preguntas y las características del servidor (vCPU, RAM, CPU). La primera llamada a cada modelo, que incluye cargarlo en memoria, se reporta aparte como arranque. Si se usa un endpoint externo con escalado a cero, su arranque en frío se reporta aparte.
