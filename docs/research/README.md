# Investigaciones

Lo que se buscó antes de decidir. Cada documento parte de una pregunta de ingeniería y dice qué se encontró, qué se decidió, qué tan firme es y con qué fuentes. Son de diciembre de 2026.

| Documento | Pregunta | Sostiene |
|---|---|---|
| [note-redaction.md](note-redaction.md) | Cómo ocultar datos personales sin enviar la nota afuera ni perder datos clínicos | [D7](../decisions.md#d7), [D8](../decisions.md#d8) |
| [extraction-with-quotes.md](extraction-with-quotes.md) | Cómo obtener cada dato con una cita literal, y qué se rompe con cada método | [D2](../decisions.md#d2), [D3](../decisions.md#d3), [D10](../decisions.md#d10) |
| [quote-verification.md](quote-verification.md) | Qué errores quedan cuando la cita existe, y qué puede comprobar el código | [D4](../decisions.md#d4), [D5](../decisions.md#d5) |
| [evaluation-metrics.md](evaluation-metrics.md) | Qué métrica no premia un sistema inaceptable, y qué se puede concluir con 30 notas | [D16](../decisions.md#d16), [D17](../decisions.md#d17) |
| [prompt-language.md](prompt-language.md) | En qué idioma escribir las instrucciones si las notas están en español | [D27](../specs/minor-decisions.md#d27) |
| [model-access-tests.md](model-access-tests.md) | Si se puede ajustar y medir con una suscripción o un modelo local, y en qué difiere de la API | [D10](../decisions.md#d10) |

**Cómo leerlas.** La evidencia sobre extraer y verificar viene casi toda de notas en inglés, de otros modelos o de tareas parecidas pero no iguales. La de ocultar datos sí incluye textos clínicos en español, y uno chileno. Sirve para elegir por dónde partir, no para saber cuánto acertará este sistema: eso lo dirá la
[medición](../specs/evaluation-plan.md).
