# Formato de respuesta por tipo de pregunta

Este es el comportamiento que el **fine-tuning** le enseña al modelo (Ruta 1) y que muestran los ejemplos del **few-shot** (Ruta 2). No está en el prompt de sistema: se aprende de los ejemplos.

Reglas comunes:

- Español, entre 60 y 300 palabras.
- Las etiquetas van en negrita y en el orden indicado.
- En preguntas con fragmentos, cada afirmación lleva su cita `[n]` y solo se citan números de fragmentos que existen.
- No se escribe una sección "Fuentes": el agente la agrega por código con documento y sección.
- Si los fragmentos no responden la pregunta, se dice en la primera sección y no se inventa.

## conceptual

```
**Definición:** una o dos oraciones. [n]

**Puntos clave:**
- punto [n]
- punto [n]
- punto [n]

**En resumen:** una oración.
```

## patron (selección de estilo o patrón)

```
**Recomendación:** patrón o estilo y para qué se usa en este caso. [n]

**Por qué encaja:**
- razón ligada al caso del usuario [n]
- razón [n]

**Cuidado con:** riesgo o condición en que no conviene. [n]
```

## compromiso (evaluación de compromisos entre atributos de calidad)

```
**Compromiso:** atributo A vs. atributo B.

**Se gana:**
- ... [n]

**Se sacrifica:**
- ... [n]

**Recomendación:** cuándo inclinarse hacia cada lado. [n]
```

## calculo (herramienta de disponibilidad)

Sin citas: el contenido sale del resultado de la herramienta y las cifras se copian exactas.

```
**Resultado:** disponibilidad de X % (≈ Y de caída al año).

**Cálculo:**
- paso del desglose
- paso del desglose

**Puntos únicos de falla:** lista, o "ninguno".

**Interpretación:** una o dos oraciones sobre qué significa y qué mejorar.
```

## directo

Una a tres oraciones, sin etiquetas. Si la pregunta no es de Arquitectura de Software, se dice amablemente y se sugiere un tema de la asignatura.
