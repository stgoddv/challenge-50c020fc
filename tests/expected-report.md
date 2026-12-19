# Medición: 10 notas sin etiqueta oficial

Compara lo que respondió el sistema con la respuesta esperada de cada nota. Posibles candidatos: 3. No candidatos: 5. Por revisar: 2.

> Las respuestas esperadas son nuestras, y con estas notas se construyó el sistema. Sirve para encontrar errores, no para decir cuánto acierta.

La regla simple busca palabras clave en la nota, sin un modelo de lenguaje. Es la base contra la que se compara.

| Corrida | Quién respondió | Fecha | Versión del código | Notas |
| --- | --- | --- | --- | --- |
| 7 | Regla simple | 2026-12-20 15:02 UTC | 3f9a | 10, de `data/notas.csv` |
| 8 | Regla simple | 2026-12-20 15:02 UTC | 3f9a | 10, de `data/notas.csv` |

## Resultado

|  | Debe ser | Corrida 7, regla simple | Corrida 8, regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 (requisito) | **1 de 3, fuera del límite**; entre 6 % y 79 % | **1 de 3, fuera del límite**; entre 6 % y 79 % |
| **Resultados correctos** | 27 o más (meta propia) | **4 de 10, fuera del límite**; entre 17 % y 69 % | **5 de 10, fuera del límite**; entre 24 % y 76 % |
| Correctas por completo, con los 7 criterios | — | 3 de 10; entre 11 % y 60 % | 4 de 10; entre 17 % y 69 % |
| «Revisar» descartados por error | 0 (meta propia) | **1 de 2, fuera del límite**; entre 9 % y 91 % | **1 de 2, fuera del límite**; entre 9 % y 91 % |
| Candidatos detectados | 9 o más (meta propia) | **1 de 3, fuera del límite**; entre 6 % y 79 % | **1 de 3, fuera del límite**; entre 6 % y 79 % |
| Marcados «posible candidato» que sí lo eran | — | 1 de 2 | 1 de 2 |
| Enviadas a «revisar» | Lo correcto: 2 | 3 | 3 |

Los porcentajes son el margen por medir pocas notas: entre qué valores podría estar la cifra real, si las demás notas se parecieran a estas (intervalo de Wilson del 95 % o, sin ninguna falla, el límite exacto).

Solo acierta la corrida 7: NOTA-101. Solo acierta la corrida 8: NOTA-102, NOTA-108.

## Condiciones obligatorias

CA es un criterio de aceptación de los requisitos. Si uno no se cumple, el sistema no se acepta.

| Condición | Corrida 7, regla simple | Corrida 8, regla simple |
| --- | --- | --- |
| CA1. Ningún candidato queda como «no candidato» | **No se cumple: NOTA-103** | **No se cumple: NOTA-103** |
| CA2. Toda cita está tal cual en su nota | Se cumple, en 59 citas | Se cumple, en 66 citas |
| CA3. Ningún dato personal a la vista | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 9 notas, y falta que una persona busque nombres | Pendiente: no se ven correos, teléfonos ni RUT en las citas de 10 notas, y falta que una persona busque nombres |
| CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar» | Se cumple, en 1 nota | Se cumple, en 1 nota |
| CA5. Con uso de insulina, queda «no candidato» | **No se cumple: NOTA-109** | **No se cumple: NOTA-109** |

## Esperado y obtenido

Cada fila es lo que se esperaba, y cada columna, lo que respondió el sistema.

Corrida 7, regla simple:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 1 | 1 | 1 | 0 |
| No candidato | 1 | 2 | 1 | 1 |
| Revisar | 0 | 1 | 1 | 0 |

Corrida 8, regla simple:

| Se esperaba | Posible candidato | No candidato | Revisar | No procesada |
| --- | --- | --- | --- | --- |
| Posible candidato | 1 | 1 | 1 | 0 |
| No candidato | 1 | 3 | 1 | 0 |
| Revisar | 0 | 1 | 1 | 0 |

## Aciertos por criterio

Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente queda excluido.

Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. Mal leído: la nota trae el dato y dio otro.

| Criterio | Corrida 7, regla simple | Corrida 8, regla simple | Se esperaba «cumple» | Se esperaba «no cumple» | Se esperaba «sin información» | Se esperaba «no aplica» |
| --- | --- | --- | --- | --- | --- | --- |
| Edad | 9 de 10: 1 no procesado | 10 de 10 | 8 | 2 | 0 | 0 |
| Diagnóstico | 8 de 10: 1 omitido, 1 no procesado | 9 de 10: 1 omitido | 10 | 0 | 0 | 0 |
| HbA1c | 8 de 10: 1 omitido, 1 no procesado | 9 de 10: 1 omitido | 9 | 0 | 1 | 0 |
| Embarazo (exclusión) | 9 de 10: 1 no procesado | 10 de 10 | 0 | 10 | 0 | 0 |
| Función renal (exclusión) | 8 de 10: 1 mal leído, 1 no procesado | 9 de 10: 1 mal leído | 1 | 9 | 0 | 0 |
| Insulina (exclusión) | 6 de 10: 1 inventado, 1 omitido, 1 mal leído, 1 no procesado | 7 de 10: 1 inventado, 1 omitido, 1 mal leído | 2 | 7 | 1 | 0 |
| Otro estudio (exclusión) | 9 de 10: 1 no procesado | 10 de 10 | 0 | 10 | 0 | 0 |
| **Errores de los 7** | 1 inventado, 3 omitidos, 2 mal leídos, 7 no procesados | 1 inventado, 3 omitidos, 2 mal leídos | 30 | 38 | 2 | 0 |

## Errores de la corrida 7, del más grave al menos grave

### 1. NOTA-103: se esperaba «posible candidato» y quedó «no candidato»

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| Insulina (exclusión) | no cumple | cumple | «Dato insulin de NOTA-103.» |

### 2. NOTA-106: se esperaba «revisar» y quedó «no candidato»

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| Insulina (exclusión) | sin información | cumple | «Dato insulin de NOTA-106.» |

### 3. NOTA-102: se esperaba «posible candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| HbA1c | cumple | sin información | No está en la nota |

### 4. NOTA-105: se esperaba «no candidato» y quedó «posible candidato»

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| Función renal (exclusión) | cumple | no cumple | «Dato renal de NOTA-105.» |

### 5. NOTA-109: se esperaba «no candidato» y quedó «revisar»

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| Insulina (exclusión) | cumple | sin información | No está en la nota |

### 6. NOTA-108: se esperaba «no candidato» y no se procesó

Motivo: posible dato personal.

### 7. NOTA-110: el resultado es correcto, «no candidato», pero no todos los criterios

| Criterio | Se esperaba | Quedó | Cita o motivo |
| --- | --- | --- | --- |
| Diagnóstico | cumple | sin información | No está en la nota |
