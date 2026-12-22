# Comparación: 12 casos propios

> Son notas difíciles que escribimos nosotros, con su respuesta. Sirven para encontrar errores, no para decir cuánto acierta el sistema.

|  | Corrida 1: Asistente, gemma4:e4b, sin confirmar | Corrida 2: Asistente, gemma4:e4b, confirma el código | Corrida 3: Regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 de 5 | 0 de 5 | **2 de 5, fuera del límite** |
| Otros descartes equivocados | 0 de 3 | 0 de 3 | **1 de 3, fuera del límite** |
| **Resultados correctos** | **11 de 12** | **5 de 12** | **4 de 12** |
| Candidatos falsos | 1 | 0 | 0 |
| Enviadas a «revisar» | 3; lo correcto: 3 | 10; lo correcto: 3 | 7; lo correcto: 3 |
| No procesadas | 0 | 0 | 0 |
| Criterios correctos, de 7 por nota | 81 de 84 | 37 de 84 | 55 de 84 |
| Segundos por nota (mediana / máximo) | 5,9 / 20,8 | 5,9 / 20,8 | Sin modelo |
| ¿El texto sale del equipo? | No | No | No |

Los segundos son de todas las notas enviadas al modelo, y suman los reintentos.

## Qué se gana y qué se paga

**Sin confirmar.** Se usa lo que dijo el modelo si su cita está en la nota. Puede responder más criterios. A cambio, un error suyo llega al resultado, y puede descartar a un candidato.

**Confirma el código.** Un dato se usa solo si el código lee lo mismo. Para que pase un error, tienen que equivocarse los dos. A cambio, una frase clara que el código no conoce puede quedar en «revisar».

**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una frase que no conoce puede equivocarse en vez de dudar.
