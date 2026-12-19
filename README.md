# Asistente de estudios clínicos (EST-01)

Lee una nota clínica ficticia, evalúa los criterios del estudio EST-01 con la frase exacta que los respalda y avisa al médico cuando el paciente podría ser candidato. La decisión siempre
es del médico.

> En construcción: el diseño está listo y todavía no hay código de la solución.

## Documentación

- **[Índice](docs/README.md),** en orden de lectura. Para empezar: [diseño](docs/design.md) y [decisiones](docs/decisions.md).
- Lo que los requisitos no dicen, como si puede entrar alguien que suspendió la insulina, está en [supuestos](docs/assumptions.md), con la pregunta y a quién se le haría.

## Cómo correr las pruebas

```bash
uv sync
uv run pytest
```
