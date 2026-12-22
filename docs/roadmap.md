# Roadmap

Lo que sigue después de la primera versión. La numeración continúa la del [plan de construcción](specs/build-plan.md): son sus etapas 4 y 5.

## 4. Mejoras opcionales

Ninguna cambia los resultados ya medidos. Tras cada una se evalúa otra vez con las respuestas ya grabadas del modelo, y debe dar lo mismo.

| Orden | Mejora | Por qué en ese lugar |
|---|---|---|
| 1 | API local sobre los mismos flujos | Muestra que la separación funciona |
| 2 | Volver a revisar el aviso al guardarlo | Llama a una función que ya existe. Protege si alguien cambia la plantilla |
| 3 | Lista cerrada de motivos al descartar un aviso | Permite aprender en qué se equivoca el sistema |
| 4 | Comparar con otro modelo, como `qwen3.5:4b` | Dice si el resultado depende de ese modelo |

**Ya incluidos, aunque son opcionales en los requisitos:** código CIE-10 `E11`, errores por criterio, probar con notas ambiguas, abreviadas o con negaciones, funcionar sin servicios pagados, y validar el sexo con los
códigos oficiales.

## 5. Camino a producción

Se describe, no se construye.

| Tema | Qué haría falta |
|---|---|
| Entrada | Conexión con la ficha clínica, con control de acceso a las notas originales; varias notas por paciente; notas que se corrigen después; registro del origen y límite al largo del texto |
| Ejecución | Una cola que procese las notas de a pocas, para respetar la cuota del proveedor. Si una falla, se anota solo su código, sin el texto. Límites de uso y de gasto. Saltar una nota si no cambió el texto, el modelo, las instrucciones ni las reglas |
| Modelo | Bedrock o un servidor propio, con retención y uso de datos acordados. Un proveedor de respaldo, medido antes: si responde otro modelo, la evaluación ya no describe lo que se usa |
| Acceso | Login y roles, para que cada médico vea solo a sus pacientes, y registro de quién vio qué |
| Datos | PostgreSQL con tablas casi iguales, cifrado y plazo de borrado. Vigilar el almacenamiento por si alguien guarda notas sin ocultar: un servicio como Amazon Macie avisa, pero no las oculta |
| Privacidad | Ocultar también direcciones, previsión, empleador y número de ficha. Un modelo local que revise una muestra de los textos ya ocultados. Cruzar con los datos de la ficha |
| Avisos | Envío al médico apenas se guarda un resultado, aviso que reemplaza a otro si la nota se vuelve a evaluar, y cuál corrida es la vigente |
| Monitoreo | Qué se miraría en uso real: tasa de «revisar», citas rechazadas, fallas del modelo, descartes revisados por una persona y tiempo por nota |
| Calidad | **Una persona revisa una muestra de los «no candidato»:** en uso real nadie ve un descarte falso, así que es la más importante. Medir cada cierto tiempo y mostrar la tabla, dar un peso a cada tipo de error, acordado con el equipo del estudio, y validación por alguien clínico |
