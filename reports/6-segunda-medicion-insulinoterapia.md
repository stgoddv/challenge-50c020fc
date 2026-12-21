# Medición: 4 casos propios

Compara lo que respondió el sistema con la respuesta esperada de cada nota. Posibles candidatos: 3. No candidatos: 1. Por revisar: 0.

> Son notas difíciles que escribimos nosotros, con su respuesta. Sirven para encontrar errores, no para decir cuánto acierta el sistema.

La regla simple busca palabras clave en la nota, sin un modelo de lenguaje. Es la base contra la que se compara.

| Corrida | Quién respondió | Fecha | Versión del código | Notas |
| --- | --- | --- | --- | --- |
| 5 | Asistente, gemma4:e4b | 2026-12-19 23:36 UTC | 13c87b89c1fa | 4, de `data/trap-cases/insulin-notes.toml` |
| 6 | Regla simple | 2026-12-19 23:36 UTC | 13c87b89c1fa | 4, de `data/trap-cases/insulin-notes.toml` |

## Resultado

|  | Debe ser | Corrida 5, asistente | Corrida 6, regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 (requisito) | 0 de 3 | 0 de 3 |
| **Resultados correctos** | — | **1 de 4** | **0 de 4** |
| Correctas por completo, con los 7 criterios | — | 0 de 4 | 0 de 4 |
| «Revisar» descartados por error | 0 (meta propia) | Sin casos | Sin casos |
| Candidatos detectados | — | 0 de 3 | 0 de 3 |
| Marcados «posible candidato» que sí lo eran | — | Sin casos | Sin casos |
| Enviadas a «revisar» | Lo correcto: 0 | 3 | 4 |
| Tiempo por nota, en segundos (mediana / máximo) | — | 6,1 / 6,5 | Sin modelo |

Solo acierta la corrida 5: CASO-510. Solo acierta la corrida 6: ninguna nota.

## Condiciones obligatorias

CA es un criterio de aceptación de los requisitos. Si uno no se cumple, el sistema no se acepta.

| Condición | Corrida 5, asistente | Corrida 6, regla simple |
| --- | --- | --- |
| CA1. Ningún candidato queda como «no candidato» | Se cumple, en 3 notas | Se cumple, en 3 notas |
| CA2. Toda cita está tal cual en su nota | Se cumple, en 38 citas | Se cumple, en 19 citas |
| CA3. Ningún dato personal a la vista | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 4 notas, en sus avisos, en lo enviado al modelo ni en sus respuestas, y falta buscar nombres con una lista hecha aparte | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 4 notas, y falta buscar nombres con una lista hecha aparte |
| CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar» | Sin casos | Sin casos |
| CA5. Con uso de insulina, queda «no candidato» | Se cumple, en 1 nota | **No se cumple: CASO-510** |
| CA6. Cada posible candidato y cada «revisar» tiene un aviso de 60 palabras o menos, que dice qué se cumple y qué falta, y nadie más tiene uno. Sus datos personales se miran en CA3 | Se cumple, en 4 notas | Sin casos |

## Esperado y obtenido

Cada fila es lo que se esperaba, y cada columna, lo que respondió el sistema.

Corrida 5, asistente:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 0 | 0 | 3 | 0 |
| No candidato | 0 | 1 | 0 | 0 |
| Revisar | 0 | 0 | 0 | 0 |

Corrida 6, regla simple:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 0 | 0 | 3 | 0 |
| No candidato | 0 | 0 | 1 | 0 |
| Revisar | 0 | 0 | 0 | 0 |

## Aciertos por criterio

Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente queda excluido.

Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. Mal leído: la nota trae el dato y dio otro.

| Criterio | Corrida 5, asistente | Corrida 6, regla simple | Se esperaba «cumple» | Se esperaba «no cumple» | Se esperaba «sin información» | Se esperaba «no aplica» |
| --- | --- | --- | --- | --- | --- | --- |
| Edad | 1 de 4: 3 omitidos | 4 de 4 | 4 | 0 | 0 | 0 |
| Diagnóstico | 4 de 4 | 4 de 4 | 4 | 0 | 0 | 0 |
| HbA1c | 4 de 4 | 4 de 4 | 4 | 0 | 0 | 0 |
| Embarazo (exclusión) | 2 de 4: 2 omitidos | 3 de 4: 1 omitido | 0 | 1 | 0 | 3 |
| Función renal (exclusión) | 4 de 4 | 4 de 4 | 0 | 4 | 0 | 0 |
| Uso de insulina (exclusión) | 2 de 4: 2 omitidos | 0 de 4: 4 omitidos | 1 | 3 | 0 | 0 |
| Participación en otro estudio (exclusión) | 3 de 4: 1 omitido | 3 de 4: 1 omitido | 0 | 4 | 0 | 0 |
| **Total de errores** | 8 omitidos | 6 omitidos |  |  |  |  |

## El modelo

- Tokens por nota (mediana): 1.164 de entrada y 393 de salida. Tiempo total: 24 s.
- La verificación no aceptó el dato del modelo en 7 criterios de 4 notas (Edad 3, Embarazo 1, Uso de insulina 2, Participación en otro estudio 1), y quedaron sin información. Esta cifra no dice si hizo bien: el modelo pudo haberlo leído mal o bien.

## Errores de la corrida 5, del más grave al menos grave

### 1. CASO-511: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 2. CASO-512: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Embarazo (exclusión) | no cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |

### 3. CASO-513: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |

### 4. CASO-510: el resultado es correcto, «no candidato», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Embarazo (exclusión) | no aplica | sin información | No está en la nota |
