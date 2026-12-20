# Resultados publicados

Hubo dos mediciones oficiales, con las 30 notas que tienen respuesta oficial. En las dos el asistente acertó las 30 y no descartó a ningún candidato. La regla simple de palabras clave, también. El resultado principal es el del modelo local, `gemma4:e4b`, como se decidió antes de medir.

## Los reportes

Los escribe el comando de medir. Van en el orden en que conviene leerlos.

| Reporte | Qué mide | Fecha |
|---|---|---|
| [1. Primera medición: modelo local](1-primera-medicion-modelo-local.md) | Las 30 notas oficiales, con el asistente y la regla simple. Es la única a ciegas | 2026-12-19 |
| [2. Primera medición: casos reservados](2-primera-medicion-casos-reservados.md) | 10 notas difíciles nuestras, que se corrieron por primera vez. Aquí apareció la falla que se corrigió | 2026-12-19 |
| [3. Segunda medición: modelo local](3-segunda-medicion-modelo-local.md) | Las mismas 30 notas, después de la corrección | 2026-12-19 |
| [4. Segunda medición: Claude Haiku](4-segunda-medicion-claude-haiku.md) | Lo mismo, con el otro modelo que se puede elegir | 2026-12-20 |
| [5. Segunda medición: casos reservados](5-segunda-medicion-casos-reservados.md) | Las mismas 10 notas difíciles, que ya no eran nuevas | 2026-12-19 |
| [6. Segunda medición: insulinoterapia](6-segunda-medicion-insulinoterapia.md) | 4 notas nuevas, escritas para probar la corrección | 2026-12-19 |

El primer reporte tiene una frase corregida a mano, y lo dice al comienzo. Los demás están como salieron.

También hay un [ejemplo de la demostración](salida-demo.txt): lo que muestra `python demo.py`, para quien no la ejecute.

## Las 30 notas con respuesta oficial

| | Asistente, primera | Asistente, segunda | Asistente con Claude Haiku, segunda | Regla simple, en las dos |
|---|---|---|---|---|
| Candidatos descartados por error (debe ser 0) | 0 de 10 | 0 de 10 | 0 de 10 | 0 de 10 |
| **Resultados correctos** (meta: 27) | **30 de 30** | **30 de 30** | **30 de 30** | **30 de 30** |
| Correctas por completo, con los 7 criterios | 30 de 30 | 30 de 30 | 30 de 30 | 30 de 30 |
| Candidatos detectados (meta: 9) | 10 de 10 | 10 de 10 | 10 de 10 | 10 de 10 |
| Enviadas a «revisar» (lo correcto: 6) | 6 | 6 | 6 | 6 |
| Citas que están tal cual en su nota | Todas, 651 | Todas, 653 | Todas, 643 | Todas, 367 |
| Datos personales a la vista | No se encontraron | No se encontraron | No se encontraron | No se encontraron |
| Mismo resultado en tres corridas | 30 de 30 | 30 de 30 | Se corrió una vez | No usa un modelo |
| Segundos por nota, mediana y máximo | 5,7 y 6,1 | 5,7 y 6,1 | 5,1 y 9,3 | No usa un modelo |

Las citas, los datos personales y el tiempo son de las 60 notas. Las demás filas, de las 30.

## Los casos difíciles

Son notas que escribimos para encontrar errores. **No dicen cuánto acierta el sistema.**

| 10 casos reservados | Asistente, primera | Asistente, segunda | Regla simple, en las dos |
|---|---|---|---|
| Candidatos descartados por error (debe ser 0) | 0 de 4 | 0 de 4 | **3 de 4** |
| Resultados correctos | 3 de 10 | 4 de 10 | 5 de 10 |
| Enviadas a «revisar» (lo correcto: 2) | 9 | 8 | 4 |
| Con uso de insulina, queda «no candidato» (CA5) | **No se cumple** | Se cumple | **No se cumple** |

En la segunda medición la regla simple acierta uno más que el asistente, pero descarta a 3 de los 4 candidatos, que es el error prohibido. El asistente no descarta a ninguno: cuando no puede comprobar un dato, deja la nota en «revisar». El costo es que con frases poco comunes lo hace casi siempre, y una persona tiene que mirarlas.

En las 4 notas de insulinoterapia, el asistente acertó 1 y la regla simple, ninguna. Las otras quedaron en «revisar», y nadie fue descartado por error.

## Qué cambió entre las dos mediciones

Solo una cosa: el asistente ahora reconoce «insulinoterapia» como un uso de insulina ([decisión D150](../docs/specs/minor-decisions.md#d150)). En la primera, un caso reservado la usaba y quedó en «revisar», cuando CA5 pide «no candidato». La regla simple no cambió. Como cambiaron las instrucciones, se le volvió a preguntar al modelo.

## Qué no se puede concluir

- **Que el asistente sea mejor que la regla simple en estas notas.** Empataron. Tampoco que sean iguales: con 30 notas parecidas entre sí, no se demostró una diferencia.
- **Qué modelo es mejor.** El local y Claude Haiku también empataron.
- **Que la segunda medición confirme a la primera.** Son las mismas notas y ya no es a ciegas. La primera lo fue, salvo en NOTA-025 y NOTA-028, porque los datos oficiales publican parte de su respuesta.
- **Que no se pierda a nadie en un uso real.** Son notas ficticias. Con 0 descartados de 10, la tasa real todavía podría llegar a 26 %. El [plan de evaluación](../docs/specs/evaluation-plan.md#9-qué-no-demuestra) dice qué haría falta para saberlo.
- **Que sea imposible que quede un dato personal a la vista.** Se buscaron correos, teléfonos y RUT con reglas, y 46 datos que listó el modelo local ([decisión D149](../docs/specs/minor-decisions.md#d149)). Un nombre que no vieran las reglas ni el modelo no aparecería. En los casos difíciles esa lista no se hizo, y por eso dicen «pendiente».

## Cómo repetir la segunda medición

Con las grabaciones publicadas, sin un modelo y en segundos. Cada comando de evaluar muestra el número de su corrida. Aquí son la 1 y la 2:

```bash
uv run trial-screening evaluate --notes all
uv run trial-screening evaluate --notes all --evaluator keyword_rule
uv run trial-screening measure --official --run 1 --compare-with 2
```

Para Claude Haiku, el primero lleva `--recording data/recorded/claude.json`. Dan las mismas cifras, con dos diferencias: CA3 queda «pendiente», porque la lista de datos personales no se publica, y no aparecen las repeticiones, porque se publica una sola grabación de cada modelo. La primera medición se hizo con otra versión del código, la de la etiqueta de git `first-measurement`, y su grabación no se publica.
