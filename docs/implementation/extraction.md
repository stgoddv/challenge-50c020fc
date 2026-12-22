# Extracción con el modelo

El modelo recibe la nota sin datos personales y devuelve nueve datos, cada uno con el fragmento de donde lo sacó. Qué se acepta de sus respuestas está en [verificación](verification.md). El código está en `src/trial_screening/assistant/`.

## Recorrido

1. `instructions.md` contiene las instrucciones y los ejemplos, en español.
2. `extraction.py` define los nueve datos y construye el esquema JSON que debe seguir la respuesta. Son nueve para siete criterios porque la fecha del diagnóstico y la del otro estudio van aparte.
3. `model.py` arma el mensaje y define lo que comparten los clientes.
4. `ollama.py` o `claude.py` hacen la llamada. Cada uno ofrece las mismas tres funciones: preguntar, describir el modelo y calcular la huella de lo que se pide.
5. `ask_with_retries`, en `recording.py`, pregunta hasta tres veces. Solo reintenta si el servicio falla o si la respuesta no tiene la forma pedida.
6. `save_recording` escribe un archivo nuevo en `data/recorded/`, con el texto enviado y la respuesta de cada nota.
7. Al evaluar, `load_recording` abre el archivo y `facts.py` lee la respuesta de cada nota.

La evaluación siempre lee desde la grabación, incluso cuando se acaba de consultar al modelo. Así, repetir una corrida sigue exactamente el mismo camino que hacerla por primera vez.

Cada dato trae un `status`: `found`, `not_found` o `unclear`. El último se usa cuando la nota menciona el dato pero no queda claro si vale hoy o si es del paciente.

## Cuándo deja de servir una grabación

La grabación guarda la huella de todo lo que se le pidió al modelo. Si hoy se pediría algo distinto, la corrida se detiene con `outdated_recording`. Esto ocurre si cambia:

- cualquier carácter de `instructions.md`;
- el modelo o sus parámetros;
- el nombre o el orden de los campos en `extraction.py`;
- las palabras de `DiabetesType`, `PregnancyStatus`, `InsulinUse`, `ParticipationStatus` o `FactStatus`, **o su orden;**
- el texto de una nota después de ocultar sus datos personales.

El orden de las listas es lo más fácil de pasar por alto, porque reordenar un enum en `domain.py` parece un cambio inofensivo. `test_published_recordings.py` falla en todos estos casos.

Si el cambio es intencional, hay que consultar de nuevo a los modelos y publicar grabaciones nuevas. Después se repite la [medición](measurement.md) y se actualizan las huellas y cifras fijadas en las pruebas.

## Qué cuidar

- **El modelo no debe conocer los límites del estudio.** Si supiera que la HbA1c debe estar entre dos valores, podría responder lo que calza. `test_assistant_structure.py` impide importar esos límites desde esta carpeta.
- **El cliente de Ollama usa una dirección fija y `http.client`.** Con `urllib`, un proxy configurado en el equipo recibiría la nota.
- **El cliente de Claude se ejecuta aislado,** en una carpeta temporal y sin las variables de entorno que podrían cobrar por uso o enviar la nota a otro servicio. Los comentarios de `claude.py` explican cada opción.
- **Una grabación usada en una corrida no se edita.** Para retirar una nota se hace una copia con otro nombre y se dejan `sent_text` y `answer` en `null`, y `failure` en `possible_personal_data`.
- **Antes de publicar una grabación** hay que buscar datos personales en ella, porque incluye el texto de las notas.

## Cambios frecuentes

**Agregar un modelo.**

1. Crear un archivo con las tres funciones, siguiendo `ollama.py`. Debe aceptar solo `AuthorizedText` y lanzar `ModelError` sin repetir el mensaje original.
2. Agregar su huella en `_list_fingerprints`, en `screening.py`. Sin esto, sus grabaciones se rechazan.
3. Agregar la opción en `ModelSource` y en `_ask_model`, en `cli.py`.
4. Si el texto sale del equipo, incluirlo en `sent_out`, en el comando `compare` de `cli.py`.
5. Ofrecerlo en `webapp/operator_page.py`. Si el texto sale del equipo, agregar ahí la advertencia, que hoy solo aparece con Claude.
6. Agregar el archivo a la lista de `test_assistant_structure.py`, que indica quién puede usar la red.

**Cambiar las instrucciones.** Conviene probar primero con las notas de desarrollo y las propias. Los nombres de cada criterio en `study/names.py` deben aparecer en las instrucciones, y hay una prueba que lo exige.

## Pruebas

`test_extraction.py`, `test_recording.py`, `test_ollama.py`, `test_claude.py` y `test_assistant_flow.py`. Las que consultan a un modelo real se corren aparte, con `uv run pytest -m ollama` o `-m claude`.
