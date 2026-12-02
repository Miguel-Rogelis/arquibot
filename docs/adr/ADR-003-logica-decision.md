---
id: adr-003-logica-decision
titulo: "ADR-003 Criterio de la lógica de decisión"
autor: "Miguel Ángel Rogelis Caballero"
---

# ADR-003 Criterio de la lógica de decisión

- **Estado:** aceptado
- **Fecha:** 2026-11-24
- **Autor:** Miguel Ángel Rogelis Caballero

## Contexto

En cada consulta el agente debe decidir si recupera documentos del corpus, ejecuta la herramienta de disponibilidad o responde directamente. La lógica debe ser explicable línea por línea, quedar registrada en trazas y no agregar latencia innecesaria: en CPU cada llamada al modelo cuesta segundos. Un modelo de 1.5B parámetros no es confiable como enrutador mediante llamadas a funciones.

## Alternativas consideradas

1. **Enrutador con LLM** (el modelo elige la herramienta con function calling). Es flexible, pero opaco, agrega una llamada al modelo por consulta y es poco confiable con modelos pequeños.
2. **Reglas explícitas** con expresiones regulares. Son deterministas, rápidas y se pueden probar con pruebas unitarias, pero fallan ante paráfrasis que no anticipan.
3. **Clasificador por similitud** de embeddings contra ejemplos etiquetados. Generaliza mejor, pero es menos explicable y se confunde con la recuperación del RAG.
4. **Híbrido:** reglas primero y un LLM de respaldo solo cuando ninguna regla coincide.

## Decisión

Se adopta la alternativa 4 (híbrido), con este orden explícito:

1. Si el mensaje contiene una topología (`serie(...)`, `paralelo(...)`, `kden(...)`) o palabras de disponibilidad junto a un número → tipo **calculo** → acción **herramienta**.
2. Se cuentan las reglas que coinciden para cada tipo: compromiso, patron, conceptual y directo.
3. **directo** solo gana si es lo único que coincide: un saludo seguido de una pregunta técnica no es directo.
4. Entre compromiso, patron y conceptual gana el que más reglas cumple; en empate, el más específico (compromiso > patron > conceptual). Los tres llevan a la acción **rag**.
5. Si ninguna regla coincide: se consulta el LLM de respaldo si está activado; si no, una pregunta con palabras del dominio va a **conceptual** y el resto a **directo**.

Además, hay dos mecanismos de corrección:

- **Reencaminamiento automático:** si la clasificación fue cálculo pero no hay topología que calcular y la pregunta también coincide con reglas de contenido, el agente cambia a RAG y lo anota en la traza.
- **Corrección manual:** el comando `/corregir rag|calc|directo` repite la última pregunta forzando el camino y la nueva traza referencia a la traza corregida.

En RAG, si ningún fragmento supera el umbral de similitud, el agente responde que el corpus no tiene la información en lugar de usar el conocimiento del modelo.

## Consecuencias

- **Positivas:** cada decisión es reproducible, tiene pruebas unitarias (`tests/test_arquibot.py` y sección 6 del notebook) y queda en la traza con la regla que la produjo.
- **Negativas:** las reglas hay que mantenerlas; una pregunta formulada de forma inesperada puede clasificarse mal.
- **Mitigación:** las clasificaciones incorrectas se detectan en las trazas, se corrigen agregando o ajustando una regla, y la corrección queda versionada en el repositorio junto con una prueba que la cubre.
