# Comparación: 30 notas con respuesta oficial

> Estas respuestas no se usaron para construir el sistema. La primera medición es a ciegas, salvo en NOTA-025 y NOTA-028: `ejemplos_aceptacion.json`, que viene con las notas, publica parte de su respuesta. Si después se corrige algo, las siguientes ya no lo son.

|  | Corrida 1: Asistente, claude-haiku-5-5, sin confirmar | Corrida 2: Asistente, claude-haiku-5-5, confirma el código | Corrida 3: Regla simple |
| --- | --- | --- | --- |
| Candidatos descartados por error | 0 de 10 | 0 de 10 | 0 de 10 |
| Otros descartes equivocados | 0 de 6 | 0 de 6 | 0 de 6 |
| **Resultados correctos** | **30 de 30** | **30 de 30** | **30 de 30** |
| Candidatos falsos | 0 | 0 | 0 |
| Enviadas a «revisar» | 6; lo correcto: 6 | 6; lo correcto: 6 | 6; lo correcto: 6 |
| No procesadas | 0 | 0 | 0 |
| Criterios correctos, de 7 por nota | 210 de 210 | 210 de 210 | 210 de 210 |
| Segundos por nota (mediana / máximo) | 5,1 / 9,3 | 5,1 / 9,3 | Sin modelo |
| ¿El texto sale del equipo? | Sí | Sí | No |

Los segundos son de todas las notas enviadas al modelo, y suman los reintentos.

## Qué se gana y qué se paga

**Sin confirmar.** Se usa lo que dijo el modelo si su cita está en la nota. Puede responder más criterios. A cambio, un error suyo llega al resultado, y puede descartar a un candidato.

**Confirma el código.** Un dato se usa solo si el código lee lo mismo. Para que pase un error, tienen que equivocarse los dos. A cambio, una frase clara que el código no conoce puede quedar en «revisar».

**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una frase que no conoce puede equivocarse en vez de dudar.
