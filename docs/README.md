# Documentación

En orden de lectura. Con los cuatro primeros se entiende el proyecto; el resto es detalle.

1. **[Requisitos](specs/requirements.md).** Qué debe cumplir el sistema, con las reglas, los criterios del estudio y los datos de entrada.
2. **[Supuestos](assumptions.md).** Qué preguntaríamos a la clínica, a quién, y qué hacemos mientras no haya respuesta. Incluye los casos límite.
3. **[Diseño](design.md).** Cómo funciona, en pocas páginas y con diagramas.
4. **[Decisiones principales](decisions.md).** Las 17 que dan forma al sistema: qué, por qué, qué se descartó y qué cuesta.
5. **[Plan de evaluación](specs/evaluation-plan.md).** Cuándo es lo bastante bueno, escrito antes de medirlo.
6. **[Roadmap](roadmap.md).** Etapas, mejoras y camino a producción.

## El diseño en detalle

7. **[Evaluar una nota](specs/evaluate-notes.md).** Los 8 pasos, con sus criterios de aceptación.
8. **[Verificar una cita](specs/verification.md).** Cómo se comprueba que una frase respalda un dato: las reglas, con ejemplos, y qué queda abierto.
9. **[Avisar al médico](specs/alerts.md).** Cómo se arma el aviso y se registra la respuesta.
10. **[Consultar resultados](specs/queries.md).** Las tres vistas.
11. **[Medir el asistente](specs/measurement.md).** Cómo se compara con las respuestas esperadas y con la regla simple.
12. **[Modelo de datos](specs/data-model.md).** Entidades, tablas y qué no se guarda.
13. **[Componentes](specs/components.md).** Las partes del código, sus dependencias y sus garantías.
14. **[Decisiones menores](specs/minor-decisions.md).** Los detalles de implementación, en tablas.

## Proceso

15. **[Deuda técnica](process/technical-debt.md).** Lo que sabemos que está incompleto.

## Evidencia

16. **[Investigaciones](research/README.md).** Qué se buscó antes de decidir, qué se encontró y qué tan firme es.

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
| T | Deuda técnica | [Deuda técnica](process/technical-debt.md) |
