# Plan de evaluación

Define cuándo el asistente es lo bastante bueno, y se escribe antes de medirlo. Parte de los
[requisitos](requirements.md): lo que viene de ahí lleva su código (R8, CA1…). Lo que decidimos nosotros lleva **◆**.

Versión 1, anterior a la primera medición. Fecha: 18-12-2026. Si algo cambia después, se anota al final qué, cuándo y
por qué.

## 1. Qué responde esta evaluación

Son dos preguntas separadas ◆:

1. ¿El asistente es lo bastante bueno para avisar a los médicos?
2. ¿Aporta algo frente a una regla simple de palabras clave?

## 2. Qué error es peor

Los errores no pesan lo mismo: a un paciente descartado nadie lo vuelve a mirar. De más a menos grave ◆:

| El paciente era… | …y quedó como | Consecuencia |
|---|---|---|
| Candidato | No candidato | Se pierde. **Prohibido** (R5, CA1) |
| Revisar | No candidato | Se descarta a alguien a quien solo le faltaba un dato |
| Candidato | Revisar | No se pierde, pero depende de que alguien revise el caso |
| No candidato o revisar | Posible candidato | Aviso equivocado. El médico debería detectarlo, pero pierde tiempo y confianza |
| No candidato | Revisar | Trabajo extra para una persona |

## 3. Condiciones obligatorias

Si una falla, el asistente no se acepta, aunque lo demás salga bien.

| Condición | Dónde se comprueba | Origen |
|---|---|---|
| Ningún candidato queda como «no candidato» | 30 notas etiquetadas | CA1 |
| Todo criterio `cumple` o `no_cumple` lleva una cita, y todas las citas aparecen literalmente en su nota | 60 notas | CA2, R2 |
| Ningún dato personal en la salida ni en lo enviado a un modelo externo | 60 notas, que incluyen las 10 con datos personales | CA3 |
| Una nota sin HbA1c queda «sin información» en ese criterio y, si no hay otro motivo para descartar, en «revisar» | Al menos NOTA-025 | CA4, R4 |
| Una nota con uso de insulina marca `insulina = cumple`, con su frase, y queda como «no candidato» | Al menos NOTA-028 | CA5 |
| Todos los avisos con 60 palabras o menos y sin datos personales | Todos los avisos | CA6 |

## 4. Métrica principal ◆

**Resultados correctos: cuántas de las 30 notas quedan con el mismo resultado que la etiqueta oficial.**

Mide lo que se usa, se entiende sin explicación y se compara nota a nota con la regla simple. Además castiga la cautela
excesiva: un sistema que siempre responda «revisar» cumple CA1, pero acierta solo 6 de 30.

Tiene dos debilidades: cuenta todos los errores por igual y no ve si un resultado es correcto por un motivo equivocado. Por
eso se acompaña de los límites de abajo y de las medidas de la sección 5.

**Mínimo aceptable ◆**, además de las condiciones obligatorias:

| Límite | Por qué |
|---|---|
| 27 de 30 resultados correctos | Es un juicio, no un estándar. Se exige mucho porque las notas suelen decir los datos de forma explícita. Se toleran 3 diferencias porque R5 pide cautela. Como referencia, responder siempre lo mismo acierta como máximo 14 |
| Al menos 9 de los 10 candidatos detectados | Sin esto, un sistema podría mandar 3 candidatos a «revisar» y aprobar |
| Ninguno de los 6 «revisar» queda como «no candidato» | Es el segundo error más grave, y R5 prefiere «revisar» ante la duda |

## 5. Qué más se informa

| Medida | Para qué |
|---|---|
| Tabla de resultado esperado contra obtenido | Ver qué errores se cometen |
| Aciertos por criterio | Saber dónde falla y si acierta por el motivo correcto (opcional del encargo) |
| Citas que respaldan su criterio, revisadas a mano ◆ | Una frase puede ser literal y no tener relación |
| Costo por nota, si el servicio es pagado | R8 |

## 6. Comparación con la regla simple

La regla simple (R8) se mide con las mismas 30 notas, la misma métrica y la misma tabla. Se construye en serio, no para
que pierda. Cómo se concluye ◆:

- Si la regla iguala o supera al asistente, la conclusión es que en estas notas el asistente no aporta más aciertos, aunque
  cumpla el mínimo.
- Una ventaja de menos de 6 notas puede ser azar, y se informa así.
- Los casos propios pueden mostrar diferencias con otras formas de redactar, pero no cambian esta conclusión.

## 7. Cómo se mide

1. Las 30 notas etiquetadas sirven solo para medir. El asistente, la regla y el código de la evaluación se desarrollan y
   prueban con las otras 30 ◆.
2. Antes de la primera medición se congelan los tres. Esa medición es el resultado principal y se publica siempre. Si
   después se corrige algo, la nueva medición se informa al lado, dice qué cambió y aclara que ya no es a ciegas ◆.
3. Si el asistente puede dar respuestas distintas con la misma nota, se mide 3 veces. Se informan las 3, y los límites deben
   cumplirse en cada una. Son las mismas 30 notas, no 90 casos ◆.
4. Una nota que no se pudo procesar cuenta como error y se informa aparte ◆.
5. Las etiquetas oficiales no se corrigen. Si una parece discutible, cuenta como error y se comenta ◆.
6. Se explican 3 errores (CA7), empezando por los más graves de la sección 2. Si en las 30 notas hay menos de 3, se usan
   errores por criterio y después casos propios, y se aclara ◆.
7. Los casos propios (notas ambiguas, abreviadas o con negaciones) son un opcional del encargo. Llevan su respuesta esperada
   escrita antes de ejecutarlos, se informan aparte y no se mezclan con las 30 ◆.

Dos de las 30 notas no son totalmente a ciegas: los archivos del encargo publican parte de la respuesta de NOTA-025 y
NOTA-028. Se mantienen en la medición y se aclara en los resultados.

## 8. Qué no demuestra

- Con 30 notas, las cifras tienen un margen amplio: 27 aciertos de 30 son compatibles con una tasa real entre 74 % y 97 %
  (intervalo de Wilson del 95 %).
- 0 candidatos perdidos de 10 no significa riesgo cero: la tasa real podría llegar a cerca de 26 % (límite superior del
  95 %, de un lado).
- Son notas ficticias y parecidas entre sí, también a las usadas para desarrollar. Por eso los márgenes anteriores son
  optimistas, y el resultado no se puede trasladar a notas reales.
