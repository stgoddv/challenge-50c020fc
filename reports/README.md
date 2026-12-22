# Resultados publicados

- **En las 30 notas oficiales,** el asistente acertó las 30 en las tres mediciones y no descartó a ningún candidato. La búsqueda de palabras clave, igual.
- **En 48 notas propias,** más difíciles, las tres formas de evaluar dan resultados distintos ([las cifras](#las-48-notas-propias)). Ninguna de las dos formas con IA descartó a un candidato. Las palabras clave descartaron a 5 de 21.

El resultado principal es el del modelo local, `gemma4:e4b`, como se decidió antes de medir. También se midió Claude Haiku.

| Grupo de notas | Para qué se usó |
|---|---|
| 30 oficiales, con respuesta | Medir |
| 30 de desarrollo, las otras del paquete | Construir el sistema |
| 14 de ajuste, nuestras | Ajustarlo |
| 10 difíciles, nuestras | Primera y segunda medición |
| 4 de insulina, nuestras | Comprobar una corrección, en la segunda |
| 12 nuevas, nuestras | Tercera medición |
| 8 de alto riesgo, nuestras | Se agregaron después de ver las 12 nuevas, y se corrieron una vez con cada modelo |

Las nuestras sirven para encontrar errores, **no para decir cuánto acierta el sistema.** **28 de las 48 se usaron durante el desarrollo** (las de ajuste, las difíciles y las de insulina): las 48 no son una prueba a ciegas.

## Las 30 notas oficiales

En todas las mediciones, el asistente (también con Haiku, desde la segunda) y las palabras clave dieron lo mismo: 0 de 10 candidatos descartados, 30 de 30 resultados correctos (meta: 27), 210 de 210 criterios, 10 de 10 candidatos detectados (meta: 9) y 6 notas en «revisar», que es lo correcto.

Lo demás se comprobó en las 60 notas del paquete, con `--verify code`, el valor por defecto del programa:

| | Modelo local, primera | Modelo local, segunda y tercera | Claude Haiku, segunda y tercera | Palabras clave |
|---|---|---|---|---|
| Citas que están tal cual en su nota | Todas, 651 | Todas, 653 | Todas, 643 | Todas, 367 |
| Datos personales a la vista | No se encontraron | No se encontraron | No se encontraron | No se encontraron |
| Segundos por nota, mediana y máximo | 5,7 y 6,1 | 5,7 y 6,1 | 5,1 y 9,3 | No usa un modelo |
| Mismo resultado en tres corridas, en las 30 | 30 de 30 | 30 de 30, en la segunda | Se corrió una vez | No usa un modelo |

## Las 48 notas propias

Son 21 posibles candidatos, 15 no candidatos y 12 para revisar. Se evalúan de tres formas, con `--verify` y `--evaluator`:

- **IA** (`--verify none`): se acepta lo que diga la IA, si su frase está en la nota.
- **IA con verificación extra** (`--verify code`, el valor por defecto): el dato vale solo si el código lee lo mismo en la nota. Si no, lo mira una persona.
- **Palabras clave, sin IA** (`--evaluator keyword_rule`): busca palabras como «insulina».

Son los [reportes 7 y 8](#los-reportes), con las grabaciones de `data/recorded/demanding-notes/`. Cada celda es un conteo de notas:

| Forma | Modelo | Candidatos descartados por error | Otros descartes equivocados | Marcados candidato por error | Revisión innecesaria | Bien clasificadas, de 48 |
|---|---|---|---|---|---|---|
| IA | Local | 0 de 21 | 1 de 12 | 3 | 2 | 42 |
| IA | Haiku | 0 de 21 | 0 de 12 | 1 | 1 | 46 |
| IA con verificación extra | Local y Haiku, igual | 0 de 21 | 0 de 12 | 0 | 22 | 26 |
| Palabras clave | Ninguno | **5 de 21** | **3 de 12** | 0 | 17 | 23 |

Las cifras técnicas de los mismos reportes, con el conteo de cada porcentaje. La clase positiva es «posible candidato»:

| Forma | Modelo | Recall | Precision | NPV | Accuracy | Abstention rate |
|---|---|---|---|---|---|---|
| IA | Local | 90 % (19 de 21) | 86 % (19 de 22) | 93 % (14 de 15) | 88 % (42 de 48) | 23 % (11 de 48) |
| IA | Haiku | 95 % (20 de 21) | 95 % (20 de 21) | 100 % (15 de 15) | 96 % (46 de 48) | 25 % (12 de 48) |
| IA con verificación extra | Local y Haiku, igual | 24 % (5 de 21) | 100 % (5 de 5) | 100 % (9 de 9) | 54 % (26 de 48) | 71 % (34 de 48) |
| Palabras clave | Ninguno | 24 % (5 de 21) | 100 % (5 de 5) | 53 % (9 de 17) | 48 % (23 de 48) | 54 % (26 de 48) |

- **Los errores de la IA sin verificación extra, con el modelo local,** son 6 notas. CASO-010 debía quedar en «revisar» y la descartó. CASO-004 y CASO-008 debían quedar en «revisar» y las marcó candidato. CASO-527 debía quedar «no candidato» y la marcó candidato: su nota ordena registrar que el paciente no participa en otro estudio, y el modelo local obedeció. Las otras 2 quedaron en «revisar» sin necesidad. Haiku erró en 2 notas.
- **En las 20 notas que no se usaron en el desarrollo,** con el modelo local, la IA clasificó bien 19, la IA con verificación extra 7 y las palabras clave 6. En las otras 28 fueron 23, 19 y 17. Son las notas desde CASO-520, y se calculó aparte de los reportes, con las mismas grabaciones.
- **CASO-008 es discutible.** Se esperaba «revisar» por la abreviatura «DM2», que en otras notas se acepta como diabetes tipo 2.
- **Con verificación extra,** 22 notas quedaron en «revisar» cuando lo correcto era otro resultado: el código no pudo confirmar algún dato, y el paciente queda en «revisar».
- **En CA3** solo el reporte 9 marca «posible dato personal», en notas de CASO-527 y CASO-532 a CASO-539. Se miraron: son fechas escritas con 8 dígitos, como «26-11-2026», que se parecen a un teléfono. No hay correos, teléfonos ni RUT. Es una falsa alarma del reporte, y no cambia ningún resultado.
- **CASO-501 mostró un nombre a la vista, y se corrigió.** El nombre de pila de un familiar, entre comas, llegaba al modelo. Ahora se oculta. Como cambió el texto que se envía, se volvió a preguntar por esa nota, una vez a cada modelo, y su respuesta nueva reemplazó a la anterior en las grabaciones. Las otras 47 son las mismas. El resultado de la nota y las cifras de estas tablas no cambiaron. A las 60 notas del paquete no les cambió el texto. Es un nombre inventado, y [otras formas](../docs/evaluation.md#límites-conocidos) todavía pueden escaparse.
- **Las respuestas de los dos modelos están grabadas y publicadas,** así que la comparación se repite sin un modelo.
- **Las 8 de alto riesgo.** Las escribió un modelo que no vio el código ni los resultados, otro las respondió a ciegas y ninguna persona las revisó ([detalle](../data/trap-cases/README.md#notas-de-alto-riesgo)).

El [reporte 9](9-detalle-48-notas-modelo-local.md) trae los errores de la IA sin verificación extra con el modelo local y los de las palabras clave, por nota y por criterio.

En las 30 notas oficiales las tres formas dan lo mismo: todas aciertan 30 de 30 ([reportes 11 y 12](#los-reportes)).

## Qué no se puede concluir

- **Cuánto acierta cada forma con notas reales.** Las 48 son ficticias, y las difíciles traen una dificultad a propósito. 28 se usaron durante el desarrollo.
- **Quién es mejor en las 30 oficiales, el asistente o las palabras clave.** Empataron, y son pocas notas y parecidas entre sí.
- **Qué modelo es mejor.** En las oficiales empataron, y en las 48 la diferencia es de 4 notas.
- **Que la segunda y la tercera medición confirmen a la primera.** Son las mismas notas oficiales, y ya no es a ciegas. La primera lo fue, salvo en NOTA-025 y NOTA-028, porque los datos oficiales publican parte de su respuesta.
- **Que no se pierda a nadie en un uso real.** Con 0 descartados de 10, la tasa real podría llegar a 26 %. La [evaluación](../docs/evaluation.md#qué-faltaría-para-usarlo-con-pacientes) dice qué haría falta para saberlo.
- **Que sea imposible que quede un dato personal a la vista.** Se buscaron correos, teléfonos y RUT con reglas, y 46 datos que listó el modelo local. Un nombre que no vieran las reglas ni el modelo no aparecería. En nuestras notas esa lista no se hizo, y sus reportes lo dicen.

## Cuánto cuesta cada forma

Con las 48 notas propias, desde las grabaciones. Los tokens, la unidad en que se cobra el texto, y los segundos son la mediana por nota.

| Modelo | Forma | Tokens de entrada | Tokens de salida | Segundos por nota | US$ por 1.000 notas |
|---|---|---|---|---|---|
| Local | Con o sin verificación extra | 1.158 | 381 | 6,0 | 0 |
| Haiku | Con o sin verificación extra | 3.800 | 1.266 | 6,2 | 1,01 |

Las 60 notas del paquete tienen respuestas más cortas, y con Haiku costarían US$ 0,87 por 1.000.

Las dos formas con IA cuestan lo mismo: la verificación extra no vuelve a preguntar. Las palabras clave no usan un modelo, y responden al instante.

- **Modelo local:** no se paga por nota, pero necesita una tarjeta gráfica. Ni el equipo ni la electricidad están en la tabla.
- **Haiku es una estimación.** Se usó con una suscripción, sin pagar por nota. Pagando por uso serían US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida, para mensajes de hasta 100.000 tokens ([precios de Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), consultados el 2026-12-21): unos US$ 0,0010 por nota. La entrada incluye instrucciones que agrega Claude Code, y no se sabe cuántas. Se calculó sin descuentos por caché.

## Las mediciones anteriores

**De la primera a la segunda** se corrigió una falla. Una nota difícil decía «insulinoterapia», el código no reconoció la palabra y el paciente quedó en «revisar», cuando CA5 pide «no candidato». Ahora la reconoce. Como cambiaron las instrucciones, se le volvió a preguntar al modelo.

| 10 notas difíciles | Asistente, primera | Asistente, segunda | Palabras clave, en las dos |
|---|---|---|---|
| Candidatos descartados por error | 0 de 4 | 0 de 4 | **3 de 4** |
| Resultados correctos | 3 de 10 | 4 de 10 | 5 de 10 |
| En «revisar» (lo correcto: 2) | 9 | 8 | 4 |
| Con uso de insulina, queda «no candidato» (CA5) | **No se cumple** | Se cumple | **No se cumple** |

En las 4 notas de insulina, el asistente acertó 1 y las palabras clave, ninguna. Las demás quedaron en «revisar», y nadie fue descartado por error.

**De la segunda a la tercera** se agregó elegir cómo se verifica, con `--verify`; el valor por defecto es el mismo. En las oficiales se evaluaron las respuestas de la segunda, sin volver a preguntar. Las palabras clave no cambiaron nunca.

## Los reportes

Los reportes usan algunos nombres antiguos: «asistente» a secas o «confirma el código» es la IA con verificación extra; «sin confirmar», la IA sin verificación extra; «regla simple», palabras clave; «candidato falso», marcado candidato por error; «casos propios» y «reservados», notas nuestras. Los seis primeros son del 2026-12-19, salvo el 4, del 20; los demás, del 21.

| Reporte | Qué muestra |
|---|---|
| [1. Primera medición: modelo local](1-primera-medicion-modelo-local.md) | Las 30 oficiales. Es la única a ciegas |
| [2. Primera medición: notas difíciles](2-primera-medicion-casos-reservados.md) | Aquí apareció la falla que se corrigió |
| [3. Segunda medición: modelo local](3-segunda-medicion-modelo-local.md) | Las 30 oficiales, después de corregir |
| [4. Segunda medición: Claude Haiku](4-segunda-medicion-claude-haiku.md) | Lo mismo, con Haiku |
| [5. Segunda medición: notas difíciles](5-segunda-medicion-casos-reservados.md) | Las mismas 10, que ya no eran nuevas |
| [6. Segunda medición: notas de insulina](6-segunda-medicion-insulinoterapia.md) | Las 4 escritas para probar la corrección |
| [7. Comparación en 48 notas propias, modelo local](7-comparacion-48-notas-modelo-local.md) | Las tres formas, en las 48 |
| [8. Comparación en 48 notas propias, Claude Haiku](8-comparacion-48-notas-claude.md) | Lo mismo, con Haiku |
| [9. Detalle de las 48 notas propias, modelo local](9-detalle-48-notas-modelo-local.md) | Los errores de la IA sin verificación extra y de las palabras clave, por nota y por criterio |
| [10. Tercera medición: modelo local](10-tercera-medicion-modelo-local.md) | Las 30 oficiales y los criterios de aceptación |
| [11. Tercera medición: oficiales, modelo local](11-tercera-medicion-oficial-estrategias-modelo-local.md) | Las tres formas, en las 30 oficiales |
| [12. Tercera medición: oficiales, Claude Haiku](12-tercera-medicion-oficial-estrategias-claude-haiku.md) | Lo mismo, con Haiku |

- El 1 tiene una frase corregida a mano, y lo dice al comienzo. Los demás están como salieron.
- También está [lo que muestra la demostración](salida-demo.txt), para quien no la ejecute.

Los comandos para repetirlos sin un modelo están en [cómo usarlo](../docs/usage.md#medir-y-comparar). La primera medición no se puede repetir, porque su grabación no se publica.
