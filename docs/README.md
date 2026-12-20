# Documentación

Dos grupos: lo que se lee para entender el proyecto, y lo que se consulta cuando hace falta el detalle.

## Para leer

En orden de lectura. Con estos cuatro se entiende el proyecto.

1. **[Diseño](design.md).** Cómo funciona, en pocas páginas y con diagramas.
2. **[Decisiones principales](decisions.md).** Las 17 que dan forma al sistema: qué, por qué, qué se descartó y qué cuesta.
3. **[Supuestos](assumptions.md).** Qué preguntaríamos a la clínica, a quién, y qué hacemos mientras no haya respuesta. Incluye los casos límite.
4. **[Roadmap](roadmap.md).** Mejoras y camino a producción.

## Para consultar

El detalle está en [`specs/`](specs/), y lo que se investigó antes de decidir, en [`research/`](research/README.md).

- **[Requisitos](specs/requirements.md).** Qué debe cumplir el sistema, con las reglas, los criterios del estudio y los datos de entrada.
- **[Plan de evaluación](specs/evaluation-plan.md).** Cuándo es lo bastante bueno, escrito antes de medirlo.
- **[Evaluar una nota](specs/evaluate-notes.md).** Los 8 pasos, con sus criterios de aceptación.
- **[Verificar una cita](specs/verification.md).** Cómo se comprueba que una frase respalda un dato: las reglas, con ejemplos, y qué queda abierto.
- **[Avisar al médico](specs/alerts.md).** Cómo se arma el aviso y se registra la respuesta.
- **[Consultar resultados](specs/queries.md).** Las tres vistas.
- **[Medir el asistente](specs/measurement.md).** Cómo se compara con las respuestas esperadas y con la regla simple. Qué dio está en los [reportes](../reports/README.md).
- **[Modelo de datos](specs/data-model.md).** Entidades, tablas y qué no se guarda.
- **[Componentes](specs/components.md).** Las partes del código, sus dependencias y sus garantías.
- **[Decisiones menores](specs/minor-decisions.md).** Los detalles de implementación, en tablas.
- **[Límites conocidos](specs/known-limits.md).** Los límites del método, y lo que sabemos que está incompleto.
- **[Plan de construcción](specs/build-plan.md).** Las etapas, los pasos del MVP y qué dio el ajuste del modelo.
- **[Posibles reglas](specs/possible-rules.md).** Las reglas que se pensaron y no se construyeron, hasta que un caso las pida.
- **[Investigaciones](research/README.md).** Qué se buscó antes de decidir, qué se encontró y qué tan firme es.

## Códigos

Cada dato vive en un solo documento, y los demás lo citan por su código. Los códigos no se reutilizan, y puede haber saltos en la numeración.

| Código | Qué es | Dónde |
|---|---|---|
| R, HU, CA, RF, RNF, P | Reglas, historias, criterios de aceptación, requisitos y preguntas abiertas | [Requisitos](specs/requirements.md) |
| S, L | Supuestos y casos límite | [Supuestos](assumptions.md) |
| D1 a D17 | Decisiones principales | [Decisiones principales](decisions.md) |
| D18 en adelante | Decisiones menores | [Decisiones menores](specs/minor-decisions.md) |
| V | Reglas para verificar una cita | [Verificar una cita](specs/verification.md#las-reglas) |
| U | Límites y metas | [Plan de evaluación](specs/evaluation-plan.md#8-todos-los-límites-en-una-tabla) |
| T | Pendiente de corregir | [Límites conocidos](specs/known-limits.md#pendiente-de-corregir) |
