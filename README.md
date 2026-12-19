# Asistente de estudios clínicos (EST-01)

Lee una nota clínica ficticia, evalúa los criterios del estudio EST-01 con la frase exacta que los respalda y avisa al médico cuando el paciente podría ser candidato. La decisión siempre
es del médico.

> En construcción: el diseño está listo y todavía no hay código de la solución.

## Documentación

- **[Índice](docs/README.md),** en orden de lectura. Para empezar: [diseño](docs/design.md) y [decisiones](docs/decisions.md).
- Lo que los requisitos no dicen, como si puede entrar alguien que suspendió la insulina, está en [supuestos](docs/assumptions.md), con la pregunta y a quién se le haría.

## Cómo correr las pruebas

Con [uv](https://docs.astral.sh/uv/) 0.13.12 o superior:

```bash
uv sync
uv run pytest
```

Para contribuir, activar una vez el hook que rechaza las subidas directas a `main`:

```bash
git config core.hooksPath .githooks
```

Las mismas pruebas, el linter, el formato y la búsqueda de secretos y de dependencias con fallas conocidas corren en cada pull request.
