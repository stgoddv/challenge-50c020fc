# Roadmap

Casos de prueba primero, spikes cortos en lo incierto, y un MVP que crece por fases ([D106](design/minor-decisions.md#d106)). Un spike es una prueba
acotada, con la meta escrita antes y un tope de intentos. Se justifica si la parte es incierta y su falla es grave; el resto es programar algo conocido.

| # | Etapa | Termina cuando |
|---|---|---|
| 0 | [Base](#0-base) | `docs/` aprobados, las comprobaciones automáticas corren en cada PR y una subida de prueba a `main` es rechazada |
| 1 | [Preparación](#1-preparación) | Hay casos con respuesta esperada, un programa que los compara, y las reglas que evalúan y deciden |
| 2 | [MVP](#2-mvp), en cuatro fases. Los spikes van dentro de la primera | Cierran las cuatro fases |
| 3 | [Medición](#3-medición-y-primera-versión) y primera versión | El reporte oficial está publicado y se cumplen CA1 a CA7, en esa medición o en una posterior que se publica al lado |
| 4 | [Mejoras opcionales](#4-mejoras-opcionales) | No hay fin: se toman por relevancia |
| 5 | [Camino a producción](#5-camino-a-producción) | Solo se describe |

**La medición va antes que las mejoras:** lo que venga después ya no pone nada en riesgo. Ninguna fase del MVP depende de una mejora.

**Estado:** etapa 0 terminada.

## 0. Base

- `docs/` en limpio y aprobados.
- En cada PR: pruebas, linter, formato, búsqueda de secretos ([D114](design/minor-decisions.md#d114)) y de dependencias con fallas conocidas ([D115](design/minor-decisions.md#d115)).
- Dos controles para `main` ([D110](design/minor-decisions.md#d110)).

## 1. Preparación

1. **Formato** de los casos y de sus respuestas esperadas. Lo leen el programa del punto 4 y el comando de evaluar.
2. **[Casos propios](../data/trap-cases/README.md):** los de ajuste, que se usan durante todo el desarrollo, y los reservados, que escribe otro agente en un archivo aparte que nadie corre hasta
   congelar.
3. **Lectura a ciegas.** Una persona etiqueta al menos 10 de las 30 notas sin etiqueta, sin ver ninguna propuesta ([D99](design/minor-decisions.md#d99)). Solo frena el spike 2; lo demás puede
   avanzar.
4. **Programa que calcula las metas** ([D32](design/minor-decisions.md#d32)): filtraciones, dato y frase correctos, y respuestas aceptadas o rechazadas. Código definitivo, junto a las pruebas.
5. **Respuestas esperadas de las 30 notas sin etiqueta:** resultado, valor de los 7 criterios, dato y frases válidas. Las propone un agente, y una persona las revisa **después** de su lectura a
   ciegas.
6. **Evaluar criterios y decidir,** con los tipos comunes y los datos del estudio. Código definitivo. Va aquí porque sin esto no se sabe si un error de extracción descarta a alguien.

## 2. MVP

Construye todo lo que piden R1 a R8, y nada más. CA1, CA7 y parte de CA3 solo se comprueban en la etapa 3, con las notas oficiales.

| Fase | Qué se puede hacer al terminarla | Cubre | Depende de |
|---|---|---|---|
| 1. Evaluar | Correr las notas de principio a fin y guardar los resultados | R1 a R6 · RF1 a RF5 · CA2 a CA5 | Preparación |
| 2. Consultar | Ver el detalle de un paciente y los datos que faltan | HU2, HU3 · RF8, RF9 | Fase 1 |
| 3. Avisar | Generar avisos, leerlos y registrar la respuesta del médico | R7 · HU1 · RF6, RF7 · CA6 | Fase 1. «Ver detalle» necesita la 2 |
| 4. Medir | Comparar con la regla simple y obtener el reporte | R8 · HU5 · RF10, RF11 | Fases 1 y 3. La regla simple, solo de la 1 |

Consultar va antes que avisar porque ver el detalle ayuda a encontrar errores durante todo lo demás.

### Fase 1. Evaluar, con los spikes

| PR | Qué | Spike que lo cierra |
|---|---|---|
| 1 | Leer, elegir qué notas usar y dividir en frases. Va primero: impide abrir por descuido las etiquetadas | — |
| 2 | Ocultar, revisar y entregar el texto autorizado | **Spike 1** |
| 3 | Cliente del modelo: `claude -p`, Ollama, grabación y respuestas inventadas para las pruebas | — |
| 4 | Extraer: instrucciones, esquema y reintentos | **Spike 2** |
| 5 | Interpretar números y fechas, y buscar citas | — |
| 6 | Verificar | **Spike 3** |
| 7 | Almacenamiento, con las tablas que usa esta fase | — |
| 8 | Recorrido completo, comando de evaluar y conteo previo que se detiene antes de enviar | **Prueba conjunta** |

| Spike | Meta | Escalones |
|---|---|---|
| 1. Datos personales | Ninguna filtración en lo cubierto y ningún dato clínico perdido en las notas sin etiqueta. La revisión bloquea toda nota sin ocultar y ninguna bien ocultada | Ajustar reglas → un modelo local que busque nombres |
| 2. Extraer, con Haiku y `gemma4:e4b` | 27 de las 30 notas normales con sus 7 datos correctos | Mejorar la redacción → probarlas en inglés → dividir la pregunta → otro modelo |
| 3. Verificar | Ningún dato malo que descarte a un candidato; como máximo 1 nota cambia por rechazar un dato bueno | Agregar palabras y reglas → un segundo modelo que confirme |
| Prueba conjunta, con las 30 sin etiqueta y los casos **de ajuste** | 27 de 30 resultados correctos, ningún candidato descartado, como máximo 1 candidato en «revisar» y ningún «revisar» descartado | Volver al spike que falló |

- **El orden importa:** nada se envía a un modelo sin pasar por el 1, y el 3 usa las respuestas reales del 2. Las respuestas falsas, que no necesitan modelo, pueden probarse antes.
- **Los spikes no son código desechable** ([D107](design/minor-decisions.md#d107)). Solo se descartan los scripts para comparar redacciones.
- **Modelo principal:** se elige al cerrar el spike 2, y sigue solo ese ([D31](design/minor-decisions.md#d31), [D109](design/minor-decisions.md#d109)).

**Cuándo se para** ([D108](design/minor-decisions.md#d108)):

- Un **intento** es un cambio más una corrida completa. Son tres por spike en total, también si se vuelve desde la prueba conjunta. Los escalones no son intentos: se elige cuál probar según lo
  que falló.
- Al acabarse, se sigue con lo mejor que haya y se declara lo que no llegó a la meta.
- Si al tercero queda un candidato descartado por error, la forma de escribir que lo causa pasa a «revisar», que es lo que pide R5, y se sigue. Si no se puede aislar, se activa el segundo modelo
  que confirma.
- Después solo se corrigen errores. Un ajuste nuevo cuenta como intento.

**La fase termina cuando:** la prueba conjunta cumple sus metas, o agotó sus intentos y lo que falta está declarado; una prueba pone un dato personal en una nota defectuosa y no aparece en ninguna
salida; y el sistema corre completo solo con la grabación. Esto último se comprueba en el equipo propio: en los PR se usan respuestas inventadas, porque la grabación no está en git todavía.

### Fase 2. Consultar

Detalle de un paciente y datos que faltan, con permisos. «Mis avisos» llega en la fase 3.

**Termina cuando** se cumplen los criterios de aceptación de esas dos vistas en [consultar resultados](design/queries.md).

### Fase 3. Avisar

Seleccionar, redactar con resguardo, guardar, registrar respuestas y «mis avisos».

**Termina cuando** se cumplen los criterios de [avisar](design/alerts.md) y de «mis avisos», y todas las combinaciones de valores y motivos caben en 60 palabras. Hoy solo hay dos casos comprobados sin
citas o casi, de 43 y 44 palabras: es lo primero que se prueba en esta fase.

### Fase 4. Medir

Dos PR como mínimo: la regla simple, y la medición con su reporte. Se prueba con los casos de ajuste y las notas sin etiqueta: **las respuestas oficiales no se abren en esta fase.**

**Termina cuando** el reporte sale completo y detecta fallas puestas a propósito: una cita alterada, un dato personal, un aviso largo, un candidato descartado.

### En todas las fases

- El README se escribe a medida que se avanza, no al final.
- Si algo cambia lo diseñado, se ajusta `docs/` en el mismo PR.

## 3. Medición y primera versión

1. **Antes de congelar,** la lista de [lo que debe estar hecho](evaluation-plan.md#qué-debe-estar-hecho-antes-de-la-primera-medición), con la revisión de seguridad y privacidad del código.
2. **Congelar:** una etiqueta de git ([D102](design/minor-decisions.md#d102)). El README dice cuál se midió.
3. **Medición oficial,** como está en [medir el asistente](design/measurement.md#la-medición-oficial). Mientras corre no se usa la suscripción para otra cosa, porque comparten el cupo.
4. **Si falla una condición obligatoria,** como CA1, se publica igual, se corrige la causa y no la nota, se mide otra vez y las dos quedan a la vista
   ([D101](design/minor-decisions.md#d101)). Si solo falla un límite nuestro, se decide si vale la pena corregirlo.
5. **Una persona** revisa las citas de la corrida 1 y elige los 3 errores que se explican. Conviene que uno muestre por qué la decisión final no debe ser del sistema.
6. **La primera versión** incluye, ya generados para que nadie tenga que ejecutar nada: README, avisos de ejemplo, una salida del recorrido completo, resultado de las pruebas, reporte y grabaciones. Se
   revisa que no tenga secretos ni datos personales.

## 4. Mejoras opcionales

Ninguna cambia los resultados ya medidos. Tras cada una se repite la corrida con la grabación, y debe dar lo mismo.

| Orden | Mejora | Por qué en ese lugar |
|---|---|---|
| 1 | Publicar las reglas de trabajo con agentes, en un `AGENTS.md`. Por confirmar; mientras tanto, git lo ignora | Muestra cómo se trabajó, y no toca código |
| 2 | Corrida de control en Bedrock, solo si el principal es Haiku | Respalda que lo probado con la suscripción sirve en producción. Cuesta centavos. Requiere acceso |
| 3 | API local sobre los mismos flujos | Muestra que la separación funciona |
| 4 | Volver a revisar el aviso al guardarlo | Llama a una función que ya existe. Protege si alguien cambia la plantilla |
| 5 | Lista cerrada de motivos al descartar un aviso | Permite aprender en qué se equivoca el sistema |
| 6 | Comparar con `qwen3.5:4b`, solo si el principal es `gemma4:e4b` | Dice si el resultado depende de ese modelo |

**Ya incluidos en el MVP, aunque son opcionales en los requisitos:** código CIE-10 `E11`, errores por criterio, notas ambiguas o con negaciones, funcionar sin servicios pagados, y validar el sexo con los
códigos oficiales.

**Cambian resultados, así que van antes de medir, no aquí:** dividir la pregunta, un segundo modelo que confirme y un modelo que busque nombres. Son escalones de los spikes.

## 5. Camino a producción

Se describe, no se construye.

| Tema | Qué haría falta |
|---|---|
| Entrada | Conexión con la ficha clínica, con control de acceso a las notas originales; varias notas por paciente; notas que se corrigen después; registro del origen y límite al largo del texto |
| Ejecución | Una cola por nota, con una lista de fallidas que lleva solo el `nota_id`. Procesar de a pocas para respetar la cuota del proveedor. Límites de uso y de gasto. Saltar una nota si no cambió el texto, el modelo, las instrucciones ni las reglas, con un interruptor que se apaga al medir |
| Modelo | Bedrock o un servidor propio, con retención y uso de datos acordados. Un proveedor de respaldo, medido antes: si responde otro modelo, la evaluación ya no describe lo que se usa |
| Acceso | Login y roles, y registro de quién vio qué |
| Datos | PostgreSQL con tablas casi iguales, cifrado y plazo de borrado. Vigilar el almacenamiento por si alguien guarda notas sin ocultar: un servicio como Amazon Macie detecta y avisa, pero no oculta |
| Privacidad | Ocultar también direcciones, previsión, empleador y número de ficha. Un modelo local que revise una muestra de los textos ya ocultados. Cruzar con los datos de la ficha |
| Avisos | Envío al médico, aviso que reemplaza a otro, «visto» al abrir una pantalla, y cuál corrida es la vigente |
| Calidad | **Una persona revisa una muestra de los «no candidato»:** en uso real nadie ve un descarte falso, así que es la más importante. Medición periódica con su tabla, costo ponderado con pesos acordados con el equipo del estudio, y validación por alguien clínico |
