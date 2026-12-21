# Plan de construcción

Primero el recorrido completo con la regla simple, después el modelo, y la medición oficial al final ([D106](minor-decisions.md#d106)).

| # | Etapa | Termina cuando |
|---|---|---|
| 0 | [Base](#0-base) | `docs/` aprobados, las comprobaciones automáticas corren en cada PR y una subida de prueba a `main` es rechazada |
| 1 | [Preparación](#1-preparación) | Están las reglas que evalúan y deciden, y los casos con su respuesta esperada |
| 2 | [MVP](#2-mvp), en seis pasos | Cierran los seis pasos |
| 3 | [Medición](#3-medición-y-primera-versión) y primera versión | El reporte oficial está publicado y se cumplen CA1 a CA7, en esa medición o en una posterior que se publica al lado |
| 4 | [Mejoras opcionales](../roadmap.md#4-mejoras-opcionales) | No hay fin: se toman por relevancia |
| 5 | [Camino a producción](../roadmap.md#5-camino-a-producción) | Solo se describe |

**Estado:** etapa 0 terminada, y programadas las reglas que evalúan y deciden, y los seis pasos del MVP. De la etapa 3 están hechas tres mediciones oficiales, con sus [reportes](../../reports/README.md): la segunda, por una [corrección](minor-decisions.md#d150), y la tercera, para comparar las [formas de confirmar un dato](verification.md#elegir-cómo-se-confirma-cada-dato). La verificación se programó antes que el modelo, para que nunca se aceptara una respuesta sin comprobarla, y [no hubo que ajustar](#ajustar-el-modelo).

## 0. Base

- `docs/` en limpio y aprobados.
- En cada PR: pruebas, linter, formato, búsqueda de secretos ([D114](minor-decisions.md#d114)) y de dependencias con fallas conocidas ([D115](minor-decisions.md#d115)).
- Dos controles para `main` ([D110](minor-decisions.md#d110)).

## 1. Preparación

1. **Evaluar criterios y decidir,** con los tipos comunes y los datos del estudio. Terminado.
2. **[Casos propios](../../data/trap-cases/README.md):** los de ajuste, que se usan durante el desarrollo, y los reservados, que escribe otro agente en un archivo aparte que nadie corre hasta congelar.
3. **Lectura a ciegas.** Terminado. Una persona leyó 10 de las 30 notas sin etiqueta, sin ver ninguna propuesta, y no encontró criterios mal entendidos ([D99](minor-decisions.md#d99)). Cómo fue, y en qué no es del
   todo a ciegas, está en el [plan](evaluation-plan.md#7-cómo-se-mide).
4. **Respuestas esperadas de las 30 notas sin etiqueta:** resultado y valor de los 7 criterios, en `data/expected/unlabeled-notes.csv`, con las mismas columnas que las oficiales. Terminado.
   Una persona leyó 10. Las otras 20 las leyó un modelo, y una persona no las revisó.

El punto 2 puede avanzar junto con el MVP. Tiene que estar listo antes de ajustar las instrucciones del modelo.

## 2. MVP

Construye lo que piden R1 a R8. CA1, CA7 y parte de CA3 solo se comprueban en la etapa 3, con las notas oficiales.

| # | Paso | Qué se puede hacer al terminarlo | Cubre |
|---|---|---|---|
| 1 | Lectura y ocultamiento | Leer las notas elegidas y ocultar los datos personales. Va primero: impide abrir por descuido las etiquetadas, y nada llega a un modelo sin pasar por aquí | R6 · HU4 · RF1, RF2 · CA3 |
| 2 | Regla simple, base y comando de evaluar | Correr las notas de principio a fin sin modelo, y guardar los resultados. Incluye interpretar números y fechas, buscar citas, y el conteo previo, que se detiene antes de enviar | R1, R2, R4 · RF3, RF5 · CA4, CA5 |
| 3 | Medir | Comparar una corrida con las respuestas esperadas y obtener el reporte | R8 · HU5 · RF10 |
| 4 | Modelo, extracción y grabación | Obtener los datos con el modelo, y repetir una corrida sin él. El reporte informa el tiempo por nota, o el costo si el servicio es pagado | R2, R8 · RF3, RF11 |
| 5 | Verificación | Aceptar solo lo que la nota respalda, y ajustar | R3, R5 · RF4 · CA2 |
| 6 | Avisos y vistas | Generar avisos, leerlos, responderlos, y ver el detalle de un paciente y los datos que faltan. El reporte pasa a comprobar los avisos | R7 · HU1, HU2, HU3 · RF6 a RF9 · CA6 |

Cada paso termina cuando se cumplen los criterios de aceptación de su documento: [evaluar](evaluate-notes.md), [verificar](verification.md), [medir](measurement.md),
[avisar](alerts.md) y [consultar](queries.md). Además:

- el reporte detecta fallas puestas a propósito: una cita alterada, un dato personal, un candidato descartado y, desde el paso 6, un aviso largo;
- una prueba pone un dato personal en una nota defectuosa y no aparece en ninguna salida;
- todas las combinaciones de valores y motivos caben en un aviso de 60 palabras. Es lo primero que se prueba en el paso 6;
- las respuestas oficiales no se abren en esta etapa, y el comando de medir no las acepta hasta terminarla ([D123](minor-decisions.md#d123)): se prueba con los casos de ajuste y las notas sin etiqueta.

El README se escribe a medida que se avanza. Si algo cambia lo diseñado, se ajusta `docs/` en el mismo PR.

### Ajustar el modelo

Al cerrar el paso 5 se corren las 30 notas sin etiqueta y los casos de ajuste. La meta es la de la medición oficial: 27 de 30 resultados correctos, 9 de 10 candidatos detectados y ningún paciente descartado por error.

- Una **ronda** es mirar los errores, corregir y correr todo otra vez. Son dos ([D108](minor-decisions.md#d108)).
- Si tras las dos no llega a 27 de 30, se prueba Haiku como modelo principal ([D10](../decisions.md#d10)).
- Si queda un descarte falso, la forma de escribir que lo causa pasa a «revisar», que es lo que pide R5.

**Qué dio.** El 2026-12-19, con las primeras instrucciones y sin cambiar nada. No se usó ninguna de las dos rondas, y Haiku no hizo falta para llegar a la meta: se agregó después, como una [opción](../decisions.md#d10) para quien no puede correr el modelo local. Con él, sin cambiar nada, el resultado fue el mismo: 30 de 30 y 14 de 14, sin descartes por error ([detalle](../research/model-access-tests.md#claude--p-dentro-del-sistema)). La tabla es del local.

| | 30 notas sin etiqueta | 14 casos de ajuste |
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
- 6 de los 14 casos ya se habían corrido con las mismas instrucciones ([prueba](../research/model-access-tests.md#con-las-instrucciones-definitivas)). No se cambió nada por lo que dieron, pero no eran nuevos;
- los dos casos que separan al asistente de la regla son una insulina suspendida y la de un familiar. Que no los descarte es lo que se buscaba, y son solo dos.

### Si algo falla

Se mira con las notas sin etiqueta y los casos propios, nunca con las etiquetadas. Se cambia una cosa a la vez y se vuelve a probar todo.

| Si las pruebas muestran… | Se prueba primero |
|---|---|
| Un dato personal cubierto que queda a la vista | Ajustar las reglas. Si no basta, un modelo local que busque nombres y solo agregue hallazgos |
| El modelo extrae mal | Mejorar las instrucciones. Si no basta, Haiku, y después dividir la pregunta en varias llamadas |
| **Un** paciente descartado por error | La [posible regla](possible-rules.md#posibles-reglas-si-aparecen-casos) que lo evita. Si no hay, que esa redacción vaya a «revisar». Si no basta, un segundo modelo que confirme los descartes |
| Menos de 27 de 30 por notas claras en «revisar», o un uso de insulina claro que no excluye | La [posible regla](possible-rules.md#posibles-reglas-si-aparecen-casos) para esa redacción |
| La cita es de otra frase, porque el mismo trozo aparece dos veces | Pedir al modelo también el número de la frase |
| Una falla de un tipo que los casos no cubren | Escribir casos de ese tipo |

## 3. Medición y primera versión

1. **Antes de congelar,** la lista de [lo que debe estar hecho](evaluation-plan.md#qué-debe-estar-hecho-antes-de-la-primera-medición), con la revisión de seguridad y privacidad del código. Lo último es habilitar las
   respuestas oficiales.
2. **Congelar:** una etiqueta de git ([D102](minor-decisions.md#d102)). El README dice cuál se midió.
3. **Medición oficial,** como está en [medir el asistente](measurement.md#la-medición-oficial).
4. **Si falla una condición obligatoria,** como CA1, se publica igual, se corrige la causa y no la nota, se mide otra vez y las dos quedan a la vista
   ([D101](minor-decisions.md#d101)). Si solo falla un límite nuestro, se decide si vale la pena corregirlo.
5. **Una persona** revisa las citas y elige los 3 errores que se explican. Conviene que uno muestre por qué la decisión final no debe ser del sistema.
6. **La primera versión** incluye, ya generados para que nadie tenga que ejecutar nada: README, avisos de ejemplo, una salida del recorrido completo, resultado de las pruebas, reporte y grabaciones. Se
   revisa que no tenga secretos ni datos personales.
