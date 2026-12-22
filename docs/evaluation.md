# Evaluación

Este documento explica cómo se midió el asistente, qué se puede concluir y qué límites tiene. Las tablas completas están en los [reportes](../reports/README.md).

## Cómo se midió

El paquete de datos trae 60 notas. Las 30 que no tienen respuesta se usaron para desarrollar. Las otras 30, con su respuesta oficial, se reservaron solo para medir: los agentes de IA no las leyeron durante el desarrollo, y el código quedó fijo antes de usarlas.

Antes de medir también se definió qué resultado sería aceptable:

- ningún candidato descartado, que es un requisito;
- al menos 27 de 30 notas bien clasificadas;
- al menos 9 de los 10 candidatos detectados;
- ningún paciente por revisar que quede como «no candidato».

Los últimos tres son un juicio propio, y en un proyecto real los definiría el equipo del estudio.

Como las notas oficiales son parecidas entre sí, se escribieron además [48 notas propias](../data/trap-cases/README.md), más difíciles. Sirven para encontrar errores y comparar estrategias, pero no para estimar cuánto acertaría el sistema con notas reales.

## Resultados

Se hicieron tres mediciones. En todas, el asistente y las palabras clave clasificaron bien las 30 notas oficiales.

La primera fue a ciegas, salvo por dos notas cuya respuesta viene en parte publicada con los datos. Ese día también se corrieron 10 de las notas propias, con frases que el sistema no conocía. El asistente clasificó bien 3 y dejó 9 en «revisar», sin descartar a ningún candidato. Una de ellas no cumplió CA5, el criterio que pide excluir a quien usa insulina: decía «insulinoterapia», el código no reconoció la palabra, y el paciente quedó en «revisar» cuando debía ser «no candidato». Se corrigió y se hizo la segunda medición, que ya no es a ciegas. La tercera comparó las tres estrategias.

En las 48 notas propias, con el modelo local:

| Estrategia | Descartadas por error | Marcadas candidato por error | Revisión innecesaria | Bien clasificadas | En las 28 de desarrollo | En las 20 nuevas |
|---|---|---|---|---|---|---|
| IA | 1 | 3 | 2 | 42 de 48 | 23 | 19 |
| IA con verificación extra | 0 | 0 | 22 | 26 de 48 | 19 | 7 |
| Palabras clave | 8 (5 eran candidatos) | 0 | 17 | 23 de 48 | 17 | 6 |

De las 22 revisiones innecesarias de la verificación extra, 16 eran candidatos. Es decir, confirmó 5 de los 21, y la IA sola, 19. En las 20 notas nuevas, que tienen 9 candidatos, la verificación extra no confirmó a ninguno y la IA sola, a todos.

Por eso hoy partiríamos por la IA sola, que además deja menos notas en «revisar»: 11 de 48, contra 34. La verificación extra sigue siendo la opción por defecto porque se eligió antes de medir. Con tan pocas notas, y ficticias, la elección final habría que confirmarla con la clínica y con notas reales.

Con Claude Haiku, la IA sin verificación extra clasificó bien 46, y con ella, las mismas 26. En las 20 nuevas acertó 20 y 7.

Hay una respuesta esperada que es discutible. En CASO-008 la nota dice «DM2», y se esperaba «revisar» porque el código no reconoce esa abreviatura. En otras notas la misma abreviatura se acepta como diabetes tipo 2. Con ese criterio, la IA tendría 43 aciertos y 2 pacientes marcados por error, y la verificación extra, 25 aciertos. La respuesta no se cambió porque las mediciones ya estaban publicadas.

La mayor parte de las revisiones innecesarias se debe al código y no al modelo. Los modelos leen bien casi todos los criterios, pero la verificación no reconoce frases corrientes como «mujer de 52 años», porque espera la palabra «paciente». Se podrían agregar más palabras, pero siempre faltaría alguna, y cada una abre otra posibilidad de error.

## Criterios de aceptación

| Criterio | Resultado |
|---|---|
| CA1. Ningún candidato descartado | Se cumple: 0 de 10 |
| CA2. Citas literales | Se cumple en las 60 notas |
| CA3. Sin datos personales a la vista | Se cumple: se buscaron 46 datos y no apareció ninguno |
| CA4. Sin HbA1c, el paciente queda en «revisar» | Se cumple, en 1 nota oficial |
| CA5. El uso de insulina excluye | Se cumple en las 2 notas oficiales con ese caso. En las propias hay algunas que quedan en «revisar» |
| CA6. Avisos de 60 palabras o menos | Se cumple, también en las 64.512 combinaciones probadas |
| CA7. Métricas y 3 errores en el README | Está en el [README](../README.md#5-resultados) |

## Qué no se puede concluir

- **Cuánto acertaría con notas reales.** Son pocas notas y ficticias. Con 30 aciertos de 30, la tasa real podría ser de 90 %. Con 0 candidatos descartados de 10, la pérdida real podría llegar a 26 %.
- **Que la IA sea mejor que las palabras clave en las notas oficiales.** Empataron.
- **Que las 48 notas propias sean una prueba a ciegas.** 28 se usaron durante el desarrollo.

También hay dos puntos donde faltó revisión humana. Las respuestas esperadas de las notas propias las escribieron y revisaron modelos de IA, y ninguna persona las confirmó. De las 30 notas de desarrollo, una persona sin formación clínica leyó 10. Y la lista de 46 datos personales que se buscaron para CA3 la hizo el modelo local, así que un nombre que tampoco él reconociera no se habría detectado.

## Límites conocidos

**Hay frases que pueden descartar a un paciente por error.** Con la verificación extra, ocurre si el modelo y el código se equivocan de la misma forma. Los casos conocidos son el dato de un familiar («su madre usa insulina»), una negación poco común («Insulina: no»), un examen antiguo o una meta que se lee como el valor actual («HbA1c 7,0 % como meta»), un rango («HbA1c 7,2 - 7,8 %») y un riesgo que se lee como diagnóstico («riesgo de insuficiencia renal grave»). También puede pasar si al ocultar un nombre se tapa de quién se habla: «Amiga Rosa Soto usa insulina» queda como «[NOMBRE] usa insulina».

**Otras pueden marcar como candidato a quien no lo es.** Por ejemplo, si la nota nombra una marca de insulina, como «Lantus», y el modelo no la reconoce. También si un dato clínico viene después de «Datos de contacto:», porque ese bloque se oculta completo, o si un límite se lee como resultado («VFG 30 mL/min o menos» se lee como 30, que no excluye).

**Una nota puede contener instrucciones para el modelo.** En una de las notas propias (CASO-527) el modelo local siguió una orden escrita en el texto y registró que el paciente no participaba en otro estudio. La verificación extra tampoco la detecta: la nota quedó en «revisar» solo porque no se pudieron confirmar la edad y el diagnóstico. No se probó una orden que busque descartar a alguien, pero es posible que funcione.

**La verificación extra envía a «revisar» muchas notas claras.** Ocurre con abreviaturas («DM2»), plazos relativos («hace 5 años») y otras formas que el código no lee. También ocurre cuando la nota repite un antecedente desactualizado. En CASO-533 los antecedentes dicen «no usa insulina» y más abajo se indica que se inició insulina. El código ve una contradicción, y el paciente queda en «revisar» y no como «no candidato», que es lo que pide CA5.

**Algunos nombres pueden no ocultarse.** Son los poco comunes o los que también son una palabra, cuando van sueltos y sin una etiqueta como «Sra.», entre comas en ciertas posiciones, o en minúsculas: «vino con Rosa», «dr quilodran», «la paciente, Jacinta, refiere dolor». Un nombre así llegaría al modelo y podría quedar guardado en una cita. Las direcciones no se ocultan.

**Un descarte equivocado puede pasar inadvertido.** Los descartados no generan un aviso. El médico ve cuántos fueron y sus códigos, y puede abrir su detalle si alguno le llama la atención.

**La medición no detecta si se editó una grabación.** Si alguien le quitara un dato personal después de una corrida, la condición de privacidad podría aparecer como cumplida. Por eso una grabación usada no se debe modificar.

**No hay control de acceso ni cifrado.** Cualquiera que use el programa puede ver todos los resultados.

## Qué faltaría para usarlo con pacientes

1. Medir con notas reales, de varios médicos y centros, etiquetadas por dos personas con formación clínica. Para afirmar que se pierde menos del 5 % de los candidatos harían falta unos 124 candidatos confirmados, y que se perdieran como máximo 2.
2. Control de acceso, cifrado, un plazo de borrado y un registro de quién vio cada resultado.
3. Conectar la ficha clínica, lo que implica manejar varias notas por paciente y notas que se corrigen.
4. Usar un modelo propio, o un proveedor con condiciones acordadas sobre los datos, y ocultar también direcciones y otros identificadores.
