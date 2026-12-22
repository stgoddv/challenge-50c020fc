# Criterios y clasificación

Con los datos ya verificados, el código decide si cada criterio se cumple y clasifica al paciente. En esta etapa no se lee texto ni se usa un modelo. Las condiciones del estudio están en [requisitos](../requirements.md#el-estudio-est-01), y las rutas son dentro de `src/trial_screening/`.

## Recorrido

1. `evaluate`, en `eligibility.py`, recibe un `NoteFacts` con las menciones de cada criterio.
2. `_evaluate_mentions` evalúa cada mención por separado. Si todas llevan al mismo valor, ese es el resultado. Si no, el criterio queda dudoso y se muestran todas las frases.
3. `decide` clasifica al paciente. Primero busca un motivo para descartar, después algún criterio sin información y, si no hay ninguno, es posible candidato.

Lo que define al estudio está en `study/`:

| Archivo | Contenido |
|---|---|
| `thresholds.py` | Los límites de cada criterio |
| `reference_date.py` | La fecha desde la que se cuentan los plazos |
| `names.py` | Cómo se nombra cada criterio en una nota |
| `wording.py` | Los textos en español de los archivos oficiales y los que lee el usuario |

## Qué cuidar

- **En una exclusión, `MET` significa que el paciente queda fuera.** `insulin = MET` quiere decir que usa insulina. Qué valor descarta en cada criterio está en `DISCARDING_VALUES`.
- **Se comparan los valores del criterio y no los números.** Una HbA1c de 8,1 y otra de 8,4 no se contradicen, porque las dos cumplen. Una de 8,4 y otra de 11,2, sí.
- **Una fecha es un período.** «Diciembre de 2025» abarca todo el mes, y el criterio se responde solo si todos esos días quedan al mismo lado del límite.
- **El embarazo depende de otros datos.** No aplica si es hombre o si todas las edades de la nota superan el límite, y eso se revisa antes de leer lo que dice la nota.
- **No se usa la fecha actual.** Los plazos se cuentan desde `REFERENCE_DATE`, y `test_eligibility_structure.py` lo comprueba.
- **Todo criterio sin información lleva un motivo.** Hay cuatro: el dato no está, es dudoso, está incompleto o no se pudo verificar. De eso depende lo que se le pide al médico.

## Cambios frecuentes

**Cambiar un límite.** Se cambia en `thresholds.py`. También hay que cambiar los textos que lo tienen escrito, como «Tiene más de 50 años» en `wording.py` o «hace 1 año o más» en `queries.py`, y las respuestas esperadas de las notas. Las mediciones publicadas dejan de valer. Las grabaciones siguen sirviendo, porque el modelo no conoce los límites.

**Agregar un criterio.** Es el cambio más extenso, porque cada etapa lo trata de forma explícita:

| Qué | Dónde |
|---|---|
| El criterio, sus valores y su campo en `NoteFacts` | `domain.py` |
| Límites, nombres y textos | `study/` |
| Qué se le pide al modelo | `assistant/instructions.md` y `assistant/extraction.py` |
| Cómo se lee y se verifica | `mentions.py`, `verification.py` y `claims.py`, en `assistant/` |
| La lectura con palabras clave | `keyword_rule.py` |
| Su regla y qué valor descarta | `eligibility.py` |
| Los valores que acepta la base | El SQL de `storage.py` |
| Palabras que no se deben ocultar | `privacy/vocabulary.py` |
| Explicación en el detalle y en el aviso | `queries.py` y `alerts.py` |

Además hay que agregar la respuesta esperada en los archivos de notas propias y de desarrollo, y consultar otra vez a los modelos. Varias pruebas recorren todos los criterios y fallan si falta alguna de estas partes, pero no cubren todas.

El aviso también se ve afectado. Con siete criterios, el más largo sin citas ya tiene 56 palabras de un máximo de 60, así que un octavo probablemente obligue a cambiar la plantilla.

**Adaptar el sistema a otro estudio.** El código supone un solo estudio. Si los criterios son los mismos, basta con cambiar `study/`, el nombre del estudio en `alerts.py`, `webapp/` y `demo.py`, y las explicaciones de `queries.py`. Si son otros, corresponde lo descrito para agregar un criterio.

## Pruebas

`test_eligibility_criteria.py` cubre los límites exactos, `test_eligibility_decision.py` recorre las 2.916 combinaciones de valores, y `test_eligibility_mentions.py`, los casos con varias menciones. También están `test_eligibility_pregnancy.py` y `test_eligibility_structure.py`.
