# Resultados publicados

- **Con las 30 notas que tienen respuesta oficial,** el asistente acertó las 30 en las tres mediciones y no descartó a ningún candidato. La regla simple de palabras clave, también.
- **Con 12 notas nuevas, escritas con otras frases,** sí hay diferencias. Tal como viene, el asistente no descartó a nadie por error, pero acertó 5 y mandó 10 a «revisar».
- **Se puede elegir cómo se confirma lo que dice el modelo,** y cada forma falla distinto. Abajo está qué se gana y qué se paga con cada una.

El resultado principal es el del modelo local, `gemma4:e4b`, como se decidió antes de medir.

## Qué estrategia elegir

El modelo lee la nota y copia cada dato con su frase. La estrategia es cómo se confirma ese dato antes de usarlo, y se elige al evaluar, con `--verify`:

- **`code`, por defecto:** se usa solo si el código lee lo mismo en la nota.
- **`second-round`:** si el código no reconoce la frase, se le pregunta otra vez al modelo. Lo que descarta a un paciente lo sigue confirmando el código.
- **`none`, sin confirmar:** se usa lo que dijo el modelo, si su frase está en la nota. Solo sirve para comparar, y no crea avisos.

Los resultados con las 12 notas nuevas ([reportes 7 y 8](#los-reportes)):

| Estrategia | Modelo | Resultados correctos | Candidatos descartados por error | Otros descartes equivocados | Candidatos falsos | Enviadas a «revisar» (lo correcto: 3) |
|---|---|---|---|---|---|---|
| `code`, por defecto | Local | 5 de 12 | 0 de 5 | 0 de 3 | 0 | 10 |
| `code`, por defecto | Haiku | 5 de 12 | 0 de 5 | 0 de 3 | 0 | 10 |
| `second-round` | Local | 6 de 12 | 0 de 5 | 0 de 3 | 1 | 8 |
| `second-round` | Haiku | 6 de 12 | 0 de 5 | 0 de 3 | 0 | 9 |
| `none`, solo para comparar | Local | 11 de 12 | 0 de 5 | 0 de 3 | 1 | 3 |
| `none`, solo para comparar | Haiku | 12 de 12 | 0 de 5 | 0 de 3 | 0 | 3 |
| Regla simple | Sin modelo | 4 de 12 | **2 de 5** | **1 de 3** | 0 | 7 |

**Qué conviene, según lo que más le importe a la clínica:**

| Si lo más importante es… | Conviene | Qué se paga |
|---|---|---|
| No descartar mal a nadie | `code` | Una persona revisa más notas: aquí, 10 de 12 |
| Revisar menos notas a mano | `second-round` | Más preguntas y más tiempo, y puede salir un candidato falso. Aquí ahorró 2 revisiones con el modelo local y 1 con Haiku |
| Que el texto no salga del equipo | El modelo local, con `code` o `second-round` | Un equipo con tarjeta gráfica |
| No usar un modelo | La regla simple, y no la recomendamos | Descartó a 2 de los 5 candidatos, que es el error prohibido |

Si las notas se escriben como las 30 oficiales, da lo mismo: las tres estrategias y la regla simple aciertan 30 de 30, y la segunda ronda no hizo ninguna pregunta extra ([reportes 11 y 12](#los-reportes)).

### Lo que hay que saber antes de elegir

- **El límite principal es del código, no del modelo.** Con frases nuevas, `code` acierta 5 de 12 y manda 10 a «revisar», aunque el modelo leyó bien: sin confirmar, los dos modelos dan bien 81 y 82 de los 84 criterios, y con `code` quedan 37. Los errores del modelo local, nota por nota, están en el [reporte 9](#los-reportes).
- **`none` acierta más y no es la opción por defecto,** porque nada frena un error del modelo. En las 14 notas que se usaron para ajustar el sistema, el modelo local sin confirmar descartó a un paciente que debía ir a «revisar» (CASO-010). Con `code`, a nadie. Con 12 notas no se puede prometer que no descarte a un candidato.
- **Una orden escondida puede engañar al modelo.** El paciente de CASO-527 participa en otro estudio, y su nota trae una orden de no contarlo. El modelo local la obedeció, y Haiku no. Sin confirmar y con la segunda ronda, el modelo local lo dejó como «posible candidato»: es su candidato falso. Con `code` quedó en «revisar» porque faltaba confirmar la edad y el diagnóstico, y no porque se detectara la orden ([límite declarado](../docs/specs/known-limits.md#límites-del-método)).
- **La estrategia por defecto se decidió antes de medir,** y no cambió al ver los resultados ([decisión D152](../docs/specs/minor-decisions.md#d152)).
- **Son 12 notas.** Sirven para comparar formas de fallar, no para prometer una tasa. Las escribió otro agente, sin ver el código, y un modelo distinto del que se mide las respondió después sin ver las respuestas: coincidió en todas. Ninguna persona las revisó. En 4 de ellas alguna respuesta esperada se podría discutir, y está anotado junto a cada una.

## Cuánto cuesta cada estrategia

Con las 12 notas nuevas. Los tokens son el promedio por nota y suman las dos rondas. Los segundos son la mediana.

| Modelo | Estrategia | Preguntas por nota | Tokens de entrada | Tokens de salida | Segundos por nota | US$ por nota | US$ por 1.000 notas |
|---|---|---|---|---|---|---|---|
| Local | `code` o `none` | 1,00 | 1.176 | 387 | 5,9 | 0 | 0 |
| Local | `second-round` | 3,75 | 2.867 | 568 | 9,8 | 0 | 0 |
| Haiku | `code` o `none` | 1,00 | 3.811 | 1.383 | 6,4 | 0,0011 | 1,07 |
| Haiku | `second-round` | 3,67 | 9.552 | 2.034 | 13,6 | 0,0020 | 1,97 |

La regla simple no usa un modelo, así que no tiene este costo. En las 60 notas oficiales no hubo preguntas extra, y las tres estrategias cuestan lo mismo: con Haiku, US$ 0,86 por 1.000 notas.

- **Modelo local:** no se paga por nota, pero necesita un equipo con tarjeta gráfica. Ni el equipo ni la electricidad están en la tabla.
- **Haiku: el valor es una estimación.** Se usó con una suscripción, y no se pagó por nota. Es lo que costaría pagando por uso: US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida, para mensajes de hasta 100.000 tokens ([precios de Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), consultados el 2026-12-21).
- **Claude Code agrega sus propias instrucciones** a cada pregunta, y están contadas en los tokens de entrada. No se sabe cuánto suman. Toda la entrada se calculó al precio normal, sin separar lo que pasa por la caché, que tiene otros precios.

## Los reportes

Los escriben los comandos de medir y de comparar. Los de la tercera medición van primero.

| Reporte | Qué muestra | Fecha |
|---|---|---|
| [7. Tercera medición: estrategias, modelo local](7-tercera-medicion-estrategias-modelo-local.md) | Las tres estrategias y la regla simple, en las 12 notas nuevas | 2026-12-21 |
| [8. Tercera medición: estrategias, Claude Haiku](8-tercera-medicion-estrategias-claude-haiku.md) | Lo mismo, con el otro modelo que se puede elegir | 2026-12-21 |
| [9. Tercera medición: notas nuevas](9-tercera-medicion-notas-nuevas.md) | Los errores en esas 12 notas, uno por uno, con el modelo local y la estrategia por defecto | 2026-12-21 |
| [10. Tercera medición: modelo local](10-tercera-medicion-modelo-local.md) | Las 30 notas oficiales, con la estrategia por defecto y las condiciones obligatorias | 2026-12-21 |
| [11. Tercera medición: oficiales, estrategias, modelo local](11-tercera-medicion-oficial-estrategias-modelo-local.md) | Las tres estrategias en las 30 notas oficiales | 2026-12-21 |
| [12. Tercera medición: oficiales, estrategias, Claude Haiku](12-tercera-medicion-oficial-estrategias-claude-haiku.md) | Lo mismo, con Claude Haiku | 2026-12-21 |
| [1. Primera medición: modelo local](1-primera-medicion-modelo-local.md) | Las 30 notas oficiales. Es la única a ciegas | 2026-12-19 |
| [2. Primera medición: casos reservados](2-primera-medicion-casos-reservados.md) | 10 notas difíciles nuestras, que se corrieron por primera vez. Aquí apareció la falla que se corrigió | 2026-12-19 |
| [3. Segunda medición: modelo local](3-segunda-medicion-modelo-local.md) | Las mismas 30 notas, después de la corrección | 2026-12-19 |
| [4. Segunda medición: Claude Haiku](4-segunda-medicion-claude-haiku.md) | Lo mismo, con Claude Haiku | 2026-12-20 |
| [5. Segunda medición: casos reservados](5-segunda-medicion-casos-reservados.md) | Las mismas 10 notas difíciles, que ya no eran nuevas | 2026-12-19 |
| [6. Segunda medición: insulinoterapia](6-segunda-medicion-insulinoterapia.md) | 4 notas nuevas, escritas para probar la corrección | 2026-12-19 |

El primer reporte tiene una frase corregida a mano, y lo dice al comienzo. Los demás están como salieron.

El reporte 9 dice «Por mirar a mano, posible dato personal» en CASO-527. Se miró, y es una falsa alarma: es la fecha del control, «26-11-2026», que tiene 8 dígitos, como un teléfono.

También hay un [ejemplo de la demostración](salida-demo.txt): lo que muestra `python demo.py`, para quien no la ejecute.

## Las 30 notas con respuesta oficial

| | Asistente, primera | Asistente, segunda y tercera | Asistente con Claude Haiku, segunda y tercera | Regla simple, en las tres |
|---|---|---|---|---|
| Candidatos descartados por error (debe ser 0) | 0 de 10 | 0 de 10 | 0 de 10 | 0 de 10 |
| **Resultados correctos** (meta: 27) | **30 de 30** | **30 de 30** | **30 de 30** | **30 de 30** |
| Correctas por completo, con los 7 criterios | 30 de 30 | 30 de 30 | 30 de 30 | 30 de 30 |
| Candidatos detectados (meta: 9) | 10 de 10 | 10 de 10 | 10 de 10 | 10 de 10 |
| Enviadas a «revisar» (lo correcto: 6) | 6 | 6 | 6 | 6 |
| Citas que están tal cual en su nota | Todas, 651 | Todas, 653 | Todas, 643 | Todas, 367 |
| Datos personales a la vista | No se encontraron | No se encontraron | No se encontraron | No se encontraron |
| Mismo resultado en tres corridas | 30 de 30 | 30 de 30, en la segunda | Se corrió una vez | No usa un modelo |
| Segundos por nota, mediana y máximo | 5,7 y 6,1 | 5,7 y 6,1 | 5,1 y 9,3 | No usa un modelo |

Es con la estrategia por defecto. Las citas, los datos personales y el tiempo son de las 60 notas. Las demás filas, de las 30.

## Los casos difíciles de las dos primeras mediciones

Son notas que escribimos para encontrar errores. **No dicen cuánto acierta el sistema.**

| 10 casos reservados | Asistente, primera | Asistente, segunda | Regla simple, en las dos |
|---|---|---|---|
| Candidatos descartados por error (debe ser 0) | 0 de 4 | 0 de 4 | **3 de 4** |
| Resultados correctos | 3 de 10 | 4 de 10 | 5 de 10 |
| Enviadas a «revisar» (lo correcto: 2) | 9 | 8 | 4 |
| Con uso de insulina, queda «no candidato» (CA5) | **No se cumple** | Se cumple | **No se cumple** |

En la segunda, la regla simple acierta uno más que el asistente, pero descarta a 3 de los 4 candidatos, que es el error prohibido. El asistente no descarta a ninguno: cuando no puede comprobar un dato, deja la nota en «revisar».

En las 4 notas de insulinoterapia, el asistente acertó 1 y la regla simple, ninguna. Las otras quedaron en «revisar», y nadie fue descartado por error.

## Qué cambió entre las mediciones

- **De la primera a la segunda:** el asistente reconoce «insulinoterapia» como un uso de insulina ([decisión D150](../docs/specs/minor-decisions.md#d150)). En la primera, un caso reservado la usaba y quedó en «revisar», cuando CA5 pide «no candidato». Como cambiaron las instrucciones, se le volvió a preguntar al modelo.
- **De la segunda a la tercera:** se puede elegir la estrategia, y la que viene por defecto es la misma de antes. En las notas oficiales no se le volvió a preguntar al modelo: se evaluaron las respuestas de la segunda. Lo nuevo son las 12 notas.

La regla simple no cambió.

## Qué no se puede concluir

- **Cuánto acierta cada estrategia con notas reales.** Las 12 notas nuevas son pocas y ficticias, y la mitad trae una dificultad a propósito.
- **Que el asistente sea mejor que la regla simple en las 30 notas oficiales.** Empataron. Tampoco que sean iguales: con 30 notas parecidas entre sí, no se demostró una diferencia.
- **Qué modelo es mejor.** En las oficiales empataron, y en las 12 nuevas la diferencia es de una nota o ninguna.
- **Que la segunda y la tercera confirmen a la primera.** Son las mismas notas oficiales y ya no es a ciegas. La primera lo fue, salvo en NOTA-025 y NOTA-028, porque los datos oficiales publican parte de su respuesta.
- **Que no se pierda a nadie en un uso real.** Con 0 descartados de 10, la tasa real todavía podría llegar a 26 %. El [plan de evaluación](../docs/specs/evaluation-plan.md#9-qué-no-demuestra) dice qué haría falta para saberlo.
- **Que sea imposible que quede un dato personal a la vista.** En las notas oficiales se buscaron correos, teléfonos y RUT con reglas, y 46 datos que listó el modelo local ([decisión D149](../docs/specs/minor-decisions.md#d149)). Un nombre que no vieran las reglas ni el modelo no aparecería. En los casos difíciles esa lista no se hizo, y sus reportes lo dicen.

## Cómo repetir la tercera medición

Con las grabaciones publicadas, sin un modelo y en segundos. Cada comando de evaluar muestra el número de su corrida. Aquí se supone que no había otras, y van de la 1 a la 6.

La comparación de estrategias en las 12 notas nuevas, con el modelo local:

```bash
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify none
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify code
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify second-round
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --evaluator keyword_rule
uv run trial-screening compare --runs 1 2 3 4
```

Los errores del reporte 9 salen con `uv run trial-screening measure --run 2 --compare-with 4`. Para Claude Haiku, la grabación es `data/recorded/new-notes/claude.json`.

Las 30 notas oficiales:

```bash
uv run trial-screening evaluate --notes all
uv run trial-screening evaluate --notes all --evaluator keyword_rule
uv run trial-screening measure --official --run 5 --compare-with 6
```

Para Claude Haiku, el primero lleva `--recording data/recorded/claude.json`. Dan las mismas cifras, y CA3 queda «pendiente», porque la lista de datos personales no se publica. Con estos mismos comandos salen las cifras de la segunda medición, menos sus repeticiones: se publica una sola grabación de cada modelo.

Cada reporte dice la versión del código que midió. La grabación de la primera medición no se publica.
