# Plan de evaluación

Define cuándo el asistente es lo bastante bueno, y se escribe antes de medirlo. Parte de los [requisitos](requirements.md): lo que viene de
ahí lleva su código (R8, CA1…). Lo que decidimos nosotros lleva **◆**.

Escrito antes de la primera medición. Fecha: 19-12-2026. Qué dieron las tres mediciones está en los [reportes](../../reports/README.md). La evidencia detrás de la métrica y de
los márgenes está en la [investigación de métricas](../research/evaluation-metrics.md), y cómo lo ejecuta el sistema, en
[medir el asistente](measurement.md).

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
| Candidato | Revisar | No se pierde: el médico recibe un aviso que dice qué dato falta ([S3](../assumptions.md#s3)). Pero parece un caso incompleto y puede postergarse |
| No candidato o revisar | Posible candidato | Aviso equivocado. El médico debería detectarlo, pero pierde tiempo y confianza |
| No candidato | Revisar | Trabajo extra para una persona |

Al final van las notas que no se procesaron, que quedan a la vista, y las que tienen el resultado correcto pero algún criterio errado ◆.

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
| Todo aviso dice qué criterios se cumplen y nombra todos los que faltan. Hay uno por cada posible candidato y por cada «revisar», y ninguno para un «no candidato» | Todos los avisos | R7, [S3](../assumptions.md#s3) |

Los datos personales se comprueban de dos formas: con reglas, en las 60 notas, y buscando uno por uno los datos de las 10 notas, en una lista
que no sale de nuestras reglas y que prepara **un modelo local** ([D149](minor-decisions.md#d149)) después de las corridas y antes del reporte. La unidad es la nota con al menos un
dato visible ◆. Si la lista falta, la condición figura como «pendiente», no como cumplida.

Una condición que no se pudo comprobar en ninguna nota dice «sin casos», y si un candidato no se procesó, la suya figura como «incompleta», con cuántos faltan ◆.

## 4. Métrica principal ◆

**Resultados correctos: cuántas de las 30 notas quedan con el mismo resultado que la etiqueta oficial.**

Mide lo que se usa, se entiende sin explicación y se compara nota a nota con la regla simple. Además castiga la cautela excesiva: un sistema
que siempre responda «revisar» cumple CA1, pero acierta solo 6 de 30.

Tiene dos debilidades: cuenta todos los errores por igual y no ve si un resultado es correcto por un motivo equivocado. Por eso se acompaña de
los límites de abajo y de las medidas de la sección 5.

**No se usan F1, kappa, MCC ni recall promedio por clase:** con ellas, un sistema que descarta a un candidato, que está prohibido, puede sacar la
mejor nota ([comparación](../research/evaluation-metrics.md)). Tampoco un costo ponderado: los pesos tendría que darlos el equipo del estudio.

**Mínimo aceptable ◆**, además de las condiciones obligatorias:

| Límite | Por qué |
|---|---|
| **U1.** 27 de 30 resultados correctos | Es un juicio, no un estándar. Se exige mucho porque las notas suelen decir los datos de forma explícita. Se toleran diferencias porque R5 pide cautela, y que sean 3, un 10 %, es criterio nuestro. Como referencia, responder siempre lo mismo acierta como máximo 14 |
| **U2.** Al menos 9 de los 10 candidatos detectados | Sin esto, un sistema podría mandar 3 candidatos a «revisar» y aprobar |
| **U3.** Ninguno de los 6 «revisar» queda como «no candidato» | Es el segundo error más grave, y R5 prefiere «revisar» ante la duda |

En la medición oficial, junto a los conteos de aciertos y de descartes va su margen: el límite exacto si no hubo ninguna falla, y el intervalo de Wilson en los demás casos, los dos al 95 %. No cambia si un límite se cumple, que se decide con el conteo ◆.

Estos límites aceptan hasta 3 avisos equivocados de 13 y rechazan a un sistema con 4 revisiones de más, que es un error menos grave. Lo
aceptamos para no agregar reglas. No cumplir un límite nuestro no es lo mismo que no cumplir un requisito: se informan por separado ◆.

## 5. Qué más se informa

Sin límite: ayudan a entender el resultado, no a aprobarlo. La lista quedó escrita el 2026-12-19, antes de la medición oficial. Ya se conocían los resultados con las notas de desarrollo, pero las medidas se propusieron sin mirarlos
([investigación](../research/evaluation-metrics.md#qué-se-agregó-antes-de-medir)). Se informan todas, salgan como salgan, para el asistente y para la regla simple.

| Medida | Para qué |
|---|---|
| Notas correctas por completo: el resultado y los 7 criterios, de 30 ◆ | Un resultado puede estar bien por un motivo falso: un «no candidato» descartado por un dato equivocado, o un «revisar» que pide el dato que no falta. Importa la distancia con los resultados correctos |
| Errores por criterio, separados en inventado, omitido y mal leído ◆ | «28 de 30» no distingue callar dos veces de inventar dos valores, y son errores opuestos. Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. Mal leído: la nota trae el dato y dio otro. Van siempre juntos, porque quien calla siempre no inventa nada. **Un solo inventado se explica** |
| Tabla de resultado esperado contra obtenido, con una columna para las no procesadas | Ver qué errores se cometen |
| Aciertos por criterio, de 30, con cuántas notas tiene cada valor | Saber dónde falla (opcional en los requisitos). Si casi todas las notas tienen el mismo valor, acertar es fácil |
| Avisos de «posible candidato» correctos, de los emitidos ◆ | Cuántas veces se molesta al médico sin motivo |
| Notas enviadas a «revisar», de 30; lo correcto son 6 ◆ | Ver si la cautela es excesiva, o si falta |
| Notas con el mismo resultado en las 3 corridas, de 30 ◆ | Saber si el resultado cambia al repetir |
| Citas que respaldan su criterio: las de las notas con error y las que descartan, leídas por una persona después de medir ◆ | Una frase puede ser literal y no tener relación |
| Tiempo por nota: mediana y máximo, y el valor que cubre el 95 % de las notas (p95) desde 60 ◆. Costo por nota, si el servicio es pagado | R8 |
| Tokens por nota, en el detalle ◆ | Estimar el costo si un día se usa un servicio pagado |
| Criterios que quedaron sin información porque la verificación no aceptó el dato, en el detalle ◆ | Cuánto interviene la verificación. El conteo no dice si hizo bien: puede haber evitado un error o perdido un acierto |

**Qué se descartó:**

| Medida | Por qué no |
|---|---|
| Un margen sobre criterios o citas, como «205 de 210» | Los 7 criterios de una nota no son independientes: siguen siendo 30 notas, y el margen saldría falsamente angosto |
| La regla de 3 | Es una aproximación para más de 30 casos. Con 0 de 10 da 30 %, y el límite exacto es 26 %. Mostrar los dos pone dos números para lo mismo |
| p95 del tiempo con 30 notas | Es la penúltima: casi lo mismo que el máximo |
| Correr el modelo sin la verificación, para saber cuánto aporta | Es otro camino de código justo antes de congelar. Las grabaciones quedan, así que se puede hacer después, como algo exploratorio. Se hizo en la [tercera medición](../../reports/README.md#qué-estrategia-elegir) |
| Un límite de aprobación para las medidas nuevas | A esta altura no tendría respaldo |

## 6. Comparación con la regla simple

La regla simple (R8) se mide con las mismas 30 notas, la misma métrica y la misma tabla. Se construye en serio, no para que pierda, y hace el
mismo recorrido que el asistente ([D17](../decisions.md#d17)). Se compara el **sistema completo**, no el modelo: la verificación también busca
palabras clave. Cómo se concluye ◆:

- Primero se comparan las condiciones y los límites. Si la regla descarta a un candidato, no es una alternativa aceptable aunque acierte igual
  o más, y se dice así.
- Después, los aciertos. Se informa cuántas notas acierta solo el asistente y cuántas acierta solo la regla.
- No se hace una prueba estadística: los requisitos no la piden, y con 30 notas una ventaja chica puede ser azar. Si la diferencia es de pocas notas, la conclusión será
  «no se demostró diferencia», que no es «son iguales». **Es lo que esperamos que pase** ([D1](../decisions.md#d1)).
- Los casos propios se miden también con la regla. Pueden mostrar diferencias con otras formas de redactar, pero no cambian esta conclusión.

## 7. Cómo se mide

1. **Las 30 notas etiquetadas sirven solo para medir.** El asistente, la regla y el código de la evaluación se desarrollan y prueban con las
   otras 30 y con [casos propios](../../data/trap-cases/README.md) ◆. Antes de ajustar las instrucciones del modelo, esas 30 se etiquetan solo con los criterios escritos: un
   modelo las lee todas, una persona lee 10 sin ver la propuesta, y se comparan. Son etiquetas propias, no oficiales:
   sirven para corregir, no se publican como resultado, y las dudas se anotan ◆.

   **Cómo se hizo la lectura a ciegas.** Una persona sin formación clínica leyó 10 notas sin etiqueta, sin ver ninguna propuesta, y dijo el resultado de cada paciente, no los 7 valores. Coincidió en 7 con dos modelos
   que las leyeron por separado. Las otras 3 se resolvieron con el texto del estudio, y ahí los modelos tenían razón: un diagnóstico sin fecha, uno de hace menos de un año y una nota que no menciona otro estudio.
   Desde la cuarta nota se le confirmaba el resultado después de cada grupo, así que las últimas no son del todo a ciegas. No cambió ninguna regla. **Las otras 20 las leyó un modelo, y una persona no las revisó.**
2. **Antes de la primera medición se congelan los tres,** con una etiqueta de git. Esa medición es el resultado principal y se publica siempre. Si
   después se corrige algo, la nueva medición se informa al lado, dice qué cambió y aclara que ya no es a ciegas. Si la primera no llega al mínimo
   y una posterior sí, se publican ambas y se dice que a ciegas no lo alcanzó ◆.
3. **Conteo previo:** antes de enviar nada al modelo se ocultan y revisan las 60 notas, y se miran solo conteos. Hace falta porque en las 30 sin etiqueta no hay ningún RUT: sería la primera
   vez que las reglas ven uno del paquete. Las notas con algún dato
   oculto deben ser 10, como dicen los requisitos, y la revisión no debe bloquear ninguna. Si no calza, se detiene. Una corrección
   hecha por eso se declara junto al resultado ◆.
4. **Una corrida oficial del asistente,** sobre las 60 notas. Es la que se compara con la regla, y a la que se le exigen las condiciones y los límites. Después se hacen
   dos más, solo para ver si cambia el resultado: se informan al lado, no se promedian ni se elige la mejor. Son las mismas 30 notas, no 90 casos. Si la conclusión
   cambia según la corrida, se dice ◆.

   **El asistente se mide con dos modelos, y el resultado principal es el del local** (`gemma4:e4b`). Es el que debe cumplir las condiciones y los límites, porque se puede repetir igual y no sale nada del equipo ([D10](../decisions.md#d10)). Al lado se informan una corrida con Claude Haiku
   y la regla simple, con las mismas notas, condiciones y métrica. Queda decidido antes de medir, y no cambia según cómo salgan: si Haiku acierta más, se dice, y el principal sigue siendo el local. Si Haiku incumple una condición, se dice junto a la opción que lo ofrece. Una diferencia de
   pocas notas entre los dos tampoco demuestra cuál es mejor ◆.
5. **Una nota que no se pudo procesar** cuenta como error y se informa aparte. No se repiten solo algunas notas ◆.
6. **Las etiquetas oficiales no se corrigen.** Si una parece discutible, cuenta como error y se comenta ◆.
7. **Se explican 3 errores** (CA7), empezando por los más graves de la sección 2. Si en las 30 notas hay menos de 3, se usan errores por criterio y
   después casos propios, y se aclara ◆.
8. **Los casos propios** (notas ambiguas, abreviadas o con negaciones) son opcionales en los requisitos, y se cumplen al probarlos. Llevan su respuesta esperada escrita antes
   de ejecutarlos, se informan aparte y no se mezclan con las 30 ◆. Que una nota clara quede en «revisar» por una forma que el código no lee, como «DM2», es un
   [resultado declarado](verification.md#ejemplos-que-fijan-el-comportamiento) y no una falla. Un descarte equivocado sí lo es ◆.
9. **Los casos reservados** se corren una sola vez, después de congelar y antes de la medición oficial. Si uno falla, se informa y no se corrige. Si
   descarta a un paciente que no correspondía, el resultado se resume así: «cumple en las notas oficiales, pero descarta mal con otras formas de
   redactar» ◆.

Dos de las 30 notas no son totalmente a ciegas: el paquete de datos publica parte de la respuesta de NOTA-025 y NOTA-028. Se mantienen en la
medición y se aclara en los resultados.

### Qué debe estar hecho antes de la primera medición

- [x] Los seis pasos del MVP del [plan de construcción](build-plan.md) cerrados, y ningún cambio pendiente que altere resultados.
- [x] Lectura a ciegas hecha, como dice el punto 1 de esta sección.
- [x] Modelo e instrucciones fijos.
- [x] El comando de medir acepta las respuestas oficiales ([D123](minor-decisions.md#d123)), con una prueba que compara solo los conteos de CA1: 30 respuestas; 10, 14 y 6.
- [x] Casos reservados escritos, con sus respuestas revisadas a ciegas por otros modelos, y sin usar. El plan pedía que las revisara una persona, y se cambió antes de medir: no se hizo.
- [x] Revisión de seguridad y privacidad del código hecha.
- [x] Una persona disponible ese día para listar los datos personales de las 10 notas. Después de las corridas se cambió: la lista la hizo un modelo local ([D149](minor-decisions.md#d149)).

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
| U1 | Resultados correctos | 27 de 30 | Medición oficial, y ajuste con las 30 sin etiqueta | Juicio nuestro, sección 4 | Equipo científico |
| U2 | Candidatos detectados | 9 de 10 | Medición oficial, y ajuste con las 30 sin etiqueta | Juicio nuestro, sección 4 | Equipo científico |
| U3 | «Revisar» descartados | 0 | Medición oficial, y ajuste con las 30 sin etiqueta | Juicio nuestro, a partir de R5 | Equipo científico |
| U4 | Filtraciones al ocultar datos personales | 0 notas en lo que se declara cubrir; lo difícil se informa | Casos propios | Juicio nuestro, a partir de R6 | Privacidad |
| U8 | Pacientes descartados por un dato mal leído. La medición ve el descarte y no la causa, así que cuenta todos los equivocados | 0 | Las 30 sin etiqueta y los casos propios | Juicio nuestro, a partir de R5 | Equipo científico |

U4 y U8 dicen dónde falla algo mientras se construye. Cuando los casos propios dan 0 errores, sirven para **encontrar fallas, no para afirmar tasas,** y solo valen para redacciones
parecidas.

## 9. Qué no demuestra

- La primera pregunta de un uso real es cuántos candidatos se pierden, y aquí hay solo 10: un sistema que pierde 1 de cada 10 pasa «0 de 10» el 35 % de las veces.
- Con 30 notas, las cifras tienen un margen amplio: 27 aciertos de 30 son compatibles con una tasa real entre 74 % y 97 % (intervalo de Wilson del
  95 %).
- 0 candidatos perdidos de 10 no significa riesgo cero: la tasa real podría llegar a cerca de 26 % (límite superior del 95 %, de un lado).
- 0 «revisar» descartados de 6 tampoco: la tasa real podría llegar a 40 %.
- Aquí 1 de cada 3 notas es de un candidato. En la práctica serían menos, y habría más avisos equivocados por cada acierto.
- Son notas ficticias y parecidas entre sí, también a las usadas para desarrollar. Por eso los márgenes anteriores son optimistas, y el resultado no
  se puede trasladar a notas reales.
- Las respuestas esperadas de los casos propios las revisaron otros modelos, a ciegas, y no una persona. En un uso real las validaría alguien clínico.
- Con temperatura 0, las dos corridas extra comprueban que el resultado se repite, no cuánto varía
  ([D33](minor-decisions.md#d33)).

### Qué tamaño tendría una prueba real

Para poder decir «se pierde menos del 5 % de los candidatos», con 95 % de confianza. Son cálculos nuestros, con la distribución binomial exacta:

| Candidatos | Se aprueba con | Un sistema que pierde 1 % aprueba | Comentario |
|---|---|---|---|
| 59 | 0 perdidos | 55 % de las veces | Es el mínimo: 0,95⁵⁹ = 0,048. Rechaza casi la mitad de las veces a un sistema muy bueno |
| **124** | 2 perdidos o menos | 87 % de las veces | **El que se recomienda.** Con una pérdida real de 5 %, aprobaría menos de 5 % de las veces |

- 124 candidatos son unas 370 notas si 1 de cada 3 es candidato, como aquí, y unas 2.500 si lo es 1 de cada 20 (124 ÷ 0,05). Conviene juntar candidatos ya confirmados por el equipo del estudio, y medir aparte los avisos con la
  proporción real.
- Para vigilar en uso, revisar a mano 299 descartados al azar: si ninguno era candidato, se puede decir con 95 % de confianza que menos de 1 % de los descartes es un error (0,99²⁹⁹ = 0,0495).
- Harían falta notas reales, de varios médicos y centros, y dos personas con formación clínica que las etiqueten por separado.

Todo supone notas independientes. Si se parecen entre sí, se necesitan más.
