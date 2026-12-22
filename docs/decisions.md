# Decisiones técnicas

Estas son las decisiones que más influyen en cómo quedó el sistema, con las alternativas que se consideraron. Las que le corresponden a la clínica están en [supuestos](assumptions.md).

Cuando los requisitos no alcanzaban para decidir, se dio prioridad a no descartar por error a un paciente, después a no exponer un dato personal, y después a la simplicidad.

## 1. Usar un modelo de lenguaje para extraer los datos

Las notas oficiales están escritas de forma muy pareja, y desde el comienzo se esperaba que una búsqueda de palabras clave funcionara bien con ellas. Se usó un modelo de todas formas por frases como «suspendió insulina» o «su madre usa insulina», en que una búsqueda de palabras ve «insulina» y descarta al paciente.

La medición mostró eso. En las 30 notas oficiales no hubo diferencia, y en las 48 notas propias las palabras clave descartaron a 5 de los 21 candidatos, mientras que con IA no se descartó a ninguno. A cambio, el sistema tiene más partes, es más lento y entrega respuestas que hay que verificar.

## 2. El modelo extrae y el código decide

El modelo entrega los datos con su frase, y el código aplica las reglas del estudio. De esta forma las reglas están escritas en un solo lugar y se pueden probar por completo sin usar un modelo.

Se descartó pedirle al modelo que dijera directamente si el paciente califica. Requiere menos código, pero la regla quedaría dentro de las instrucciones y podría aplicarse distinto al cambiar de modelo. Por la misma razón, los números y las fechas se copian como texto y los interpreta el código, porque un modelo puede alterar una cifra sin que se note.

Tampoco se usaron agentes, RAG ni un framework. La nota tiene entre 80 y 200 palabras, cabe completa en una llamada, y los pasos son siempre los mismos.

## 3. Comparar lo que dice el modelo con lo que lee el código

Una cita puede existir en la nota y no respaldar el dato. Para reducir ese riesgo, el código hace su propia lectura y el dato se acepta solo si las dos coinciden. Las reglas están en [arquitectura](architecture.md#cómo-se-verifica-un-dato).

El costo es que muchas notas claras terminan en «revisar», porque el código no reconoce algunas formas de escribir, como «DM2». Por eso se midieron las dos variantes. La verificación extra quedó por defecto antes de medir, y con los [resultados](evaluation.md#resultados) hoy partiríamos por la IA sola.

Se consideró usar un segundo modelo como verificador. Se descartó porque agrega costo y es más difícil de explicar, y porque no se midió cuánto ayudaría.

## 4. Separar las fallas técnicas de los resultados clínicos

Si el modelo no responde, o si una fila viene dañada, la nota queda como «no procesada» y las demás continúan. La alternativa era dejarla en «revisar», pero entonces el médico recibiría como duda clínica algo que debe resolver una persona técnica.

## 5. Ocultar los datos personales con reglas, en el propio equipo

Los requisitos piden ocultar los datos antes de procesar la nota, así que se descartaron los servicios de nube, que recibirían el texto original. También se descartó, por ahora, un modelo local que reconozca nombres. En los estudios revisados, estos modelos pierden precisión al usarse con textos distintos a los de su entrenamiento. En [notas clínicas chilenas](https://aclanthology.org/2024.clinicalnlp-1.11.pdf), por ejemplo, el F1 bajó de 0,99 a menos de 0,50.

Como ningún método es perfecto, una segunda revisión con otras reglas autoriza cada envío. Además, la base de datos no guarda el texto de la nota, para no crear otro lugar con información que proteger. Las grabaciones del modelo sí llevan el texto enviado, ya sin los datos detectados. Los nombres que se pueden escapar están en los [límites](evaluation.md#límites-conocidos).

## 6. Usar un modelo local, con Claude como opción

El modelo principal es `gemma4:e4b`, que corre en Ollama. No tiene costo por uso, los datos no salen del equipo y, con temperatura 0, respondió lo mismo cada vez que se repitió. Una nota toma cerca de 6 segundos en un computador portátil con una tarjeta gráfica de 6 GB.

También se puede usar Claude Haiku 5.5 con una suscripción propia, para quien no tenga un equipo que pueda correr el modelo local. En ese caso el texto, ya sin los datos personales detectados, sale del equipo, y el programa lo avisa. Se usan las mismas instrucciones para ambos.

El resultado que se informa como principal es el del modelo local. Se decidió antes de medir, para no elegir después al que tuviera mejores números.

## 7. Guardar todo en SQLite y no reemplazar corridas anteriores

SQLite evita duplicados y resultados a medias, viene incluido con Python y no requiere instalar un servidor. Con archivos JSON habría que programar esas garantías a mano, y PostgreSQL parecía excesivo para 60 notas, aunque sería lo natural en producción.

Cada evaluación crea una corrida nueva, incluso si las notas ya se habían procesado. Es necesario para comparar estrategias y para comprobar si el modelo responde igual al repetir.

## 8. Medir pacientes bien clasificados, con condiciones obligatorias

La métrica principal es cuántas de las 30 notas oficiales quedan con el resultado correcto, y solo se considera si no se descartó a ningún candidato. Se entiende sin explicación y permite comparar nota por nota.

Se evaluaron otras formas más conocidas de resumir los aciertos, como F1, kappa y MCC. El problema es que un sistema que descarta a un candidato, que es justamente lo que está prohibido, puede obtener en ellas un puntaje mejor que otro que no descarta a nadie. Un costo ponderado por tipo de error sería más preciso, pero los pesos los tendría que definir el equipo del estudio.

La búsqueda de palabras clave pasa por las mismas etapas que el asistente, para que la diferencia se deba solo a cómo cada uno obtiene los datos.

## Otras decisiones

- **Los avisos usan una plantilla,** y no los redacta un modelo. El texto es menos natural, pero se pudo comprobar que cabe en 60 palabras con todas las combinaciones de resultados.
- **El sistema se usa por comandos.** Los requisitos aceptan un notebook, comandos o una API. La app web se agregó después y es opcional.
- **Las instrucciones del modelo están en español,** igual que las notas y los criterios, para poder compararlas con el texto original. Los estudios revisados muestran poca diferencia entre idiomas.
- **No hay control de acceso.** Los requisitos no lo piden, y simularlo daría una idea equivocada de protección. Sería indispensable en un uso real.
