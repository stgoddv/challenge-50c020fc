# Asistente de estudios clínicos (EST-01)

Lee una nota clínica ficticia, evalúa los criterios del estudio EST-01 con la frase exacta que los respalda y avisa al médico cuando el paciente podría ser candidato. La decisión siempre
es del médico.

> En construcción: las notas se evalúan y se miden de principio a fin con una regla simple de palabras clave, que servirá de comparación. También está programada la verificación de lo que responda un modelo de
> lenguaje, pero el comando todavía no la usa: falta conectar el modelo. Faltan además los avisos al médico y las consultas. La medición con las respuestas oficiales se hace al final, con todo congelado, y todavía no
> hay resultados.

## Documentación

- **[Índice](docs/README.md),** en orden de lectura. Para empezar: [diseño](docs/design.md) y [decisiones](docs/decisions.md).
- Lo que los requisitos no dicen, como qué cuenta como duda, está en [supuestos](docs/assumptions.md), con la pregunta y a quién se le haría.

## Cómo evaluar las notas

Con [uv](https://docs.astral.sh/uv/) 0.13.12 o superior, desde la carpeta del proyecto:

```bash
uv run trial-screening evaluate --notes unlabeled --evaluator keyword_rule
```

```text
Corrida 1, regla simple: 30 notas evaluadas y 0 no procesadas.
```

Cada corrida se guarda en `output/results.db`, con los 7 criterios de cada nota, su cita y el resultado. Las 30 notas con respuesta oficial se reservan para medir, por eso el ejemplo usa las que no la tienen. También se
puede:

- evaluar un archivo propio, con `--own-notes data/trap-cases/adjustment-notes.toml` en lugar de `--notes`;
- ver cuántas notas traen datos personales, sin evaluar ni guardar nada, con `--count-only` en lugar de `--evaluator`.

## Cómo medir una corrida

```bash
uv run trial-screening measure --run 1
```

Compara la corrida con las respuestas esperadas y muestra un reporte en Markdown: cuántos resultados son correctos, qué condiciones se cumplen y cada error, del más grave al menos grave. También se puede:

- ver qué corridas hay, con `measure` sin indicar ninguna;
- mostrar al lado una corrida de la regla simple, con `--compare-with 2`;
- guardar el reporte en un archivo nuevo, con `--report ARCHIVO`. La carpeta debe existir.

Por ahora compara solo con respuestas nuestras: las de las 30 notas sin respuesta oficial y las de los casos propios. Con esas notas se construyó el sistema, así que sirven para encontrar errores y no para decir cuánto acierta. Las
oficiales se habilitan [justo antes de congelar](docs/design/minor-decisions.md#d123).

## Cómo correr las pruebas

```bash
uv run pytest
```

Para contribuir, activar una vez el hook que rechaza las subidas directas a `main`:

```bash
git config core.hooksPath .githooks
```

Las mismas pruebas, el linter, el formato y la búsqueda de secretos y de dependencias con fallas conocidas corren en cada pull request.
