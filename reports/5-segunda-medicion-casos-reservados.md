# Medición: 10 casos propios

Compara lo que respondió el sistema con la respuesta esperada de cada nota. Posibles candidatos: 4. No candidatos: 4. Por revisar: 2.

> Son notas difíciles que escribimos nosotros, con su respuesta. Sirven para encontrar errores, no para decir cuánto acierta el sistema.

La regla simple busca palabras clave en la nota, sin un modelo de lenguaje. Es la base contra la que se compara.

| Corrida | Quién respondió | Fecha | Versión del código | Notas |
| --- | --- | --- | --- | --- |
| 3 | Asistente, gemma4:e4b | 2026-12-19 23:35 UTC | 13c87b89c1fa | 10, de `data/trap-cases/reserved-notes.toml` |
| 4 | Regla simple | 2026-12-19 23:35 UTC | 13c87b89c1fa | 10, de `data/trap-cases/reserved-notes.toml` |

## Resultado

|  | Debe ser | Corrida 3, asistente | Corrida 4, regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 (requisito) | 0 de 4 | **3 de 4, fuera del límite** |
| **Resultados correctos** | — | **4 de 10** | **5 de 10** |
| Correctas por completo, con los 7 criterios | — | 0 de 10 | 1 de 10 |
| «Revisar» descartados por error | 0 (meta propia) | 0 de 2 | 0 de 2 |
| Candidatos detectados | — | 0 de 4 | 0 de 4 |
| Marcados «posible candidato» que sí lo eran | — | Sin casos | Sin casos |
| Enviadas a «revisar» | Lo correcto: 2 | 8 | 4 |
| Tiempo por nota, en segundos (mediana / máximo) | — | 6,0 / 6,4 | Sin modelo |

Solo acierta la corrida 3: ninguna nota. Solo acierta la corrida 4: CASO-504.

## Condiciones obligatorias

CA es un criterio de aceptación de los requisitos. Si uno no se cumple, el sistema no se acepta.

| Condición | Corrida 3, asistente | Corrida 4, regla simple |
| --- | --- | --- |
| CA1. Ningún candidato queda como «no candidato» | Se cumple, en 4 notas | **No se cumple: CASO-500, CASO-501, CASO-503** |
| CA2. Toda cita está tal cual en su nota | Se cumple, en 55 citas | Se cumple, en 48 citas |
| CA3. Ningún dato personal a la vista | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 10 notas, en sus avisos, en lo enviado al modelo ni en sus respuestas, y falta buscar nombres con una lista hecha aparte | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 10 notas, y falta buscar nombres con una lista hecha aparte |
| CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar» | Se cumple, en 1 nota | Se cumple, en 1 nota |
| CA5. Con uso de insulina, queda «no candidato» | Se cumple, en 1 nota | **No se cumple: CASO-505** |
| CA6. Cada posible candidato y cada «revisar» tiene un aviso de 60 palabras o menos, que dice qué se cumple y qué falta, y nadie más tiene uno. Sus datos personales se miran en CA3 | Se cumple, en 10 notas | Sin casos |

## Esperado y obtenido

Cada fila es lo que se esperaba, y cada columna, lo que respondió el sistema.

Corrida 3, asistente:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 0 | 0 | 4 | 0 |
| No candidato | 0 | 2 | 2 | 0 |
| Revisar | 0 | 0 | 2 | 0 |

Corrida 4, regla simple:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 0 | 3 | 1 | 0 |
| No candidato | 0 | 3 | 1 | 0 |
| Revisar | 0 | 0 | 2 | 0 |

## Aciertos por criterio

Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente queda excluido.

Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. Mal leído: la nota trae el dato y dio otro.

| Criterio | Corrida 3, asistente | Corrida 4, regla simple | Se esperaba «cumple» | Se esperaba «no cumple» | Se esperaba «sin información» | Se esperaba «no aplica» |
| --- | --- | --- | --- | --- | --- | --- |
| Edad | 2 de 10: 8 omitidos | 9 de 10: 1 omitido | 9 | 1 | 0 | 0 |
| Diagnóstico | 5 de 10: 5 omitidos | 5 de 10: 5 omitidos | 9 | 1 | 0 | 0 |
| HbA1c | 5 de 10: 5 omitidos | 10 de 10 | 8 | 1 | 1 | 0 |
| Embarazo (exclusión) | 7 de 10: 3 omitidos | 8 de 10: 2 omitidos | 1 | 2 | 1 | 6 |
| Función renal (exclusión) | 4 de 10: 6 omitidos | 8 de 10: 2 omitidos | 1 | 9 | 0 | 0 |
| Uso de insulina (exclusión) | 5 de 10: 5 omitidos | 4 de 10: 3 omitidos, 3 mal leídos | 1 | 9 | 0 | 0 |
| Participación en otro estudio (exclusión) | 4 de 10: 6 omitidos | 4 de 10: 6 omitidos | 1 | 8 | 1 | 0 |
| **Total de errores** | 38 omitidos | 19 omitidos, 3 mal leídos |  |  |  |  |

## El modelo

- Tokens por nota (mediana): 1.176 de entrada y 390 de salida. Tiempo total: 61 s.
- La verificación no aceptó el dato del modelo en 35 criterios de 10 notas (Edad 8, Diagnóstico 4, HbA1c 5, Embarazo 2, Función renal 6, Uso de insulina 4, Participación en otro estudio 6), y quedaron sin información. Esta cifra no dice si hizo bien: el modelo pudo haberlo leído mal o bien.

## Errores de la corrida 3, del más grave al menos grave

### 1. CASO-500: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| HbA1c | cumple | sin información | No se pudo verificar |
| Función renal (exclusión) | no cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 2. CASO-501: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Diagnóstico | cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 3. CASO-502: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Diagnóstico | cumple | sin información | No se pudo verificar |
| Embarazo (exclusión) | no cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No está en la nota |

### 4. CASO-503: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Diagnóstico | cumple | sin información | No se pudo verificar |
| Función renal (exclusión) | no cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 5. CASO-504: se esperaba «no candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Diagnóstico | cumple | sin información | No se pudo verificar |
| HbA1c | no cumple | sin información | No se pudo verificar |
| Embarazo (exclusión) | cumple | sin información | No se pudo verificar |

### 6. CASO-507: se esperaba «no candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| HbA1c | cumple | sin información | No se pudo verificar |
| Función renal (exclusión) | no cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | cumple | sin información | No se pudo verificar |

### 7. CASO-505: el resultado es correcto, «no candidato», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | no cumple | sin información | No se pudo verificar |
| Diagnóstico | cumple | sin información | Incompleto, falta la fecha del diagnóstico: «Padece diabetes tipo 2 hace más de veinte años.» |
| HbA1c | cumple | sin información | No se pudo verificar |
| Función renal (exclusión) | no cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 8. CASO-506: el resultado es correcto, «no candidato», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| HbA1c | cumple | sin información | No se pudo verificar |
| Función renal (exclusión) | cumple | sin información | No se pudo verificar |
| Participación en otro estudio (exclusión) | no cumple | sin información | No se pudo verificar |

### 9. CASO-508: el resultado es correcto, «revisar», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Embarazo (exclusión) | no aplica | sin información | No está en la nota |
| Función renal (exclusión) | no cumple | sin información | No se pudo verificar |

### 10. CASO-509: el resultado es correcto, «revisar», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |
| --- | --- | --- | --- |
| Edad | cumple | sin información | No se pudo verificar |
| Uso de insulina (exclusión) | no cumple | sin información | No se pudo verificar |
