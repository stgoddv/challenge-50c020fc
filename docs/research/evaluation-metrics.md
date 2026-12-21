# Métricas para evaluar un clasificador de tres resultados con 30 notas

Fecha de la investigación: 2026-12-18. Los cálculos son propios y usan sistemas inventados: en esa fecha el asistente no se había medido. Qué dio está en los [reportes](../../reports/README.md).

## Pregunta

Con 30 notas etiquetadas, tres resultados posibles y un error prohibido (descartar a un candidato), ¿qué métrica resume el
acierto sin esconder ese error, y cuánta ventaja sobre la regla simple hace falta para no atribuirla al azar?

## Respuesta corta

Resultados correctos de 30, siempre detrás de condiciones obligatorias y límites por tipo de error. Ninguna métrica global que
comparamos detecta por sí sola el error prohibido: un sistema que descarta a un candidato obtiene la mejor nota en todas ellas.
Con 30 notas, una ventaja chica sobre la regla no se distingue del azar: si la regla acierta 25 o más, ni la prueba exacta de McNemar
podría demostrarla.

## Qué encontramos

### Las métricas globales no ven el error prohibido

C es candidato, N es no candidato y R es revisar. «C→R» es un candidato que quedó en «revisar». Hay 10 C, 14 N y 6 R.

| Sistema inventado | Correctos | Recall C | Precision C | Recall macro | F1 macro | Kappa | MCC | Va a «revisar» |
|---|---|---|---|---|---|---|---|---|
| Siempre «revisar» | 6 | 0/10 | 0/0 | 33 % | 11 % | 0 | no definido | 30 |
| Siempre «no candidato» | 14 | 0/10 | 0/0 | 33 % | 21 % | 0 | no definido | 0 |
| A: 3 C→R | 27 | 7/10 | 7/7 | 90 % | 87 % | 0,84 | 0,86 | 9 |
| B: 3 R→N | 27 | 10/10 | 10/10 | 83 % | 86 % | 0,83 | 0,85 | 3 |
| C: 3 R→C | 27 | 10/10 | 10/13 | 83 % | 85 % | 0,84 | 0,85 | 3 |
| D: 4 N→R | 26 | 10/10 | 10/10 | 90 % | 86 % | 0,80 | 0,82 | 10 |
| E: 1 C→N, **prohibido** | **29** | 9/10 | 9/9 | **97 %** | **97 %** | **0,95** | **0,95** | 6 |

- E gana en correctos, recall macro, F1, kappa y MCC. Por eso las condiciones van antes que cualquier métrica.
- Kappa y MCC difieren en 0,01 entre los sistemas A, B y C, que cometen errores muy distintos. La tabla de 3 × 3 los muestra mejor.
- Con una sola etiqueta por nota, F1 micro es igual a la exactitud: parecería una segunda prueba y no lo es.

### Qué dice la literatura

| Hallazgo | Contexto | Fuente |
|---|---|---|
| F1 fue la única de 32 medidas que falló en los dos criterios de la revisión. F1 y MCC se consideran difíciles de interpretar | Modelos médicos con dos clases y probabilidad de salida. Este asistente no entrega probabilidad: AUROC y calibración no aplican | [Van Calster y otros][2] |
| Con varias clases y errores de distinta gravedad se recomienda el costo esperado. Una métrica global puede esconder una clase mala | Imágenes biomédicas | [Metrics Reloaded][3] |
| Excluir lo no concluyente infla el resultado: de 84 % a 99 % en un ejemplo con 15 % de casos no concluyentes. Contar los aciertos sobre el total, incluidos esos casos, es más conservador | Pruebas diagnósticas | [Shinkins y otros][4] |
| No hay métrica perfecta: hay que escribirla con claridad, argumentarla, mostrar más de un número y, con pocas clases, el recall de cada una | Análisis general de clasificación | [Opitz][24] |
| Responder según la frecuencia de cada criterio logra F1 micro de 0,76 y macro de 0,43 | Selección de pacientes con LLM | [Wornow y otros][6] |
| Un modelo acompañó con cita literal el 98,0 % de sus afirmaciones y respaldó por completo solo el 37,1 % | Respuestas sobre guías clínicas, más complejas que un dato por cita | [Verifiable by Construction][15] |
| La exactitud varió hasta 15 puntos al repetir 10 veces las mismas preguntas, con ajustes que debían dar siempre lo mismo | LLM en general | [Atil y otros][25] |
| La abstención fue de 0 % a 97 % según los costos asignados a cada error | Notas clínicas | [Swaminathan y otros][23] |

De ahí salen tres consecuencias: que las citas sean literales no prueba que respalden su criterio, y alguien debe leerlas; un total
repetido no prueba estabilidad, y hay que contar las notas con el mismo resultado en todas las corridas; y los pesos de un costo
pueden decidir la conclusión.

**No hay una métrica estándar** para seleccionar pacientes. Una [revisión de 24 estudios][13] encontró exactitud, recall, precision,
especificidad, F1, valor predictivo negativo y MCC. Referencias, no comparables entre sí ni con este caso:

| Trabajo | Resultado | Qué esconde la cifra |
|---|---|---|
| [TrialGPT][1] | Exactitud por criterio de 87,3 %; expertos, 88,7 % a 90,0 % | En exclusiones acertó 1,00 en «excluido», pero confundió «no excluido» con «sin información» |
| [n2c2 2018][5] | El mejor sistema, hecho con reglas, 0,91 de F1 micro. Los 10 primeros fueron de reglas o híbridos | F1 micro premia los criterios fáciles |
| [RECTIFIER][7] | Sensibilidad 92,3 % y especificidad 93,9 %; personal, 90,1 % y 83,6 % | Por criterio la exactitud va de 97,9 % a 100 %; por paciente baja |
| [MSK-MATCH][8] | Sensibilidad de 98,4 %, con 38,1 % de los casos derivado a personas | Es del equipo humano con IA. El modelo solo tuvo 62,8 % |
| [MIMIC-CTRL-2026][9] | Kappa de 0,84 en casos cortos y 0,06 con historias reales, con instrucciones básicas | Un buen resultado en textos simples no se traslada |

### Cuánto prueban 30 notas

| Resultado | Compatible con una tasa real de |
|---|---|
| 27 de 30 | 74 % a 97 % |
| 28 de 30 | 78 % a 99 % |
| 29 de 30 | 83 % a 100 % |
| 30 de 30 | al menos 90 % |
| 9 de 10 candidatos detectados | 59 % a 99 % |
| 0 de 10 candidatos descartados | hasta 26 % de descartes |
| 0 de 6 «revisar» descartados | hasta 40 % de descartes |

Donde hubo alguna falla son intervalos de Wilson del 95 %; donde no hubo ninguna, límites exactos del 95 %, de un lado. Todos, redondeados hacia afuera ([D132](../specs/minor-decisions.md#d132)).

Los límites del plan (27 de 30, 9 de 10 y 0 de 6) atrapan un sistema malo, pero no demuestran que uno sea bueno:

| Acierto real por nota | 80 % | 85 % | 90 % | 95 % | 98 % |
|---|---|---|---|---|---|
| Pasa los tres límites en una corrida | 7–10 % | 20–27 % | 45–57 % | 77–88 % | 92–98 % |

El rango depende de si los «revisar» mal resueltos terminan la mitad de las veces en «no candidato» o nunca. Por separado, quien
detecta 80 % de los candidatos pasa «9 de 10» el 38 % de las veces, y quien descarta mal 1 de cada 10 «revisar» pasa «0 de 6» el 53 %.

La **proporción de candidatos** también importa. Con 90 % de detección y 10 % de falsas alarmas, 82 % de los avisos son correctos si 1
de cada 3 personas es candidata, como aquí. Si lo es 1 de cada 20, baja a 32 %.

### Cuánta ventaja sobre la regla simple hace falta

McNemar exacta usa solo las notas donde acierta uno y falla el otro. Para llegar a p menor que 0,05:

| Notas que pierde el asistente | Notas que debe ganar | Ventaja neta |
|---|---|---|
| 0 | 6 | 6 |
| 1 | 8 | 7 |
| 2 | 10 | 8 |
| 3 | 12 | 9 |

Casos cercanos que no llegan: 5 a 0 da 0,06 y 7 a 1 da 0,07. Una ventaja neta de 6 no basta si se perdió alguna nota. El techo, si el
asistente acertara las 30:

| Aciertos de la regla | 23 | 24 | 25 | 26 | 28 |
|---|---|---|---|---|---|
| Mejor p posible | 0,016 | 0,03 | 0,06 | 0,13 | 0,50 |

Incluso una mejora real suele pasar inadvertida. Con un acierto real del asistente de 95 %, la probabilidad de demostrarla es de 10 % si
la regla acierta 85 %, de 25 % si acierta 80 % y de 62 % si acierta 70 %.

## Qué decidimos

- **Métrica principal:** resultados correctos de 30, detrás de condiciones y límites ([D16](../decisions.md#d16)). Se entiende sin fórmulas, se
  compara nota a nota y castiga mandar todo a «revisar». Las reglas completas están en el [plan de evaluación](../specs/evaluation-plan.md).
- **Comparación:** la regla hace el mismo recorrido ([D17](../decisions.md#d17)). Primero se miran condiciones y límites, y después los aciertos:
  una regla que acierta 28 pero descarta a un candidato no es una alternativa aceptable. El empate esperado se declara antes de medir
  ([D1](../decisions.md#d1)).
- **Sin prueba estadística.** Con 30 notas la exacta de McNemar casi nunca decide, como muestra la tabla de arriba. Se informa cuántas notas acierta solo cada uno, y una diferencia chica no se presenta
  como ventaja. Si un día se usara, convendría la exacta y no mid-p, que [Fagerland y otros][11] prefieren: las notas se parecen entre sí y la evidencia real es menor que la que supone la prueba.
- **Sin un cuarto límite.** Se evaluó exigir que 5 de los 6 «revisar» queden en «revisar», para atrapar a quien inventa datos ausentes. Cada nota
  pesa 17 puntos en esa clase y ya hay tres límites. Sería el primero en agregarse si se quisiera más exigencia.

| Métrica principal descartada | Qué ofrece | Por qué no |
|---|---|---|
| Costo ponderado por error | Es la que mejor expresa que los errores no pesan igual | Los pesos serían inventados y deciden el ganador: entre los sistemas A y C, el costo pasa de 9 contra 6 a 6 contra 15. Es la opción para un uso real, con pesos acordados con el equipo del estudio |
| Candidatos detectados, de 10 | Va directo al propósito | Avisar por todos da 10 de 10. Sirve como límite |
| Recall macro | Igual peso a cada clase | Un «revisar» vale 5,6 puntos y un «no candidato» 2,4. No es un conteo |
| Criterios correctos, de 210 | Más detalle | No dice si el paciente quedó bien, y los 7 de una nota no son independientes |
| MCC o kappa | Descuentan el azar | Aquí no separan los errores. Kappa sirve entre dos personas que etiquetan |
| F1 macro | Muy usada | No distingue descartar a un candidato de mandarlo a «revisar» |

Tampoco se usan la especificidad, que mezcla N y R, ni el acierto «solo entre lo que decide»: el sistema A acierta 21 de 21 ahí y
perdió 3 candidatos. No hace falta un intervalo para la diferencia con la regla: bastan los dos conteos.

### Qué se agregó antes de medir

El 2026-12-19 se buscó, sin mirar ningún resultado, qué faltaba para saber si el asistente funciona o no. Se agregaron dos medidas y cambió cómo se informan otras ([plan](../specs/evaluation-plan.md#5-qué-más-se-informa)):

| Medida | Qué la respalda |
|---|---|
| Notas correctas por completo | Ni el resultado ni la explicación bastan para saber si el motivo era bueno: en [Wornow y otros][6], el 75 % de las decisiones incorrectas traía una explicación que los médicos consideraron correcta, en todo o en parte. La medida exacta es nuestra: no encontramos un artículo que la informe |
| Inventado, omitido y mal leído | [TrialGPT][1] confunde «no excluido» con «sin información». Usar mal un dato ausente es una de las cuatro fallas que [MSK-MATCH][8] encontró en el modelo solo. Un [estudio de resúmenes clínicos][26] también separa lo inventado de lo omitido, cada uno con su total |
| Sin margen sobre criterios | [MIMIC-CTRL-2026][9] calcula sus intervalos remuestreando pacientes y no criterios, porque los de un mismo paciente no son independientes |
| Límite exacto en vez de la regla de 3 | El [texto que la explica][27] la da para más de 30 casos |

## Qué tan firme es

- **Bien respaldado:** que una métrica global esconde errores graves, y que lo no concluyente debe contarse en el total. Los márgenes y
  valores p son cálculos reproducibles.
- **De otro contexto:** las guías tratan sobre todo modelos con probabilidad, dos clases o imágenes. No encontramos estudios en español ni en
  Chile sobre selección de pacientes con estas métricas.
- **Juicio nuestro:** los valores de los límites y no hacer una prueba estadística.
- **Optimista:** todos los cálculos suponen errores independientes. Con notas parecidas, los márgenes reales son más anchos.
- **Inferencia:** el empate con la regla se espera porque una regla corta coincidió, en las 30 notas sin etiqueta, con la lectura hecha por un
  modelo de IA. No es una medición.
- **Posible sesgo:** informar precision y notas en «revisar», y no usar F1, ya se había propuesto antes de investigar. Las fuentes apuntan a lo
  mismo, pero no es una conclusión a ciegas.

## Detalle para construir

### Tabla de resultados para el README

Es la propuesta inicial. Lo que se informa hoy está en el [plan](../specs/evaluation-plan.md#5-qué-más-se-informa).

> **Resultado.** El asistente descartó a _ de 10 candidatos y acertó _ de 30 notas. La regla simple descartó a _ y acertó _.
> Con 30 notas, una diferencia de pocas notas puede ser azar.

| | Mínimo | Asistente | Regla simple | Siempre «revisar» |
|---|---|---|---|---|
| Candidatos descartados (de 10) | 0 | _ | _ | 0 |
| **Resultados correctos (de 30)** | 27 | _ | _ | 6 |
| «Revisar» descartados (de 6) | 0 | _ | _ | 0 |
| Candidatos detectados (de 10) | 9 | _ | _ | 0 |
| Avisos de «posible candidato» correctos | — | _ de _ | _ de _ | — |
| Enviadas a «revisar» (lo correcto: 6) | — | _ | _ | 30 |
| Costo por nota | — | _ | 0 | 0 |

Era una propuesta de formato, y por eso tiene espacios en blanco: los resultados están en los [reportes](../../reports/README.md). Debajo irían, en este orden:

1. La matriz de 3 × 3 del asistente, con los errores graves marcados.
2. «Solo acierta el asistente: _. Solo acierta la regla: _.»
3. «Tres corridas: _, _ y _. _ de 30 notas dieron siempre lo mismo.»
4. «Son 30 notas ficticias y parecidas. _ de 30 es compatible con una tasa real de _ a _ %. 0 de 10 no es riesgo cero: podría llegar a 26 %.»
5. Los 3 errores explicados (CA7) y un enlace al reporte completo.

Reglas de presentación: conteos antes que porcentajes («28 de 30»); requisitos y metas propias por separado; casos propios en otra tabla y
nunca sumados; y una frase sobre las alternativas: «No usamos F1 porque no distingue perder a un candidato de mandarlo a revisar».

### Unidades y denominadores fáciles de errar

| Medida | Cómo contarla | Por qué |
|---|---|---|
| Casi todo | Por nota, no por dato | Los 7 datos de una nota comparten redacción. «205 de 210» siguen siendo 30 notas |
| Acierto por criterio | Con cuántas notas tiene cada valor | Si casi todas comparten valor, responder siempre ese parece excelente |
| Errores de extracción | Inventados sobre ausentes; omitidos y mal leídos sobre presentes | Un dato inventado puede descartar a un paciente. F1 los junta |
| Verificación | Datos malos aceptados y buenos rechazados, siempre juntos | Cada uno baja a costa del otro |
| Ocultamiento | Notas con algún dato visible y, aparte, notas que perdieron un dato clínico | F1 trata igual una filtración que ocultar una palabra de más |
| Pares con un solo cambio | Par resuelto: las dos versiones correctas. Aparte, los pares con la misma respuesta en ambas | Quien responde siempre lo mismo acierta la mitad de las notas y ningún par cuando el cambio altera la respuesta ([contrast sets][12]) |
| Notas en «revisar» | Siempre junto al 6 correcto | Menos no es mejor: 3 de 30 puede significar que inventó datos |
| Costo por nota | Total gastado, con reintentos y fallas, dividido por las notas intentadas | Lo fallido también se paga |
| Tiempo por nota | Mediana y máximo; el p95, desde 60 notas | Con 30, el p95 es el penúltimo valor |

### Sistemas para probar la evaluación

Los tres límites, sin las condiciones ni las medidas que los acompañan, aceptarían estos sistemas:

| Sistema | Correctos | Dónde se ve |
|---|---|---|
| Avisa por 3 personas que usan insulina | 27 | CA5, exigido en todas las notas que correspondan |
| Da por verificado un dato ausente en 3 de los 6 «revisar» | 27 | CA4 si falta la HbA1c. Lo demás, solo en la precision |
| Acierta los 14 «no candidato» por un motivo equivocado | 30 | Aciertos por criterio |
| Deja un nombre visible que sus reglas no ven | 30 | Búsqueda de datos personales con una lista independiente |
| Descarta candidatos con frases distintas a las oficiales | 29 | Casos reservados |
| Cambia de respuesta en 6 notas según la corrida | 28 | Notas con el mismo resultado en todas las corridas |

Y rechazarían estos tres:

- **4 N→R sin otro error (26 correctos).** Es la única incoherencia: es menos grave que 3 avisos equivocados, que sí pasan. Se acepta para no
  agregar reglas por una nota.
- **2 C→R (28).** El médico igual recibe un aviso, porque también se avisa en «revisar» ([S3](../assumptions.md)).
- **1 R→N (29).** Estricto, pero coherente con R5.

Al recorrer todas las combinaciones permitidas, los peores casos aceptados son 10 avisos correctos de 13 (77 %), 3 de los 6 «revisar» en su
lugar, y entre 3 y 9 notas en «revisar».

### Para un uso real

- Revisar a mano una muestra de los «no candidato»: nadie ve un descarte falso, y las otras medidas no lo muestran.
- Seguir los avisos aceptados y descartados por los médicos.
- Medir con notas reales y la proporción real de candidatos.
- Dos personas con formación clínica que etiqueten lo mismo, y kappa entre ellas, para saber cuánto acuerdo es posible.
- Curva de riesgo contra cobertura, solo si el sistema llega a entregar un nivel de confianza.

## Fuentes

Consultadas el 2026-12-18. Ninguna se leyó completa.

**Leídas en las partes de métricas y resultados:** [TrialGPT, versión 5][1] · [Van Calster y otros, 2024][2] (versión de arXiv) ·
[Metrics Reloaded, 2024][3] · [Shinkins y otros, BMJ, 2013][4] · [n2c2 2018, tarea 1][5] · [Wornow y otros, 2024][6] ·
[MSK-MATCH, 2025][8] (arXiv, sin confirmar revisión por pares) · [MIMIC-CTRL-2026][9] ·
[Fagerland y otros, 2013][11] · [Contrast Sets, 2020][12] · [revisión de alcance, JCO CCI, 2025][13] ·
[Verifiable by Construction, 2026][15] · [Opitz, 2024][24] · [Atil y otros, versión 5, 2025][25]

**Abiertas el 2026-12-19, en las partes citadas:** [invenciones y omisiones en resúmenes clínicos, 2025][26] · [regla de 3, BMJ, 1995][27]

**Leídas solo en resumen:** [RECTIFIER, NEJM AI, 2024][7] · [Swaminathan y otros, JAMIA, 2023][23]

**No se pudo leer:** PANCR-AI (JMIR Cancer, 2026). No se usa como evidencia.

[1]: https://arxiv.org/abs/2307.15051v5
[2]: https://arxiv.org/abs/2412.10288
[3]: https://pmc.ncbi.nlm.nih.gov/articles/PMC11182665/
[4]: https://eprints.whiterose.ac.uk/id/eprint/101684/1/BMJ%20Inconclusive%20results.pdf
[5]: https://pmc.ncbi.nlm.nih.gov/articles/PMC6798568/
[6]: https://arxiv.org/abs/2402.05125v3
[7]: https://doi.org/10.1056/AIoa2400181
[8]: https://arxiv.org/abs/2511.05696
[9]: https://aclanthology.org/2026.findings-emnlp.1297.pdf
[11]: https://doi.org/10.1186/1471-2288-13-91
[12]: https://arxiv.org/abs/2004.02709
[13]: https://pmc.ncbi.nlm.nih.gov/articles/PMC12169815/
[15]: https://arxiv.org/abs/2609.15964
[23]: https://doi.org/10.1093/jamia/ocad182
[24]: https://arxiv.org/abs/2404.16958
[25]: https://arxiv.org/abs/2408.04667
[26]: https://pmc.ncbi.nlm.nih.gov/articles/PMC12075489/
[27]: https://pmc.ncbi.nlm.nih.gov/articles/PMC2550668/
