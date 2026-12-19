# Roadmap

Primero el recorrido completo con la regla simple, después el modelo, y la medición oficial al final ([D106](design/minor-decisions.md#d106)).

| # | Etapa | Termina cuando |
|---|---|---|
| 0 | [Base](#0-base) | `docs/` aprobados, las comprobaciones automáticas corren en cada PR y una subida de prueba a `main` es rechazada |
| 1 | [Preparación](#1-preparación) | Están las reglas que evalúan y deciden, y los casos con su respuesta esperada |
| 2 | [MVP](#2-mvp), en seis pasos | Cierran los seis pasos |
| 3 | [Medición](#3-medición-y-primera-versión) y primera versión | El reporte oficial está publicado y se cumplen CA1 a CA7, en esa medición o en una posterior que se publica al lado |
| 4 | [Mejoras opcionales](#4-mejoras-opcionales) | No hay fin: se toman por relevancia |
| 5 | [Camino a producción](#5-camino-a-producción) | Solo se describe |

**Estado:** etapa 0 terminada, y programadas las reglas que evalúan y deciden, y los seis pasos del MVP. Falta la medición oficial. La verificación se programó antes que el modelo, para que nunca se aceptara una respuesta sin comprobarla, y [no hubo que ajustar](#ajustar-el-modelo).

## 0. Base

- `docs/` en limpio y aprobados.
- En cada PR: pruebas, linter, formato, búsqueda de secretos ([D114](design/minor-decisions.md#d114)) y de dependencias con fallas conocidas ([D115](design/minor-decisions.md#d115)).
- Dos controles para `main` ([D110](design/minor-decisions.md#d110)).

## 1. Preparación

1. **Evaluar criterios y decidir,** con los tipos comunes y los datos del estudio. Terminado.
2. **[Casos propios](../data/trap-cases/README.md):** los de ajuste, que se usan durante el desarrollo, y los reservados, que escribe otro agente en un archivo aparte que nadie corre hasta congelar.
3. **Lectura a ciegas.** Terminado. Una persona leyó 10 de las 30 notas sin etiqueta, sin ver ninguna propuesta, y no encontró criterios mal entendidos ([D99](design/minor-decisions.md#d99)). Cómo fue, y en qué no es del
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

Cada paso termina cuando se cumplen los criterios de aceptación de su documento: [evaluar](design/evaluate-notes.md), [verificar](design/verification.md), [medir](design/measurement.md),
[avisar](design/alerts.md) y [consultar](design/queries.md). Además:

- el reporte detecta fallas puestas a propósito: una cita alterada, un dato personal, un candidato descartado y, desde el paso 6, un aviso largo;
- una prueba pone un dato personal en una nota defectuosa y no aparece en ninguna salida;
- todas las combinaciones de valores y motivos caben en un aviso de 60 palabras. Es lo primero que se prueba en el paso 6;
- las respuestas oficiales no se abren en esta etapa, y el comando de medir no las acepta ([D123](design/minor-decisions.md#d123)): se prueba con los casos de ajuste y las notas sin etiqueta.

El README se escribe a medida que se avanza. Si algo cambia lo diseñado, se ajusta `docs/` en el mismo PR.

### Ajustar el modelo

Al cerrar el paso 5 se corren las 30 notas sin etiqueta y los casos de ajuste. La meta es la de la medición oficial: 27 de 30 resultados correctos, 9 de 10 candidatos detectados y ningún paciente descartado por error.

- Una **ronda** es mirar los errores, corregir y correr todo otra vez. Son dos ([D108](design/minor-decisions.md#d108)).
- Si tras las dos no llega a 27 de 30, se prueba Haiku como modelo principal ([D10](decisions.md#d10)).
- Si queda un descarte falso, la forma de escribir que lo causa pasa a «revisar», que es lo que pide R5.

**Qué dio.** El 2026-12-19, con las primeras instrucciones y sin cambiar nada. No se usó ninguna de las dos rondas, y Haiku no hizo falta para llegar a la meta: se agregó después, como una [opción](decisions.md#d10) para quien no puede correr el modelo local. Con él, sin cambiar nada, el resultado fue el mismo: 30 de 30 y 14 de 14, sin descartes por error ([detalle](research/model-access-tests.md#claude--p-dentro-del-sistema)). La tabla es del local.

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
- 6 de los 14 casos ya se habían corrido con las mismas instrucciones ([prueba](research/model-access-tests.md#con-las-instrucciones-definitivas)). No se cambió nada por lo que dieron, pero no eran nuevos;
- los dos casos que separan al asistente de la regla son una insulina suspendida y la de un familiar. Que no los descarte es lo que se buscaba, y son solo dos.

### Si algo falla

Se mira con las notas sin etiqueta y los casos propios, nunca con las etiquetadas. Se cambia una cosa a la vez y se vuelve a probar todo.

| Si las pruebas muestran… | Se prueba primero |
|---|---|
| Un dato personal cubierto que queda a la vista | Ajustar las reglas. Si no basta, un modelo local que busque nombres y solo agregue hallazgos |
| El modelo extrae mal | Mejorar las instrucciones. Si no basta, Haiku, y después dividir la pregunta en varias llamadas |
| **Un** paciente descartado por error | La [posible regla](#posibles-reglas-si-aparecen-casos) que lo evita. Si no hay, que esa redacción vaya a «revisar». Si no basta, un segundo modelo que confirme los descartes |
| Menos de 27 de 30 por notas claras en «revisar», o un uso de insulina claro que no excluye | La [posible regla](#posibles-reglas-si-aparecen-casos) para esa redacción |
| La cita es de otra frase, porque el mismo trozo aparece dos veces | Pedir al modelo también el número de la frase |
| Una falla de un tipo que los casos no cubren | Escribir casos de ese tipo |

### Posibles reglas, si aparecen casos

Se pensaron al diseñar y **no están construidas**: ninguna redacción de las 30 notas sin etiqueta las necesita. Mientras tanto, en el asistente esos casos caen en la duda y van a «revisar» ([S21](assumptions.md#s21)), salvo donde se indica. La regla simple decide
sola, y en ellos [puede equivocarse](design/measurement.md#la-regla-simple).

Una se agrega solo si un caso la pide, de a una, con su prueba y con la frase de los requisitos que la justifica. **La lista no es exhaustiva:** sirve para no partir de cero.

«Revisar» supone que el modelo entiende la frase. Si se equivoca, el código puede leer lo mismo: en «suspendió insulina» ve un uso, y entonces se **descarta**. Los [casos propios](../data/trap-cases/README.md) lo prueban, y si ocurre, la
regla se agrega.

| Posible regla | La pediría una nota como… | Mientras tanto |
|---|---|---|
| Insulina suspendida, de forma clara: no la usa. Retomada: la usa | «Suspendió insulina en marzo» | «Revisar» |
| Un plan o una invitación no es un hecho, y un uso de hoy manda sobre un plan | «Se evaluará iniciar insulina», «invitado a otro estudio» | «Revisar» |
| Un dato de un familiar no es del paciente | «Su madre usa insulina» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| Marcas de insulina escritas sin la palabra «insulina» | «Lantus 10 UI en la noche» | «Revisar», si el modelo la reconoce. Si no, un candidato falso |
| Leer plazos relativos | «Diabetes tipo 2 hace 5 años», «terminó otro estudio hace 3 meses» | «Revisar» |
| Con dos exámenes, cuál manda; y qué hacer con uno «previo» o «al diagnóstico» | «HbA1c 8,1 % en agosto. HbA1c 7,3 % en noviembre», «HbA1c 11,2 % al diagnóstico» | El primero, «revisar». El segundo se lee como actual, y **puede descartar** |
| Equivalencias de la función renal | «Función renal normal», «en diálisis», «sin insuficiencia renal» | «Revisar» |
| Algo más entre el nombre de un examen y su número | «HbA1c de 8,4 %», «VFG (CKD-EPI) 72» | «Revisar» |
| Números con signo u otras unidades | «VFG > 60 mL/min», HbA1c en mmol/mol | «Revisar». Otra unidad escrita sin «/», como «HbA1c 66 mmol», **puede descartar** |
| Un rango no es un solo número | «HbA1c 7,2 - 7,8 %» | Se lee el primer número, y **puede descartar** |
| Una meta o un riesgo no es un resultado | «HbA1c 7,0 % como meta», «riesgo de insuficiencia renal grave» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| La fecha separada de su nombre por una coma | «Diabetes tipo 2, diagnosticada en 2015» | «Revisar» |
| Rechazar valores o fechas imposibles | «HbA1c 84 %», un diagnóstico de 2027 | Se lee como está, y **puede descartar** |
| Separar la fecha del diagnóstico de otra que va con la diabetes | «Diabetes tipo 2 en tratamiento desde febrero de 2026» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| Separar la edad de una duración | «Paciente con diabetes de 20 años de evolución» | «Revisar», o **puede descartar** si el modelo se equivoca |
| Más formas de negar, y hasta dónde llega un «no» | «Niega uso de insulina», «sin hipoglicemias con insulina NPH» | «Revisar». «Insulina: no» y «no tiene diabetes tipo 1» **pueden descartar** si el modelo se equivoca |
| Abreviaturas y otros nombres | «DM2», «Hb glicosilada», «s/ insulina», «embarazada», «mujer de 58 años», «ha participado» | «Revisar». Con «ha participado», un candidato falso si otra frase niega la participación de hoy |
| Usos de la palabra que no son el criterio | «Resistencia a la insulina», «embarazo en 2015» | «Revisar» |
| Avisar que el modelo omitió un dato que la nota sí trae | Responde que no hay HbA1c, y la nota trae una | «Revisar», y el motivo dice que falta el dato |

## 3. Medición y primera versión

1. **Antes de congelar,** la lista de [lo que debe estar hecho](evaluation-plan.md#qué-debe-estar-hecho-antes-de-la-primera-medición), con la revisión de seguridad y privacidad del código. Lo último es habilitar las
   respuestas oficiales.
2. **Congelar:** una etiqueta de git ([D102](design/minor-decisions.md#d102)). El README dice cuál se midió.
3. **Medición oficial,** como está en [medir el asistente](design/measurement.md#la-medición-oficial).
4. **Si falla una condición obligatoria,** como CA1, se publica igual, se corrige la causa y no la nota, se mide otra vez y las dos quedan a la vista
   ([D101](design/minor-decisions.md#d101)). Si solo falla un límite nuestro, se decide si vale la pena corregirlo.
5. **Una persona** revisa las citas y elige los 3 errores que se explican. Conviene que uno muestre por qué la decisión final no debe ser del sistema.
6. **La primera versión** incluye, ya generados para que nadie tenga que ejecutar nada: README, avisos de ejemplo, una salida del recorrido completo, resultado de las pruebas, reporte y grabaciones. Se
   revisa que no tenga secretos ni datos personales.

## 4. Mejoras opcionales

Ninguna cambia los resultados ya medidos. Tras cada una se repite la corrida con la grabación, y debe dar lo mismo.

| Orden | Mejora | Por qué en ese lugar |
|---|---|---|
| 1 | Publicar las reglas de trabajo con agentes, en un `AGENTS.md`. Por confirmar; mientras tanto, git lo ignora | Muestra cómo se trabajó, y no toca código |
| 2 | API local sobre los mismos flujos | Muestra que la separación funciona |
| 3 | Volver a revisar el aviso al guardarlo | Llama a una función que ya existe. Protege si alguien cambia la plantilla |
| 4 | Lista cerrada de motivos al descartar un aviso | Permite aprender en qué se equivoca el sistema |
| 5 | Comparar con otro modelo, como `qwen3.5:4b` | Dice si el resultado depende de ese modelo |

**Ya incluidos en el MVP, aunque son opcionales en los requisitos:** código CIE-10 `E11`, errores por criterio, probar con notas ambiguas, abreviadas o con negaciones, funcionar sin servicios pagados, y validar el sexo con los
códigos oficiales.

## 5. Camino a producción

Se describe, no se construye.

| Tema | Qué haría falta |
|---|---|
| Entrada | Conexión con la ficha clínica, con control de acceso a las notas originales; varias notas por paciente; notas que se corrigen después; registro del origen y límite al largo del texto |
| Ejecución | Una cola por nota, con una lista de fallidas que lleva solo el `nota_id`. Procesar de a pocas para respetar la cuota del proveedor. Límites de uso y de gasto. Saltar una nota si no cambió el texto, el modelo, las instrucciones ni las reglas |
| Modelo | Bedrock o un servidor propio, con retención y uso de datos acordados. Un proveedor de respaldo, medido antes: si responde otro modelo, la evaluación ya no describe lo que se usa |
| Acceso | Login y roles, para que cada médico vea solo a sus pacientes, y registro de quién vio qué |
| Datos | PostgreSQL con tablas casi iguales, cifrado y plazo de borrado. Vigilar el almacenamiento por si alguien guarda notas sin ocultar: un servicio como Amazon Macie detecta y avisa, pero no oculta |
| Privacidad | Ocultar también direcciones, previsión, empleador y número de ficha. Un modelo local que revise una muestra de los textos ya ocultados. Cruzar con los datos de la ficha |
| Avisos | Envío al médico apenas se guarda un resultado, aviso que reemplaza a otro si la nota se vuelve a evaluar, «visto» al abrir una pantalla, y cuál corrida es la vigente |
| Monitoreo | Qué se miraría en uso real: tasa de «revisar», citas rechazadas, fallas del modelo, descartes revisados por una persona y tiempo por nota |
| Calidad | **Una persona revisa una muestra de los «no candidato»:** en uso real nadie ve un descarte falso, así que es la más importante. Medición periódica con su tabla, costo ponderado con pesos acordados con el equipo del estudio, y validación por alguien clínico |
