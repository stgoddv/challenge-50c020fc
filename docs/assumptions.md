# Supuestos

Los [requisitos](requirements.md) dejan algunas preguntas sin responder, y varias de ellas le corresponden a la clínica y no al equipo técnico. Mientras no haya respuesta, el sistema aplica los supuestos de este documento. Todos están por confirmar. Los códigos R y HU que aparecen en las tablas son las reglas y las historias de usuario de los requisitos.

El criterio general fue seguir la regla R5: cuando un dato no está claro, el paciente queda en «revisar» y no se descarta. Hay dos supuestos que sí pueden llevar a descartar a alguien, y por eso son los primeros que convendría conversar. Uno es aceptar los exámenes y la edad tal como están escritos, aunque sean antiguos. El otro es excluir a un paciente cuando el médico escribió «insuficiencia renal grave» sin indicar la VFG.

## Para el equipo científico

| Pregunta | Qué se asumió | Motivo |
|---|---|---|
| ¿Valen la edad y los exámenes escritos en la nota, o hay que ajustarlos a la fecha de referencia? | Valen como están escritos. Un paciente con una HbA1c antigua fuera del rango queda «no candidato» | Los criterios dan como ejemplo «HbA1c 8,4 %», sin pedir una fecha |
| ¿Basta que el médico escriba «insuficiencia renal grave», sin la VFG? | Sí. Otras expresiones, como «en diálisis», quedan en duda | Son las palabras exactas del criterio. Aceptar equivalencias sería agregar una regla médica |
| ¿Qué cuenta como duda? | Que la frase citada no respalde el dato, que no se entienda lo que dice, o que la nota se contradiga | R5 pide «revisar» ante la duda, pero no la define |
| Si la nota no menciona embarazo, insulina u otro estudio, ¿se asume que no? | No, queda sin información. La excepción es una lista de medicamentos sin insulina, que cuenta como que no la usa | Los criterios indican que un dato ausente queda «sin información», y mencionan la lista como ejemplo |
| ¿Qué error es más costoso, y cuánto acierto se necesita para usar el sistema? | No se puede perder a ningún candidato, y deben quedar bien clasificadas al menos 27 de las 30 notas | Lo primero viene de los requisitos. Lo segundo es un juicio propio |
| ¿Alguien debe revisar a los pacientes descartados? | No se asigna a nadie, pero el médico ve cuántos de los suyos quedaron fuera y sus códigos | Los requisitos no lo mencionan, y el objetivo es que el médico no tenga que revisar todas las notas |
| ¿Puede el equipo científico ver el detalle de un paciente? | Sí, el de cualquiera | Lo necesita para confirmar la elegibilidad |

## Para los médicos

| Pregunta | Qué se asumió | Motivo |
|---|---|---|
| ¿Quieren recibir aviso también de los casos por revisar? | Sí, indicando qué dato falta | R7 pide decir qué criterios faltan, y el médico es quien puede pedir el dato |
| ¿Deben ir las citas dentro del aviso? | Sí, mientras quepan en 60 palabras. El resto se ve en el detalle del paciente | HU1 pide el aviso con la evidencia que lo respalda |
| ¿Qué se muestra cuando un criterio no tiene respuesta? | Si el dato no está, se indica sin cita. Si es dudoso, se muestra la frase | No hay una frase que respalde un dato ausente |
| ¿Por qué medio debe llegar el aviso? | Queda guardado, y el médico lo lee en la app o con un comando | Los requisitos no nombran ningún medio |
| ¿El médico que aparece en la nota es el tratante? | Sí | Es el único médico que traen los datos |

## Para el responsable de privacidad

| Pregunta | Qué se asumió | Motivo |
|---|---|---|
| ¿Puede enviarse a un proveedor externo una nota con los datos personales ya ocultos? | Solo porque estas notas son ficticias. Con notas reales se usaría un modelo propio, o un proveedor con condiciones acordadas de retención y uso de datos | R6 permite un modelo externo si no recibe datos personales |
| ¿Basta con ocultar nombres, teléfonos, correos y RUT? | Sí, de cualquier persona que aparezca en la nota. Una dirección quedaría visible | Son los que nombra R6, y en las 30 notas de desarrollo no aparecen otros |
| ¿Cuánto tiempo se guardan los resultados? | Sin plazo, en una base local sin cifrar | Los datos son ficticios. En un uso real habría que definir un plazo y cifrar la base |

## Casos que se resolvieron con estos supuestos

| La nota dice | Resultado del criterio |
|---|---|
| HbA1c o VFG sin unidad | Se acepta el valor si va junto al nombre del examen |
| Dos valores del mismo examen que llevan a respuestas distintas | Sin información |
| «No participa en otros estudios clínicos» | Se acepta, aunque la frase habla del presente y no de los últimos 6 meses. Es el ejemplo que traen los criterios |
| Participó en un estudio, sin decir cuándo | Sin información |
| Diabetes, sin decir el tipo | Sin información |
| Sexo no informado o intersexual, y no consta que tenga más de 50 años | El criterio de embarazo se evalúa igual |
