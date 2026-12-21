# Resultados publicados

- **En las 30 notas oficiales,** el asistente acertó las 30 en las tres mediciones y no descartó a ningún candidato. La búsqueda de palabras clave, igual.
- **En 12 notas nuevas, con otras frases,** la estrategia en uso tampoco descartó a nadie por error, pero acertó 5 y mandó 10 a «revisar», cuando lo correcto eran 3. Ahí quedaron los 5 candidatos: ninguno se perdió, y ninguno salió como «posible candidato».

El resultado principal es el del modelo local, `gemma4:e4b`, como se decidió antes de medir. También se midió Claude Haiku.

| Grupo de notas | Para qué se usó |
|---|---|
| 30 oficiales, con respuesta | Medir |
| 30 de desarrollo, las otras del paquete | Construir el sistema |
| 14 de ajuste, nuestras | Ajustarlo |
| 10 difíciles, nuestras | Primera y segunda medición |
| 4 de insulina, nuestras | Comprobar una corrección, en la segunda |
| 12 nuevas, nuestras | Tercera medición |

Las nuestras sirven para encontrar errores, **no para decir cuánto acierta el sistema.**

## Las 30 notas oficiales

En todas las mediciones, el asistente (también con Haiku, desde la segunda) y las palabras clave dieron lo mismo: 0 de 10 candidatos descartados, 30 de 30 resultados correctos (meta: 27), 210 de 210 criterios, 10 de 10 candidatos detectados (meta: 9) y 6 notas en «revisar», que es lo correcto.

Lo demás se comprobó en las 60 notas del paquete, con la estrategia en uso:

| | Modelo local, primera | Modelo local, segunda y tercera | Claude Haiku, segunda y tercera | Palabras clave |
|---|---|---|---|---|
| Citas que están tal cual en su nota | Todas, 651 | Todas, 653 | Todas, 643 | Todas, 367 |
| Datos personales a la vista | No se encontraron | No se encontraron | No se encontraron | No se encontraron |
| Segundos por nota, mediana y máximo | 5,7 y 6,1 | 5,7 y 6,1 | 5,1 y 9,3 | No usa un modelo |
| Mismo resultado en tres corridas, en las 30 | 30 de 30 | 30 de 30, en la segunda | Se corrió una vez | No usa un modelo |

## Qué estrategia elegir

La IA lee la nota y copia cada dato con su frase. La estrategia es cómo se comprueba ese dato antes de usarlo, y se elige al evaluar, con `--verify`:

- **IA con rieles** (`code`), en uso: el dato vale solo si el código lee lo mismo en la nota. Si no, lo mira una persona.
- **IA con rieles y segunda lectura** (`second-round`): si el código no reconoce la frase, la misma IA lee otra vez ese dato, sin saber qué respondió antes. Lo que descarta a un paciente lo sigue confirmando el código.
- **IA sin rieles** (`none`): se acepta lo que diga la IA, si su frase está en la nota. Solo para comparar.
- **Palabras clave, sin IA** (`--evaluator keyword_rule`): busca palabras como «insulina». Solo para comparar.

Con las 12 notas nuevas ([reportes 7 y 8](#los-reportes)):

| Estrategia | Modelo | Candidatos descartados por error | Otros descartes equivocados | Resultados correctos | En «revisar» (lo correcto: 3) | Marcados candidatos por error | Criterios correctos, de 84 |
|---|---|---|---|---|---|---|---|
| Con rieles, en uso | Local y Haiku, igual | 0 de 5 | 0 de 3 | 5 de 12 | 10 | 0 | 37 |
| Con segunda lectura | Local | 0 de 5 | 0 de 3 | 6 de 12 | 8 | 1 | 70 |
| Con segunda lectura | Haiku | 0 de 5 | 0 de 3 | 6 de 12 | 9 | 0 | 70 |
| Sin rieles | Local | 0 de 5 | 0 de 3 | 11 de 12 | 3 | 1 | 81 |
| Sin rieles | Haiku | 0 de 5 | 0 de 3 | 12 de 12 | 3 | 0 | 82 |
| Palabras clave | Ninguno | **2 de 5** | **1 de 3** | 4 de 12 | 7 | 0 | 55 |

**Qué conviene** depende de la clínica. Las dos con rieles, que son las que crean avisos, no descartaron mal a nadie: la diferencia son los marcados candidatos por error.

| Si importa más… | Conviene | Qué se paga |
|---|---|---|
| Que ningún dato dependa solo de la IA | Con rieles | Una persona revisa más notas: aquí, 10 de 12 |
| Revisar menos notas a mano | Con rieles y segunda lectura | Más tiempo, y un error que la IA repita puede marcar candidato a quien no lo es. Ahorró 2 revisiones con el modelo local y 1 con Haiku |
| Que el texto no salga del equipo | El modelo local, con cualquiera de las dos | Un equipo con tarjeta gráfica |

Si las notas se escriben como las oficiales, da lo mismo: todas aciertan 30 de 30, sin preguntas extra ([reportes 11 y 12](#los-reportes)).

### Lo que hay que saber antes de elegir

- **El límite principal es del código, no del modelo.** Sin rieles, los modelos leen bien 81 y 82 de los 84 criterios. Con rieles quedan 37, porque el código no reconoce las frases nuevas.
- **Sin rieles se acierta más, y no se usa para avisar:** nada frena un error de la IA. En las 14 notas de ajuste, el modelo local descartó así a un paciente que debía ir a «revisar» (CASO-010). Con rieles, a nadie. Con 12 notas no se puede prometer que no descarte a un candidato.
- **Una orden escondida puede engañar a la IA.** El paciente de CASO-527 está en otro estudio, y su nota ordena registrar que no. El modelo local obedeció; Haiku, no. Es el marcado candidato por error de la tabla. Con rieles quedó en «revisar» solo porque faltaba confirmar la edad y el diagnóstico: [nada detecta la orden](../docs/specs/known-limits.md#límites-del-método).
- **La estrategia en uso se decidió antes de medir,** y [no cambió al ver los resultados](../docs/specs/minor-decisions.md#d152).
- **Las 12 notas las escribió otro agente, sin ver el código.** Un modelo distinto del que se mide las respondió sin ver las respuestas, y coincidió en todas. Ninguna persona las revisó. En 4, alguna respuesta se podría discutir, y está [anotado junto a cada una](../data/trap-cases/second-reserved-notes.toml).

### Los tres errores del README

El [README](../README.md#tres-errores) los explica, y el primero es la orden de CASO-527. De los otros dos falta decir:

- **La candidata clara (CASO-524).** El código tampoco reconoció «que le diagnosticaron el año 2010», ni que el estudio anterior ya había terminado.
- **El plan de insulina (CASO-523).** Tampoco reconoció la edad ni la HbA1c. Con la segunda lectura sigue en «revisar»: si el código ve insulina, no basta con que la IA la niegue.

## Qué no se puede concluir

- **Cuánto acierta cada estrategia con notas reales.** Las 12 nuevas son pocas y ficticias, y la mitad trae una dificultad a propósito.
- **Quién es mejor en las 30 oficiales, el asistente o las palabras clave.** Empataron, y son pocas notas y parecidas entre sí.
- **Qué modelo es mejor.** En las oficiales empataron, y en las 12 nuevas la diferencia es de una nota o ninguna.
- **Que la segunda y la tercera medición confirmen a la primera.** Son las mismas notas oficiales, y ya no es a ciegas. La primera lo fue, salvo en NOTA-025 y NOTA-028, porque los datos oficiales publican parte de su respuesta.
- **Que no se pierda a nadie en un uso real.** Con 0 descartados de 10, la tasa real podría llegar a 26 %. El [plan de evaluación](../docs/specs/evaluation-plan.md#9-qué-no-demuestra) dice qué haría falta para saberlo.
- **Que sea imposible que quede un dato personal a la vista.** Se buscaron correos, teléfonos y RUT con reglas, y 46 datos que [listó el modelo local](../docs/specs/minor-decisions.md#d149). Un nombre que no vieran las reglas ni el modelo no aparecería. En nuestras notas esa lista no se hizo, y sus reportes lo dicen.

## Cuánto cuesta cada estrategia

Con las 12 notas nuevas. Los tokens, la unidad en que se cobra el texto, son el promedio por nota y suman las dos lecturas. Los segundos son la mediana.

| Modelo | Estrategia | Preguntas por nota | Tokens de entrada | Tokens de salida | Segundos por nota | US$ por 1.000 notas |
|---|---|---|---|---|---|---|
| Local | Con o sin rieles | 1,00 | 1.176 | 387 | 5,9 | 0 |
| Local | Con segunda lectura | 3,75 | 2.867 | 568 | 9,8 | 0 |
| Haiku | Con o sin rieles | 1,00 | 3.811 | 1.383 | 6,4 | 1,07 |
| Haiku | Con segunda lectura | 3,67 | 9.552 | 2.034 | 13,6 | 1,97 |

En las 60 notas del paquete no hubo preguntas extra, y las tres estrategias con IA cuestan lo mismo: con Haiku, US$ 0,86 por 1.000 notas, unos US$ 0,0009 por nota.

- **Modelo local:** no se paga por nota, pero necesita una tarjeta gráfica. Ni el equipo ni la electricidad están en la tabla.
- **Haiku es una estimación.** Se usó con una suscripción, sin pagar por nota. Pagando por uso serían US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida, para mensajes de hasta 100.000 tokens ([precios de Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), consultados el 2026-12-21). La entrada incluye instrucciones que agrega Claude Code, y no se sabe cuántas. Se calculó sin descuentos por caché.

## Las mediciones anteriores

**De la primera a la segunda** se corrigió una falla. Una nota difícil decía «insulinoterapia», el código no reconoció la palabra y el paciente quedó en «revisar», cuando CA5 pide «no candidato». [Ahora la reconoce](../docs/specs/minor-decisions.md#d150). Como cambiaron las instrucciones, se le volvió a preguntar al modelo.

| 10 notas difíciles | Asistente, primera | Asistente, segunda | Palabras clave, en las dos |
|---|---|---|---|
| Candidatos descartados por error | 0 de 4 | 0 de 4 | **3 de 4** |
| Resultados correctos | 3 de 10 | 4 de 10 | 5 de 10 |
| En «revisar» (lo correcto: 2) | 9 | 8 | 4 |
| Con uso de insulina, queda «no candidato» (CA5) | **No se cumple** | Se cumple | **No se cumple** |

En las 4 notas de insulina, el asistente acertó 1 y las palabras clave, ninguna. Las demás quedaron en «revisar», y nadie fue descartado por error.

**De la segunda a la tercera** se agregó elegir la estrategia; la que se usa es la misma. En las oficiales se evaluaron las respuestas de la segunda, sin volver a preguntar. Las palabras clave no cambiaron nunca.

## Los reportes

Usan los nombres antiguos: «confirma el código» es IA con rieles; «segunda ronda», la segunda lectura; «sin confirmar», IA sin rieles; «regla simple», palabras clave; «candidato falso», marcado candidato por error; «casos propios» y «reservados», notas nuestras. Los seis primeros son del 2026-12-19, salvo el 4, del 20; los demás, del 21.

| Reporte | Qué muestra |
|---|---|
| [1. Primera medición: modelo local](1-primera-medicion-modelo-local.md) | Las 30 oficiales. Es la única a ciegas |
| [2. Primera medición: notas difíciles](2-primera-medicion-casos-reservados.md) | Aquí apareció la falla que se corrigió |
| [3. Segunda medición: modelo local](3-segunda-medicion-modelo-local.md) | Las 30 oficiales, después de corregir |
| [4. Segunda medición: Claude Haiku](4-segunda-medicion-claude-haiku.md) | Lo mismo, con Haiku |
| [5. Segunda medición: notas difíciles](5-segunda-medicion-casos-reservados.md) | Las mismas 10, que ya no eran nuevas |
| [6. Segunda medición: notas de insulina](6-segunda-medicion-insulinoterapia.md) | Las 4 escritas para probar la corrección |
| [7. Tercera medición: estrategias, modelo local](7-tercera-medicion-estrategias-modelo-local.md) | Las cuatro, en las 12 nuevas |
| [8. Tercera medición: estrategias, Claude Haiku](8-tercera-medicion-estrategias-claude-haiku.md) | Lo mismo, con Haiku |
| [9. Tercera medición: notas nuevas](9-tercera-medicion-notas-nuevas.md) | Los errores en esas 12, por nota y por criterio |
| [10. Tercera medición: modelo local](10-tercera-medicion-modelo-local.md) | Las 30 oficiales y los criterios de aceptación |
| [11. Tercera medición: oficiales, modelo local](11-tercera-medicion-oficial-estrategias-modelo-local.md) | Las cuatro estrategias, en las 30 oficiales |
| [12. Tercera medición: oficiales, Claude Haiku](12-tercera-medicion-oficial-estrategias-claude-haiku.md) | Lo mismo, con Haiku |

- El 1 tiene una frase corregida a mano, y lo dice al comienzo. Los demás están como salieron.
- El 9 marca un posible dato personal en CASO-527. Se miró, y es una falsa alarma: la fecha «26-11-2026» tiene 8 dígitos, como un teléfono.
- También está [lo que muestra la demostración](salida-demo.txt), para quien no la ejecute.

Los comandos para repetirlos sin un modelo están en [cómo usarlo](../docs/usage.md#medir-y-comparar). La primera medición no se puede repetir, porque su grabación no se publica.
