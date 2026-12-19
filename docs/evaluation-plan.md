# Plan de evaluación

Define cuándo el asistente es lo bastante bueno, y se escribe antes de medirlo. Parte de los [requisitos](requirements.md): lo que viene de
ahí lleva su código (R8, CA1…). Lo que decidimos nosotros lleva **◆**.

Versión 2, anterior a la primera medición. Fecha: 18-12-2026. Los cambios se anotan en la sección 10. La evidencia detrás de la métrica y de
los márgenes está en la [investigación de métricas](research/evaluation-metrics.md), y cómo lo ejecuta el sistema, en
[medir el asistente](design/measurement.md).

## 1. Qué responde esta evaluación

Son dos preguntas separadas ◆:

1. ¿El asistente cumple lo que exigimos para avisar a los médicos, en estas notas?
2. ¿Aporta algo frente a una regla simple de palabras clave?

## 2. Qué error es peor

Los errores no pesan lo mismo: a un paciente descartado casi nadie lo vuelve a mirar. De más a menos grave ◆:

| El paciente era… | …y quedó como | Consecuencia |
|---|---|---|
| Candidato | No candidato | Se pierde. **Prohibido** (R5, CA1) |
| Revisar | No candidato | Se descarta a alguien a quien solo le faltaba un dato |
| Candidato | Revisar | No se pierde: el médico recibe un aviso que dice qué dato falta ([S3](assumptions.md#s3)). Pero parece un caso incompleto y puede postergarse |
| No candidato o revisar | Posible candidato | Aviso equivocado. El médico debería detectarlo, pero pierde tiempo y confianza |
| No candidato | Revisar | Trabajo extra para una persona |

## 3. Condiciones obligatorias

Si una falla, el asistente no se acepta, aunque lo demás salga bien.

| Condición | Dónde se comprueba | Origen |
|---|---|---|
| Ningún candidato queda como «no candidato» | 30 notas etiquetadas | CA1 |
| Todo criterio `cumple` o `no_cumple` lleva una cita, y todas las citas aparecen literalmente en su nota, también las que van dentro de los avisos | 60 notas | CA2, R2 |
| Ningún dato personal en la salida ni en lo enviado a un modelo externo | 60 notas, que incluyen las 10 con datos personales | CA3 |
| Una nota sin HbA1c queda «sin información» en ese criterio y, si no hay otro motivo para descartar, en «revisar» | Todas las notas etiquetadas con `hba1c = sin_info`, incluida NOTA-025 ◆ | CA4, R4 |
| Una nota con uso de insulina marca `insulina = cumple`, con su frase, y queda como «no candidato» | Todas las notas etiquetadas con `insulina = cumple`, incluida NOTA-028 ◆ | CA5 |
| Todos los avisos con 60 palabras o menos y sin datos personales. Las palabras se cuentan separando por espacios ◆ | Todos los avisos | CA6 |
| Todo aviso dice qué criterios se cumplen y nombra todos los que faltan. Hay uno por cada posible candidato y por cada «revisar», y ninguno para un «no candidato» | Todos los avisos | R7, [S3](assumptions.md#s3) |

Los datos personales se comprueban de dos formas: con reglas, en las 60 notas, y buscando uno por uno los datos de las 10 notas, en una lista
que no sale de nuestras reglas y que prepara **una persona** después de las corridas y antes del reporte. La unidad es la nota con al menos un
dato visible ◆. Si la lista falta, la condición figura como «pendiente», no como cumplida.

## 4. Métrica principal ◆

**Resultados correctos: cuántas de las 30 notas quedan con el mismo resultado que la etiqueta oficial.**

Mide lo que se usa, se entiende sin explicación y se compara nota a nota con la regla simple. Además castiga la cautela excesiva: un sistema
que siempre responda «revisar» cumple CA1, pero acierta solo 6 de 30.

Tiene dos debilidades: cuenta todos los errores por igual y no ve si un resultado es correcto por un motivo equivocado. Por eso se acompaña de
los límites de abajo y de las medidas de la sección 5.

**No se usan F1, kappa, MCC ni recall promedio por clase:** con ellas, un sistema que descarta a un candidato, que está prohibido, puede sacar la
mejor nota ([comparación](research/evaluation-metrics.md)). Tampoco un costo ponderado: los pesos tendría que darlos el equipo del estudio.

**Mínimo aceptable ◆**, además de las condiciones obligatorias:

| Límite | Por qué |
|---|---|
| **U1.** 27 de 30 resultados correctos | Es un juicio, no un estándar. Se exige mucho porque las notas suelen decir los datos de forma explícita. Se toleran diferencias porque R5 pide cautela, y que sean 3, un 10 %, es criterio nuestro. Como referencia, responder siempre lo mismo acierta como máximo 14 |
| **U2.** Al menos 9 de los 10 candidatos detectados | Sin esto, un sistema podría mandar 3 candidatos a «revisar» y aprobar |
| **U3.** Ninguno de los 6 «revisar» queda como «no candidato» | Es el segundo error más grave, y R5 prefiere «revisar» ante la duda |

Estos límites aceptan hasta 3 avisos equivocados de 13 y rechazan a un sistema con 4 revisiones de más, que es un error menos grave. Lo
aceptamos para no agregar reglas. No cumplir un límite nuestro no es lo mismo que no cumplir un requisito: se informan por separado ◆.

## 5. Qué más se informa

Sin límite: ayudan a entender el resultado, no a aprobarlo.

| Medida | Para qué |
|---|---|
| Tabla de resultado esperado contra obtenido, con una columna para las no procesadas | Ver qué errores se cometen |
| Aciertos por criterio, de 30, con cuántas notas tiene cada valor | Saber dónde falla (opcional en los requisitos). Si casi todas las notas tienen el mismo valor, acertar es fácil |
| Avisos de «posible candidato» correctos, de los emitidos ◆ | Cuántas veces se molesta al médico sin motivo |
| Notas enviadas a «revisar», de 30; lo correcto son 6 ◆ | Ver si la cautela es excesiva, o si falta |
| «No candidato» correctos con al menos un motivo correcto ◆ | Saber si acertó por la razón correcta |
| Notas con el mismo resultado en las 3 corridas, de 30 ◆ | Los 3 totales pueden ser iguales con errores en notas distintas |
| Aciertos del modelo solo, antes de verificar sus datos ◆ | Separar lo que aporta el modelo de lo que aporta la verificación |
| Citas que respaldan su criterio: todas las de la corrida 1 en las 30 notas, leídas por una persona después de medir ◆ | Una frase puede ser literal y no tener relación |
| Cuántos avisos perdieron citas para caber en 60 palabras ◆ | Ver si la plantilla alcanza |
| Costo por nota si el servicio es pagado, contando las notas fallidas. Tiempo por nota si el modelo es local | R8 |

## 6. Comparación con la regla simple

La regla simple (R8) se mide con las mismas 30 notas, la misma métrica y la misma tabla. Se construye en serio, no para que pierda, y hace el
mismo recorrido que el asistente ([D17](decisions.md#d17)). Se compara el **sistema completo**, no el modelo: la verificación también busca
palabras clave. Cómo se concluye ◆:

- Primero se comparan las condiciones y los límites. Si la regla descarta a un candidato, no es una alternativa aceptable aunque acierte igual
  o más, y se dice así.
- Después, los aciertos. Se informa cuántas notas acierta solo el asistente, cuántas acierta solo la regla, y el valor p de la prueba exacta de
  McNemar. Los requisitos no piden una prueba estadística: la agregamos porque con 30 notas una ventaja chica puede ser azar.
- Solo con p menor que 0,05 se dice que uno acierta más. Hace falta ganar 6 notas si no se pierde ninguna, 8 si se pierde 1 y 10 si se pierden 2.
- Si la regla acierta 25 o más, estas 30 notas no pueden demostrar una ventaja. La conclusión será «no se demostró diferencia», que no es «son
  iguales». **Es lo que esperamos que pase** ([D1](decisions.md#d1)).
- Los casos propios se miden también con la regla. Pueden mostrar diferencias con otras formas de redactar, pero no cambian esta conclusión.

## 7. Cómo se mide

1. **Las 30 notas etiquetadas sirven solo para medir.** El asistente, la regla y el código de la evaluación se desarrollan y prueban con las
   otras 30 y con [casos propios](../data/trap-cases/README.md) ◆. Antes de desarrollar, esas 30 se etiquetan solo con los criterios escritos: un
   agente propone, una persona lee al menos 10 al azar sin ver la propuesta y revisa el resto, y se comparan. Son etiquetas propias, no oficiales:
   sirven para corregir, no se publican como resultado, y las dudas se anotan ◆.
2. **Antes de la primera medición se congelan los tres,** con una etiqueta de git. Esa medición es el resultado principal y se publica siempre. Si
   después se corrige algo, la nueva medición se informa al lado, dice qué cambió y aclara que ya no es a ciegas. Si la primera no llega al mínimo
   y una posterior sí, se publican ambas y se dice que a ciegas no lo alcanzó ◆.
3. **Conteo previo:** antes de enviar nada al modelo se ocultan y revisan las 60 notas, y se miran solo conteos. Hace falta porque en las 30 sin etiqueta no hay ningún RUT: sería la primera
   vez que las reglas ven uno del paquete. Las notas con bloque de contacto,
   correo, teléfono o RUT deben ser 10, como dicen los requisitos, y la revisión no debe bloquear ninguna. Si no calza, se detiene. Una corrección
   hecha por eso se declara junto al resultado ◆.
4. **Tres corridas,** siempre sobre las 60 notas, si el asistente puede dar respuestas distintas con la misma nota. La corrida 1 es la cifra
   principal y la que se compara con la regla; las otras dos muestran la estabilidad. Son tres por juicio
   nuestro: con dos que no coinciden no se sabe cuál es la habitual, y más cuestan tiempo. No se vota entre ellas, porque eso mediría un sistema que llama tres veces al
   modelo, y no es el que se usaría. Se informan las 3, y las condiciones y los límites deben
   cumplirse en cada una. Son las mismas 30 notas, no 90 casos. Si la conclusión cambia según la corrida, se dice ◆.
5. **Una nota que no se pudo procesar** cuenta como error y se informa aparte. Excepción: si el servicio del modelo falla y deja más de una de las
   60 notas sin respuesta, la corrida se anula, se repite completa y se informa que ocurrió. Nunca se repiten solo algunas notas ◆.
6. **Las etiquetas oficiales no se corrigen.** Si una parece discutible, cuenta como error y se comenta ◆.
7. **Se explican 3 errores** (CA7), empezando por los más graves de la sección 2. Si en las 30 notas hay menos de 3, se usan errores por criterio y
   después casos propios, y se aclara ◆.
8. **Los casos propios** (notas ambiguas, abreviadas o con negaciones) son opcionales en los requisitos. Llevan su respuesta esperada escrita antes
   de ejecutarlos, se informan aparte y no se mezclan con las 30 ◆.
9. **Los casos reservados** se corren una sola vez, después de congelar y antes de la medición oficial. Si uno falla, se informa y no se corrige. Si
   descarta a un paciente que no correspondía, el resultado se resume así: «cumple en las notas oficiales, pero descarta mal con otras formas de
   redactar» ◆.

Dos de las 30 notas no son totalmente a ciegas: el paquete de datos publica parte de la respuesta de NOTA-025 y NOTA-028. Se mantienen en la
medición y se aclara en los resultados.

### Qué debe estar hecho antes de la primera medición

- [ ] Las cuatro fases del MVP del [roadmap](roadmap.md) cerradas, y ningún cambio pendiente que altere resultados.
- [ ] Modelo principal e instrucciones elegidos.
- [ ] Casos reservados escritos, con sus respuestas revisadas por una persona, y sin usar.
- [ ] Revisión de seguridad y privacidad del código hecha.
- [ ] Una persona disponible ese día para listar los datos personales de las 10 notas.

## 8. Todos los límites, en una tabla

Para poder discutirlos en un solo lugar. Los que vienen de un requisito no se tocan. **Los nuestros son un punto de partida:** se pueden cambiar si
las pruebas muestran que son irrealizables, pero solo antes de la primera medición oficial, y anotando el valor original, el nuevo, qué se probó
y por qué se cambió. En un uso real los confirma quien dice la última columna.

| Código | Límite | Valor | Dónde se usa | De dónde sale | Quién lo confirma |
|---|---|---|---|---|---|
| — | Candidatos descartados | 0 de 10 | Medición oficial | Requisito: R5, CA1 | — |
| — | Citas que no son literales | 0 | Medición oficial | Requisito: R3, CA2 | — |
| — | Notas con un dato personal visible | 0 | Medición oficial | Requisito: R6, CA3 | — |
| — | Palabras de un aviso | 60 o menos | Todos los avisos | Requisito: R7, CA6 | — |
| U1 | Resultados correctos | 27 de 30 | Medición oficial, y prueba conjunta con las 30 sin etiqueta | Juicio nuestro, sección 4 | Equipo científico |
| U2 | Candidatos detectados | 9 de 10 en la oficial; en la prueba conjunta, como máximo 1 candidato en «revisar» | Las mismas | Juicio nuestro, sección 4 | Equipo científico |
| U3 | «Revisar» descartados | 0 | Las mismas | Juicio nuestro, a partir de R5 | Equipo científico |
| U4 | Filtraciones al ocultar datos personales | 0 notas en lo que se declara cubrir; lo difícil se informa | Variantes propias y set reservado | Juicio nuestro, a partir de R6 | Privacidad |
| U5 | Datos clínicos perdidos al ocultar | 0 notas | Las 30 sin etiqueta | Juicio nuestro: una nota mal ocultada no sirve | Equipo científico |
| U6 | Notas sin ocultar que la revisión debe bloquear | Todas las que traen un correo, teléfono o RUT en los formatos cubiertos | Variantes propias | Juicio nuestro. La [investigación](research/note-redaction.md) no da una meta | Privacidad |
| U7 | Notas bien ocultadas que la revisión bloquea | 0 | Las 30 sin etiqueta | Juicio nuestro | Privacidad |
| U8 | Datos mal extraídos que llevan a descartar a un candidato | 0 | Todas las notas de desarrollo y casos propios | Juicio nuestro, a partir de R5 | Equipo científico |
| U9 | Notas normales con sus 7 datos correctos y bien citados | 27 de 30 | Las 30 sin etiqueta | Juicio nuestro. Se mide por nota: 95 % por dato deja cerca de 70 % de notas sin errores, si fueran independientes | Equipo científico |
| U10 | Datos malos que la verificación acepta y descartan a un paciente | 0 | Respuestas falsas, de ajuste y reservadas | Juicio nuestro, a partir de R5 | Equipo científico |
| U11 | Notas normales que cambian de resultado por rechazar un dato bueno | 1 como máximo | Las 30 sin etiqueta | Juicio nuestro. La [investigación](research/quote-verification.md) sugería actuar si se rechaza más del 10 % de los datos; con 7 por nota, eso ya afectaría a cerca de la mitad de las notas | Equipo científico |
| U12 | Avisos que pierden citas para caber | 1 de cada 10 | Las 30 sin etiqueta y los casos propios | Juicio nuestro, sin fuente | Médicos |
| U13 | Notas sin respuesta del servicio antes de anular una corrida | 1 de 60 | Medición oficial | Juicio nuestro: tolera un corte aislado | Equipo científico |
| U14 | Ventaja para preferir el modelo externo sobre el local | 6 notas netas con sus 7 datos correctos, de 58 | Elección del modelo ([D31](design/minor-decisions.md#d31)) | Juicio nuestro, no una prueba estadística | Nosotros |
| U15 | Valor p para decir que uno acierta más | Menor que 0,05 | Comparación con la regla simple | Convención estadística | Equipo científico |

Las metas U4 a U12 son de **diagnóstico por paso:** dicen dónde falla algo mientras se construye. No garantizan el conjunto, porque los errores se
suman: 3 notas en un paso y otras 3 en el siguiente dejan 24 de 30. Manda el flujo completo.

Cuando los sets propios dan 0 errores, sirven para **encontrar fallas, no para afirmar tasas:** con 300 variantes repartidas en 4 tipos de dato, son
unas 75 por tipo, y 0 filtraciones todavía admite hasta 3,9 % de error, y solo para formatos parecidos. Por eso se informa cuántas formas distintas
se probaron.

## 9. Qué no demuestra

- Con 30 notas, las cifras tienen un margen amplio: 27 aciertos de 30 son compatibles con una tasa real entre 74 % y 97 % (intervalo de Wilson del
  95 %).
- 0 candidatos perdidos de 10 no significa riesgo cero: la tasa real podría llegar a cerca de 26 % (límite superior del 95 %, de un lado).
- 0 «revisar» descartados de 6 tampoco: la tasa real podría llegar a 39 %.
- Aquí 1 de cada 3 notas es de un candidato. En la práctica serían menos, y habría más avisos equivocados por cada acierto.
- Son notas ficticias y parecidas entre sí, también a las usadas para desarrollar. Por eso los márgenes anteriores son optimistas, y el resultado no
  se puede trasladar a notas reales.
- Las respuestas esperadas de los casos propios las revisa una persona sin formación clínica. En un uso real las validaría alguien clínico.
- Si el modelo principal es local, sus tres corridas comprueban que el resultado se repite, no cuánto varía
  ([D33](design/minor-decisions.md#d33)).

## 10. Historia

| Versión | Fecha | Cambio |
|---|---|---|
| 1 | 2026-12-18 | Primera versión |
| 2 | 2026-12-18 | **No cambian** la métrica principal ni los tres mínimos. CA4 y CA5 se exigen en todas las notas que correspondan, y no «al menos» en las dos de ejemplo: con una sola nota se podía dar por cumplido un requisito que falla en las demás. CA3 se comprueba además con una lista independiente de nuestras reglas. Se exige que el aviso nombre todo lo que falta. La comparación con la regla simple usa una prueba estadística y dice antes de medir qué no podrá demostrarse: el corte anterior, «menos de 6 notas puede ser azar», era incompleto, porque 7 a 1 da p = 0,07. Se define qué pasa si cae el servicio y cuál de las tres corridas cuenta. Se agregan las medidas sin límite, el conteo previo, los casos reservados y la tabla única de límites |
