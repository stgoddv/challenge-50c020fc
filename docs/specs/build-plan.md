# Plan de construcción

En qué orden se construyó: primero el recorrido completo con la regla simple, que solo busca palabras clave; después el modelo; y la medición oficial al final ([D106](minor-decisions.md#d106)). Así siempre hubo algo funcionando.

| # | Etapa | Termina cuando |
|---|---|---|
| 0 | Base | `docs/` aprobados, y las comprobaciones automáticas corren en cada PR: pruebas, linter, formato, búsqueda de secretos ([D114](minor-decisions.md#d114)) y dependencias con fallas conocidas ([D115](minor-decisions.md#d115)). Una subida de prueba a `main` es rechazada |
| 1 | Preparación | Están las reglas que evalúan y deciden, y los [casos propios](../../data/trap-cases/README.md) y las 30 notas de desarrollo con su respuesta esperada ([quién las leyó](evaluation-plan.md#7-cómo-se-mide)) |
| 2 | [MVP](#2-mvp), en seis pasos | Cierran los seis pasos |
| 3 | [Medición oficial](measurement.md#la-medición-oficial) y primera versión | El reporte oficial está publicado y se cumplen CA1 a CA7, en esa medición o en una posterior que se publica al lado |
| 4 | [Mejoras opcionales](../roadmap.md#4-mejoras-opcionales) | No hay fin: se toman por relevancia |
| 5 | [Camino a producción](../roadmap.md#5-camino-a-producción) | Solo se describe |

**Estado:** terminadas las etapas 0 a 3, con [tres mediciones](../../reports/README.md).

Las 30 notas de desarrollo son las del paquete que no traen respuesta oficial. Las otras 30 son las notas oficiales, que sirven solo para medir. Las respuestas de las primeras están en `data/expected/unlabeled-notes.csv`, con las mismas columnas que las oficiales.

## 2. MVP

Construye lo que piden las reglas R1 a R8. CA1, CA7 y parte de CA3 solo se comprueban en la etapa 3, con las notas oficiales. La verificación se programó antes que el modelo, para que nunca se aceptara una respuesta sin comprobarla.

| # | Paso | Qué se puede hacer al terminarlo | Cubre |
|---|---|---|---|
| 1 | Lectura y ocultamiento | Leer las notas elegidas y ocultar los datos personales. Va primero: impide abrir por descuido las oficiales, y nada llega a un modelo sin pasar por aquí | R6 · HU4 · RF1, RF2 · CA3 |
| 2 | Regla simple, base y comando de evaluar | Correr las notas de principio a fin sin modelo, y guardar los resultados. Incluye interpretar números y fechas, buscar citas, y el conteo previo, que se detiene antes de enviar | R1, R2, R4 · RF3, RF5 · CA4, CA5 |
| 3 | Medir | Comparar una corrida con las respuestas esperadas y obtener el reporte | R8 · HU5 · RF10 |
| 4 | Modelo, extracción y grabación | Obtener los datos con el modelo, y repetir una corrida sin él. El reporte informa el tiempo por nota | R2, R8 · RF3, RF11 |
| 5 | Verificación | Aceptar solo lo que la nota respalda, y ajustar | R3, R5 · RF4 · CA2 |
| 6 | Avisos y vistas | Generar avisos, leerlos, responderlos, y ver el detalle de un paciente y los datos que faltan. El reporte pasa a comprobar los avisos | R7 · HU1, HU2, HU3 · RF6 a RF9 · CA6 |

Cada paso termina cuando se cumplen los criterios de aceptación de su documento: [evaluar](evaluate-notes.md), [verificar](verification.md), [medir](measurement.md), [avisar](alerts.md) y [consultar](queries.md). Además:

- el reporte detecta fallas puestas a propósito: una cita alterada, un dato personal, un candidato descartado y, desde el paso 6, un aviso largo;
- una prueba pone un dato personal en una nota defectuosa, y no aparece en ninguna salida;
- todas las combinaciones de valores y motivos caben en un aviso de 60 palabras. Es lo primero que se prueba en el paso 6;
- las respuestas oficiales no se abren en esta etapa, y el comando de medir no las acepta hasta terminarla ([D123](minor-decisions.md#d123)).

### Ajustar el modelo

Al cerrar el paso 5 se corren las 30 notas de desarrollo y las 14 de ajuste, que escribimos nosotros. La meta es la de la medición oficial: 27 de 30 resultados correctos, 9 de 10 candidatos detectados y ningún paciente descartado por error.

- Una **ronda** es mirar los errores, corregir y correr todo otra vez. Se permiten dos ([D108](minor-decisions.md#d108)).
- Si tras las dos no llega a 27 de 30, se prueba Claude Haiku como modelo principal ([D10](../decisions.md#d10)).
- Si queda un descarte falso, la forma de escribir que lo causa pasa a «revisar», que es lo que pide R5.

**Qué dio.** No hizo falta ajustar nada: el 2026-12-19, con las primeras instrucciones, el modelo local llegó a la meta. Haiku se agregó después, como [opción](../decisions.md#d10) para quien no puede correr el modelo local, y dio lo mismo: 30 de 30 y 14 de 14, sin descartes por error
([detalle](../research/model-access-tests.md#claude--p-dentro-del-sistema)). La tabla es del modelo local.

| | 30 notas de desarrollo | 14 notas de ajuste |
|---|---|---|
| Resultados correctos, asistente | 30 | 14 |
| Resultados correctos, regla simple | 30 | 12 |
| Pacientes descartados por error, asistente | 0 | 0 |
| Citas literales, asistente | 214 de 214 | 96 de 96 |
| Notas no procesadas, asistente | 0 | 0 |
| Correctas por completo, asistente | 30 | 14 |
| Correctas por completo, regla simple | 30 | 12 |
| Tiempo por nota, mediana y máximo | 5,7 y 6,3 s | 6,0 y 16,0 s |

**Qué no demuestra.** No dice cuánto acierta el asistente con notas nuevas, con ninguno de los dos modelos:

- con esas 30 notas se construyó el sistema, y están escritas de forma tan pareja que la regla simple también las acierta todas;
- 6 de las 14 notas de ajuste ya se habían corrido con las mismas instrucciones ([prueba](../research/model-access-tests.md#con-las-instrucciones-definitivas)). No se cambió nada por lo que dieron, pero no eran nuevas;
- las dos notas que separan al asistente de la regla son una insulina suspendida y la de un familiar. Que no las descarte es lo que se buscaba, y son solo dos.

### Si algo falla

Se mira con las notas de desarrollo y los casos propios, nunca con las oficiales. Se cambia una cosa a la vez y se vuelve a probar todo.

| Si las pruebas muestran… | Se prueba primero |
|---|---|
| Un dato personal cubierto que queda a la vista | Ajustar las reglas. Si no basta, un modelo local que busque nombres y solo agregue hallazgos |
| El modelo extrae mal | Mejorar las instrucciones. Si no basta, Haiku, y después dividir la pregunta en varias llamadas |
| **Un** paciente descartado por error | La [posible regla](possible-rules.md#posibles-reglas-si-aparecen-casos) que lo evita. Si no hay, que esa redacción vaya a «revisar». Si no basta, un segundo modelo que confirme los descartes |
| Menos de 27 de 30 por notas claras en «revisar», o un uso de insulina claro que no excluye | La [posible regla](possible-rules.md#posibles-reglas-si-aparecen-casos) para esa redacción |
| La cita es de otra frase, porque el mismo trozo aparece dos veces | Pedir al modelo también el número de la frase |
| Una falla de un tipo que los casos no cubren | Escribir casos de ese tipo |
