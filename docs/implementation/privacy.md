# Ocultamiento de datos personales

Antes de usar una nota se ocultan nombres, teléfonos, correos y RUT, y después otra revisión autoriza el envío. Todo ocurre en el propio equipo, sin modelos. El código está en `src/trial_screening/privacy/`.

## Recorrido

1. `redact`, en `redaction.py`, aplica varias capas de búsqueda sobre el texto original. Cada una busca por su cuenta y entrega los tramos que encontró.
2. Los tramos se unen y se reemplazan una sola vez por marcas como `[NOMBRE]`. El resto del texto queda idéntico.
3. El resultado es un `RedactedText`, que incluye las palabras ocultadas como nombre. Esa lista existe solo en memoria.
4. `AuthorizedText`, en `review.py`, revisa ese texto al crearse. Si encuentra algo sospechoso lanza un error, y la nota queda sin procesar.
5. Antes de guardar, `screening.py` aplica la misma revisión a cada cita.

Las capas de `redaction.py` son:

| Capa | Función |
|---|---|
| Correo, RUT y teléfono por su formato | `_find_formats` |
| Teléfono después de «fono», «celular» y similares | `_find_labeled_phones` |
| Todo lo que sigue a «Datos de contacto:» | `CONTACT_BLOCK` |
| Nombre después de un título o parentesco, o dos palabras seguidas con mayúscula | `_find_capitalized_names` |
| Nombre entre comas junto a un parentesco o título | `_find_names_next_to_a_comma` |
| Nombres y apellidos comunes en Chile | `_find_listed_names` |
| Un nombre ya encontrado, en otra parte de la nota | `_find_repeated_names` |

Las listas de palabras están en `vocabulary.py` y `common_names.txt`. `text.py` tiene lo poco que comparten las dos etapas.

## Qué cuidar

- **Ocultar de más también puede hacer daño.** Si «Madre Rosa Soto usa insulina» quedara como «[NOMBRE] usa insulina», la frase parecería hablar del paciente y podría descartarlo. Por eso los parentescos, las negaciones, los verbos y las palabras clínicas de `NEVER_HIDDEN` se conservan.
- **Algunas ausencias en las listas son intencionales.** «Rosa», «Rojas» o «Medina» no están en la lista de nombres comunes porque también son otra cosa. Se ocultan solo cuando el contexto lo indica. Los comentarios de `vocabulary.py` y `common_names.txt` lo explican.
- **La revisión no debe reutilizar los patrones del ocultamiento.** Si compartieran reglas, fallarían en los mismos casos. Es una duplicación buscada.
- **La revisión no reconoce nombres nuevos.** Solo detecta uno que ya se había ocultado en otra parte de la misma nota.
- **`fold` debe conservar el largo del texto,** carácter por carácter, porque las posiciones que se encuentran en la copia sin tildes se usan sobre el original.
- **El único camino hacia el modelo es `AuthorizedText`.** Los clientes rechazan cualquier otro tipo, y `test_assistant_structure.py` comprueba que solo ellos usen la red.
- **Un cambio en el texto enviado invalida las grabaciones** de las notas afectadas. `test_published_recordings.py` lo detecta e indica solo cuántas son, para no mostrar notas oficiales.

## Cambios frecuentes

**Agregar un nombre o una palabra que se debe conservar.** Se agrega a la lista que corresponda en `vocabulary.py`, sin tildes ni mayúsculas. En `common_names.txt` pueden ir con tildes.

**Cubrir un formato nuevo.**

1. Escribir primero el caso en `data/trap-cases/personal-data.toml`, con lo que se debe ocultar en `must_hide` y lo que debe quedar visible en `must_keep`. Los datos deben ser inventados. Esa prueba también pasa si la revisión bloquea la nota completa, así que el texto exacto se comprueba en `test_redaction.py`.
2. Ajustar la capa que corresponda en `redaction.py`.
3. Revisar que `review.py` bloquee ese formato cuando la nota llega sin ocultar.
4. Revisar que también lo detecte `measurement/checks.py`, que tiene sus propios patrones.

**Ocultar otro tipo de dato,** como una dirección. Además de lo anterior, hay que agregar una marca en `Marker`, en `text.py`. Las instrucciones del modelo solo dicen que una marca «como [NOMBRE]» reemplaza un dato personal, así que no es necesario cambiarlas.

## Pruebas

`test_redaction.py`, `test_privacy_review.py` y `test_personal_data_cases.py`. En esta última, los casos con `covered = false` son los nombres que las reglas no pueden ver: aparecen como `xfailed` y no hacen fallar la prueba. Los límites conocidos están en [evaluación](../evaluation.md#límites-conocidos).
