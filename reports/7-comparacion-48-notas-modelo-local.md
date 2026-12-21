# Comparación: 48 casos propios

> Son notas difíciles que escribimos nosotros, con su respuesta. Sirven para encontrar errores, no para decir cuánto acierta el sistema.

|  | Corrida 1: Asistente, gemma4:e4b, sin verificación extra | Corrida 2: Asistente, gemma4:e4b, con verificación extra | Corrida 3: Regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 de 21 | 0 de 21 | **5 de 21, fuera del límite** |
| Otros descartes equivocados | **1 de 12, fuera del límite** | 0 de 12 | **3 de 12, fuera del límite** |
| **Resultados correctos** | **42 de 48** | **26 de 48** | **23 de 48** |
| Candidatos falsos | 3 | 0 | 0 |
| Enviadas a «revisar» | 11; lo correcto: 12 | 34; lo correcto: 12 | 26; lo correcto: 12 |
| Revisión innecesaria | 2 | 22 | 17 |
| No procesadas | 0 | 0 | 0 |
| Criterios correctos, de 7 por nota | 326 de 336 | 219 de 336 | 263 de 336 |
| Segundos por nota (mediana / máximo) | 6,0 / 20,8 | 6,0 / 20,8 | Sin modelo |
| ¿El texto sale del equipo? | No | No | No |
| Recall | 90 % (19 de 21) | 24 % (5 de 21) | 24 % (5 de 21) |
| Precision | 86 % (19 de 22) | 100 % (5 de 5) | 100 % (5 de 5) |
| NPV | 93 % (14 de 15) | 100 % (9 de 9) | 53 % (9 de 17) |
| Accuracy | 88 % (42 de 48) | 54 % (26 de 48) | 48 % (23 de 48) |
| Abstention rate | 23 % (11 de 48) | 71 % (34 de 48) | 54 % (26 de 48) |

Los segundos son de todas las notas enviadas al modelo, y suman los reintentos.

## Qué se gana y qué se paga

**Sin verificación extra.** Se usa lo que dijo el modelo si su cita está en la nota. Puede responder más criterios. A cambio, un error suyo llega al resultado, y puede descartar a un candidato.

**Con verificación extra.** Un dato se usa solo si el código lee lo mismo. Para que pase un error, tienen que equivocarse los dos. A cambio, una frase clara que el código no conoce puede quedar en «revisar».

**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una frase que no conoce puede equivocarse en vez de dudar.
