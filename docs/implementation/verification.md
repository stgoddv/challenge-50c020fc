# Verificación de los datos

Hay tres formas de obtener los datos de una nota, y las tres entregan lo mismo: un `NoteFacts`, con las menciones de cada criterio y sus citas. Las reglas, explicadas para cualquier lector, están en [arquitectura](../architecture.md#cómo-se-verifica-un-dato). Las rutas son dentro de `src/trial_screening/`.

## Recorrido

`screening.py` elige el camino en `_choose_finder` y `find_facts`:

| Estrategia | Función | Qué acepta |
|---|---|---|
| IA con verificación extra | `verify`, en `assistant/verification.py` | Lo que el código también lee en la nota |
| IA | `read_claims`, en `assistant/claims.py` | Lo que dijo el modelo, si su fragmento está en la nota y muestra el número o la fecha |
| Palabras clave | `find_facts`, en `keyword_rule.py` | Lo que encuentra por su cuenta, sin modelo |

Con la verificación extra, los pasos para cada criterio son:

1. `read_mentions`, en `assistant/mentions.py`, busca todos los lugares donde aparece el nombre del criterio y lee lo que dice al lado. No sabe qué respondió el modelo.
2. `_find_support` busca una de esas menciones que coincida con el fragmento y con el dato del modelo.
3. Si no la encuentra, el criterio queda `UNVERIFIED`.
4. Si la encuentra, `_gather` agrega las otras menciones que digan algo distinto. Quien decide si se contradicen es `eligibility.py`, porque depende de los límites del estudio.

Al final, en las tres estrategias, `keep_literal_quotes` comprueba que cada cita esté en la nota original y no tenga marcas. Está en `notes/quotes.py`. Los números y las fechas se interpretan en `notes/values.py`.

Una mención se lee dentro de un tramo, que es el texto entre comas, puntos, puntos y coma o saltos de línea. Así, «creatinina 0,9 mg/dL, VFG 72» no confunde un examen con el otro.

## Algunos ejemplos

| La nota dice | El modelo responde | Resultado con verificación extra |
|---|---|---|
| «No usa insulina» | No la usa, con el fragmento «usa insulina» | Se acepta, y se cita la frase completa |
| «Glicemia en ayunas 121 mg/dL» | HbA1c 121 | Sin verificar: el tramo no nombra la HbA1c |
| «Suspendió insulina en marzo» | No la usa | Sin verificar: el código ve una mención sin negación |
| «No usa insulina. Medicamentos: insulina NPH» | No la usa | Dudoso: hay dos menciones distintas |
| «DM2 diagnosticada en 2018» | Tipo 2, 2018 | Sin verificar: «DM2» no está entre los nombres |

La tabla completa está en `test_verification.py`.

## Qué cuidar

- **El código no corrige al modelo.** Si no coinciden, el dato se rechaza. Usar la lectura del código como respuesta eliminaría la comparación.
- **La regla de palabras clave repite código a propósito.** Es la base de comparación y no debe cambiar cuando mejora el asistente. Por eso `SEGMENT_END` está en `mentions.py` y también en `keyword_rule.py`.
- **La regla de palabras clave falla en casos conocidos y se dejó así.** Corregirla cambiaría la referencia de las mediciones publicadas.
- **Aceptar más frases puede aumentar los descartes por error.** Un nombre nuevo también se lee en frases sobre un familiar o un plan. Con «insulinoterapia», por ejemplo, «se conversa iniciar insulinoterapia» se lee como un uso.

## Cambios frecuentes

**Reconocer otro nombre de un criterio,** como «DM2».

1. Agregarlo en `study/names.py`.
2. Mencionarlo en `assistant/instructions.md`, porque una prueba lo exige. Esto [invalida las grabaciones](extraction.md#cuándo-deja-de-servir-una-grabación).
3. Agregarlo a las palabras clínicas de `privacy/vocabulary.py`, para que no se oculte como un nombre.
4. Si el nombre no lleva al lado lo que se busca, cambiar también su lectura en `mentions.py`. «DM2» ya trae el tipo, pero `_read_diagnosis` lo busca escrito como «tipo 2» después del nombre.
5. Escribir pruebas con el uso normal, la negación, un familiar y un plan.

**Leer una forma nueva de escribir un dato.** La lectura de cada criterio está en `READERS`, en `mentions.py`. Un formato nuevo de número o fecha va en `notes/values.py`, que comparten las palabras clave, así que también cambia sus resultados.

En los dos casos, el efecto se mide con las 48 notas propias, mirando tanto las revisiones innecesarias como los descartes por error.

## Pruebas

`test_verification.py`, `test_verification_notes.py`, `test_mentions.py`, `test_claims.py`, `test_keyword_rule.py`, `test_note_quotes.py` y `test_note_values.py`.
