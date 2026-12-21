# Comparación: 12 casos propios

> Son notas difíciles que escribimos nosotros, con su respuesta. Sirven para encontrar errores, no para decir cuánto acierta el sistema.

|  | Corrida 10: Asistente, claude-haiku-5-5, sin confirmar | Corrida 11: Asistente, claude-haiku-5-5, confirma el código | Corrida 9: Asistente, claude-haiku-5-5, segunda ronda | Corrida 4: Regla simple |
| --- | --- | --- | --- | --- |
| Candidatos descartados por error | 0 de 5 | 0 de 5 | 0 de 5 | **2 de 5, fuera del límite** |
| Otros descartes equivocados | 0 de 3 | 0 de 3 | 0 de 3 | **1 de 3, fuera del límite** |
| **Resultados correctos** | **12 de 12** | **5 de 12** | **6 de 12** | **4 de 12** |
| Candidatos falsos | 0 | 0 | 0 | 0 |
| Enviadas a «revisar» | 3; lo correcto: 3 | 10; lo correcto: 3 | 9; lo correcto: 3 | 7; lo correcto: 3 |
| No procesadas | 0 | 0 | 0 | 0 |
| Criterios correctos, de 7 por nota | 82 de 84 | 37 de 84 | 70 de 84 | 55 de 84 |
| Preguntas al modelo por nota | 1,00 | 1,00 | 3,67 | Sin modelo |
| Segundos por nota (mediana / máximo) | 6,4 / 10,1 | 6,4 / 10,1 | 13,6 / 17,4 | Sin modelo |
| ¿El texto sale del equipo? | Sí | Sí | Sí | No |

Las preguntas y los segundos son de todas las notas enviadas al modelo. Los segundos suman los reintentos, y las preguntas no los cuentan.

## Qué se gana y qué se paga

**Sin confirmar.** Se usa lo que dijo el modelo si su cita está en la nota. Puede responder más criterios. A cambio, un error suyo llega al resultado, y puede descartar a un candidato: por eso no crea avisos.

**Confirma el código.** Un dato se usa solo si el código lee lo mismo. Para que pase un error, tienen que equivocarse los dos. A cambio, una frase clara que el código no conoce puede quedar en «revisar».

**Segunda ronda.** Si el código no reconoce la frase, se le vuelve a preguntar al modelo, y basta que repita el dato. Puede responder más criterios, y para descartar sigue haciendo falta el código. A cambio, hace más preguntas, y un error repetido puede dar un candidato falso.

**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una frase que no conoce puede equivocarse en vez de dudar.
