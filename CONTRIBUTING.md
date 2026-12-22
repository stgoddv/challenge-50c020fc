# Cómo desarrollar sobre este proyecto

Esta guía es para quien quiera modificar el código. Para entender primero qué hace el sistema, conviene leer el [README](README.md) y la [arquitectura](docs/architecture.md).

## Preparar el entorno

Se necesita [uv](https://docs.astral.sh/uv/), que instala Python y las dependencias la primera vez.

```bash
uv sync
git config core.hooksPath .githooks
```

El segundo comando activa un hook que rechaza las subidas directas a `main`.

## Pruebas

```bash
uv run pytest
uv run --group webapp pytest webapp/tests
uv run ruff check
uv run ruff format --check
```

Para correr solo algunas: `uv run pytest tests/test_alerts.py`. Cada documento de `docs/implementation/` termina con las suyas.

Las pruebas no usan un modelo ni la red. La CI ejecuta lo mismo en cada pull request, corre `demo.py` y busca secretos y dependencias con fallas conocidas.

En el resumen aparecen algunas pruebas como `xfailed`. Son datos personales que las reglas no pueden detectar y que están declarados como límite.

## Dónde está cada cosa

| Para cambiar | Leer | Código en `src/trial_screening/` |
|---|---|---|
| Cómo se ejecuta una corrida, los errores o la base de datos | [El recorrido de una evaluación](docs/implementation/evaluation-flow.md) | `screening.py`, `storage.py`, `notes/` |
| Qué datos personales se ocultan | [Ocultamiento](docs/implementation/privacy.md) | `privacy/` |
| Las instrucciones, el modelo o las grabaciones | [Extracción](docs/implementation/extraction.md) | `assistant/` |
| Qué se acepta de lo que dice el modelo | [Verificación](docs/implementation/verification.md) | `assistant/`, `keyword_rule.py` |
| Un criterio o un límite del estudio | [Criterios y clasificación](docs/implementation/study-rules.md) | `eligibility.py`, `study/` |
| Los avisos, las consultas, los comandos o la app web | [Flujos de usuario](docs/implementation/user-flows.md) | `alerts.py`, `queries.py`, `cli.py`, y `webapp/` |
| Las métricas y los reportes | [Medición](docs/implementation/measurement.md) | `measurement/` |

En `assistant/`, `measurement/`, `notes/` y `privacy/`, el `__init__.py` indica en qué orden leer los archivos.

## Lo que conviene saber antes de cambiar algo

**Las 30 notas con respuesta oficial no se leen.** Sirven solo para medir. Si influyen en el desarrollo, la medición deja de tener valor. Para probar están las otras 30 notas del paquete y las [notas propias](data/trap-cases/README.md).

**Las grabaciones se invalidan con facilidad.** Un cambio en las instrucciones, en el orden de algunas listas o en el texto que se oculta obliga a consultar otra vez a los modelos. [Aquí está el detalle](docs/implementation/extraction.md#cuándo-deja-de-servir-una-grabación).

**La salida de la demo está publicada.** Si cambia un aviso, una explicación o una tabla de medición, `test_demo.py` falla hasta guardar otra vez la salida de `demo.py` en `reports/salida-demo.txt`.

**Hay código repetido a propósito.** No conviene unificarlo:

| Qué se repite | Por qué |
|---|---|
| El corte de frases, en `assistant/mentions.py` y `keyword_rule.py` | Las palabras clave son la base de comparación y no deben cambiar con el asistente |
| Los patrones de datos personales, en `privacy/redaction.py`, `privacy/review.py` y `measurement/checks.py` | Si compartieran las reglas, fallarían en los mismos casos |
| Los textos del aviso, en `alerts.py` y `measurement/alert_checks.py` | La medición no debe comprobarse con el mismo código que evalúa |
| Los valores permitidos, en `domain.py` y en el SQL de `storage.py` | La base también los controla |

**Los errores no repiten lo que recibieron.** Podrían contener parte de una nota, así que llevan solo un código.

## Proponer un cambio

- Cada tarea va en su rama, creada desde `main`, con nombres como `feat/note-redaction` o `fix/missing-hba1c`.
- El código, los commits y los pull requests se escriben en inglés. La documentación y los textos para el usuario, en español.
- Los commits siguen [Conventional Commits](https://www.conventionalcommits.org/).
- Una regla nueva lleva su prueba, y se agrega cuando un requisito o un caso real la pide.
- Si cambia el comportamiento, el documento que lo describe se actualiza en el mismo pull request.
