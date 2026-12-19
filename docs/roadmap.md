# Roadmap

Lo que sigue después del MVP: las etapas 4 y 5 del [plan de construcción](specs/build-plan.md).

## 4. Mejoras opcionales

Ninguna cambia los resultados ya medidos. Tras cada una se repite la corrida con la grabación, y debe dar lo mismo.

| Orden | Mejora | Por qué en ese lugar |
|---|---|---|
| 1 | Publicar las reglas de trabajo con agentes, en un `AGENTS.md`. Por confirmar; mientras tanto, git lo ignora | Muestra cómo se trabajó, y no toca código |
| 2 | API local sobre los mismos flujos | Muestra que la separación funciona |
| 3 | Volver a revisar el aviso al guardarlo | Llama a una función que ya existe. Protege si alguien cambia la plantilla |
| 4 | Lista cerrada de motivos al descartar un aviso | Permite aprender en qué se equivoca el sistema |
| 5 | Comparar con otro modelo, como `qwen3.5:4b` | Dice si el resultado depende de ese modelo |

**Ya incluidos en el MVP, aunque son opcionales en los requisitos:** código CIE-10 `E11`, errores por criterio, probar con notas ambiguas, abreviadas o con negaciones, funcionar sin servicios pagados, y validar el sexo con los
códigos oficiales.

## 5. Camino a producción

Se describe, no se construye.

| Tema | Qué haría falta |
|---|---|
| Entrada | Conexión con la ficha clínica, con control de acceso a las notas originales; varias notas por paciente; notas que se corrigen después; registro del origen y límite al largo del texto |
| Ejecución | Una cola por nota, con una lista de fallidas que lleva solo el `nota_id`. Procesar de a pocas para respetar la cuota del proveedor. Límites de uso y de gasto. Saltar una nota si no cambió el texto, el modelo, las instrucciones ni las reglas |
| Modelo | Bedrock o un servidor propio, con retención y uso de datos acordados. Un proveedor de respaldo, medido antes: si responde otro modelo, la evaluación ya no describe lo que se usa |
| Acceso | Login y roles, para que cada médico vea solo a sus pacientes, y registro de quién vio qué |
| Datos | PostgreSQL con tablas casi iguales, cifrado y plazo de borrado. Vigilar el almacenamiento por si alguien guarda notas sin ocultar: un servicio como Amazon Macie detecta y avisa, pero no oculta |
| Privacidad | Ocultar también direcciones, previsión, empleador y número de ficha. Un modelo local que revise una muestra de los textos ya ocultados. Cruzar con los datos de la ficha |
| Avisos | Envío al médico apenas se guarda un resultado, aviso que reemplaza a otro si la nota se vuelve a evaluar, «visto» al abrir una pantalla, y cuál corrida es la vigente |
| Monitoreo | Qué se miraría en uso real: tasa de «revisar», citas rechazadas, fallas del modelo, descartes revisados por una persona y tiempo por nota |
| Calidad | **Una persona revisa una muestra de los «no candidato»:** en uso real nadie ve un descarte falso, así que es la más importante. Medición periódica con su tabla, costo ponderado con pesos acordados con el equipo del estudio, y validación por alguien clínico |
