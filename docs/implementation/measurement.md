# Medición

La medición compara corridas ya guardadas con las respuestas esperadas. No vuelve a evaluar las notas ni consulta al modelo. Qué se mide y qué se puede concluir está en [evaluación](../evaluation.md). El código está en `src/trial_screening/measurement/`.

## Recorrido

1. `cli.py` carga la corrida, su grabación y sus avisos, y vuelve a leer el archivo de notas.
2. `answers.py` lee las respuestas esperadas. Es el único módulo que lo hace.
3. `measure_run`, en `measuring.py`, compara nota por nota y comprueba las condiciones obligatorias. El resultado es un `Measurement`.
4. `report.py` lo convierte en un reporte en Markdown. El comando `compare` usa `comparison.py`, que pone varias corridas en una tabla.

Las respuestas dependen de las notas que leyó la corrida:

| Notas | Respuestas |
|---|---|
| Propias, en TOML | Junto a cada nota |
| Del paquete | `data/expected/unlabeled-notes.csv` |
| Del paquete, con `--official` | Las respuestas oficiales |

## Cómo se calculan las cifras

- **Pacientes bien clasificados:** `count_outcomes` cuenta los pares de resultado esperado y obtenido. Todas las cifras sobre pacientes salen de ahí. Una nota sin procesar cuenta como error.
- **Criterios:** un valor equivocado se clasifica como inventado, omitido, mal leído o no procesado. Se informan juntos, porque un sistema que nunca responde no inventa nada.
- **Recall, precision y las demás:** están en `_list_technical_figures`, en `comparison.py`. La clase positiva es «posible candidato».
- **Márgenes:** `estimates.py` usa el intervalo de Wilson, o el límite exacto cuando el conteo es cero o el total. Se muestran solo en la medición oficial.

## Las condiciones

`measuring.py` define seis, en `Condition`: ningún candidato descartado, citas literales, sin datos personales, HbA1c ausente, uso de insulina y avisos correctos.

Una condición sin casos no aparece como cumplida. La de datos personales necesita además una lista hecha aparte, que lee `personal_data.py`. Sin ella queda pendiente, porque las reglas por sí solas no ven nombres.

## Qué cuidar

- **La medición no reutiliza el código que evalúa.** `checks.py` y `alert_checks.py` repiten patrones y textos para no comprobar el sistema consigo mismo. `test_measurement_structure.py` impide importar los originales.
- **Las 30 notas oficiales sirven solo para medir.** No se deben leer ni mostrar, y tampoco usar para ajustar el sistema.
- **Solo se comparan corridas hechas en las mismas condiciones:** el mismo archivo, los mismos textos y la misma versión del código. Si no, el comando se detiene con `runs_not_comparable`.
- **La búsqueda de datos personales puede dar falsas alarmas.** Sus patrones son amplios, y una fecha como «26-11-2026» parece un teléfono. Una persona debe mirar esos casos.
- **La grabación se identifica solo por su nombre.** Si alguien la edita después de la corrida, la medición no lo nota.
- **Los reportes de `reports/` no se reemplazan.** Cada medición nueva agrega los suyos y dice qué cambió.

## Cómo medir un cambio

1. Correr las pruebas y evaluar las 30 notas de desarrollo.
2. Evaluar las 48 notas propias con las tres estrategias y compararlas. Los comandos están en [cómo usarlo](../usage.md#medir-y-comparar).
3. Revisar primero los descartes por error, y después las revisiones innecesarias.
4. Si el cambio busca reconocer frases nuevas, escribir notas nuevas para comprobarlo, porque las que ya se usaron no sirven como prueba independiente. El formato está en [notas propias](../../data/trap-cases/README.md#cómo-escribir-las-notas).

## Cambios frecuentes

**Agregar una métrica.** El cálculo va en `measuring.py` y su texto en `report.py`. Si es solo para la tabla comparativa, el nombre va en `ROWS` y la cifra en el mismo orden, en `comparison.py`. Una fila nueva hace fallar `test_published_recordings.py`, porque los reportes publicados no la tienen: hay que publicar otros y apuntar la prueba a ellos. El reporte completo de ejemplo está en `tests/expected-report.md` y hay que actualizarlo. Las filas de la tabla comparativa las [lee también la app web](user-flows.md#qué-cuidar).

**Agregar una condición.** Se agrega a `Condition` con su función de comprobación, que debe indicar cuántos casos revisó. Después se incluye en `measure_run` y se le da un texto en `report.py`.

## Pruebas

`test_measuring.py`, `test_measurement_checks.py`, `test_measurement_report.py`, `test_measurement_answers.py`, `test_measurement_recording.py`, `test_measurement_estimates.py`, `test_alert_checks.py`, `test_comparison.py`, `test_measure_command.py` y `test_official_measurement.py`. `test_published_recordings.py` repite las mediciones publicadas y exige las mismas cifras.
