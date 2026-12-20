# Medición: 30 notas con respuesta oficial

> **Corregido a mano.** En CA3, este reporte decía que los datos personales los listó «una persona». No es cierto: los listó el modelo local, gemma4:e4b. Se corrigió solo esa frase, en las dos columnas.

Compara lo que respondió el sistema con la respuesta esperada de cada nota. Posibles candidatos: 10. No candidatos: 14. Por revisar: 6.

> Estas respuestas no se usaron para construir el sistema. La primera medición es a ciegas, salvo en NOTA-025 y NOTA-028: `ejemplos_aceptacion.json`, que viene con las notas, publica parte de su respuesta. Si después se corrige algo, las siguientes ya no lo son.

La regla simple busca palabras clave en la nota, sin un modelo de lenguaje. Es la base contra la que se compara.

| Corrida | Quién respondió | Fecha | Versión del código | Notas |
| --- | --- | --- | --- | --- |
| 3 | Asistente, gemma4:e4b | 2026-12-19 22:19 UTC | 30e7410f0a6d | 60, 30 con respuesta esperada, de `data/official/notas_clinicas.csv` |
| 4 | Regla simple | 2026-12-19 22:19 UTC | 30e7410f0a6d | 60, 30 con respuesta esperada, de `data/official/notas_clinicas.csv` |

## Resultado

|  | Debe ser | Corrida 3, asistente | Corrida 4, regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 (requisito) | 0 de 10; hasta 26 % | 0 de 10; hasta 26 % |
| **Resultados correctos** | 27 o más (meta propia) | **30 de 30**; al menos 90 % | **30 de 30**; al menos 90 % |
| Correctas por completo, con los 7 criterios | — | 30 de 30; al menos 90 % | 30 de 30; al menos 90 % |
| «Revisar» descartados por error | 0 (meta propia) | 0 de 6; hasta 40 % | 0 de 6; hasta 40 % |
| Candidatos detectados | 9 o más (meta propia) | 10 de 10; al menos 74 % | 10 de 10; al menos 74 % |
| Marcados «posible candidato» que sí lo eran | — | 10 de 10 | 10 de 10 |
| Enviadas a «revisar» | Lo correcto: 6 de 30 | 6 | 6 |
| Tiempo por nota, en segundos, de las 60 enviadas al modelo (mediana / 95 % de las notas, hasta / máximo) | — | 5,7 / 6,0 / 6,1 | Sin modelo |

Los resultados son solo de las 30 notas con respuesta oficial.

Margen del 95 %, por medir pocas notas.

Solo acierta la corrida 3: ninguna nota. Solo acierta la corrida 4: ninguna nota.

Mismo resultado en las corridas 3, 5 y 6: 30 de 30 notas con respuesta oficial.

## Condiciones obligatorias

CA es un criterio de aceptación de los requisitos. Si uno no se cumple, el sistema no se acepta.

CA1, CA4 y CA5 se comprueban en las 30 notas con respuesta oficial. CA2, CA3 y CA6 no la necesitan, y se comprueban en todas las procesadas: 60 en la corrida 3 y 60 en la corrida 4. CA3, además, en todo lo enviado al modelo, y CA6, solo en el asistente.

| Condición | Corrida 3, asistente | Corrida 4, regla simple |
| --- | --- | --- |
| CA1. Ningún candidato queda como «no candidato» | Se cumple, en 10 notas | Se cumple, en 10 notas |
| CA2. Toda cita está tal cual en su nota | Se cumple, en 651 citas | Se cumple, en 367 citas |
| CA3. Ningún dato personal a la vista | Se cumple: no se ven correos, teléfonos ni RUT en las citas de 60 notas, en sus avisos, en lo enviado al modelo ni en sus respuestas. Tampoco lo que listó el modelo local: 46 datos, de 10 notas | Se cumple: no se ven correos, teléfonos ni RUT en las citas de 60 notas. Tampoco lo que listó el modelo local: 46 datos, de 10 notas |
| CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar» | Se cumple, en 1 nota | Se cumple, en 1 nota |
| CA5. Con uso de insulina, queda «no candidato» | Se cumple, en 2 notas | Se cumple, en 2 notas |
| CA6. Cada posible candidato y cada «revisar» tiene un aviso de 60 palabras o menos, que dice qué se cumple y qué falta, y nadie más tiene uno. Sus datos personales se miran en CA3 | Se cumple, en 60 notas | Sin casos |

## Esperado y obtenido

Cada fila es lo que se esperaba, y cada columna, lo que respondió el sistema.

Corrida 3, asistente:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 10 | 0 | 0 | 0 |
| No candidato | 0 | 14 | 0 | 0 |
| Revisar | 0 | 0 | 6 | 0 |

Corrida 4, regla simple:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 10 | 0 | 0 | 0 |
| No candidato | 0 | 14 | 0 | 0 |
| Revisar | 0 | 0 | 6 | 0 |

## Aciertos por criterio

Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente queda excluido.

Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. Mal leído: la nota trae el dato y dio otro.

| Criterio | Corrida 3, asistente | Corrida 4, regla simple | Se esperaba «cumple» | Se esperaba «no cumple» | Se esperaba «sin información» | Se esperaba «no aplica» |
| --- | --- | --- | --- | --- | --- | --- |
| Edad | 30 de 30 | 30 de 30 | 27 | 3 | 0 | 0 |
| Diagnóstico | 30 de 30 | 30 de 30 | 26 | 3 | 1 | 0 |
| HbA1c | 30 de 30 | 30 de 30 | 27 | 2 | 1 | 0 |
| Embarazo (exclusión) | 30 de 30 | 30 de 30 | 1 | 6 | 1 | 22 |
| Función renal (exclusión) | 30 de 30 | 30 de 30 | 2 | 27 | 1 | 0 |
| Uso de insulina (exclusión) | 30 de 30 | 30 de 30 | 2 | 27 | 1 | 0 |
| Participación en otro estudio (exclusión) | 30 de 30 | 30 de 30 | 2 | 27 | 1 | 0 |
| **Total de errores** | Ninguno | Ninguno |  |  |  |  |

## El modelo, en las 60 notas enviadas

- Tokens por nota (mediana): 1.114 de entrada y 370 de salida. Tiempo total: 342 s.
- La verificación no rechazó ningún dato que dejara un criterio sin información.

## Errores de la corrida 3

No hay errores.
