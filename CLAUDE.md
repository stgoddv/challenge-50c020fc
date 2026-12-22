# Asistente de estudios clínicos (EST-01)

Lee una nota clínica ficticia en español, evalúa los 7 criterios del estudio EST-01 con cita literal, clasifica al paciente (posible candidato, no candidato o revisar) y arma un aviso al médico.
**Decide el médico.**

Este archivo dice cómo trabajan los agentes en este repositorio. Para entender el proyecto, empezar por el [README](README.md) y la [arquitectura](docs/architecture.md).

## Forma de trabajo

- Avanzar paso a paso. El diseño se conversa antes de implementar, y no se empieza una etapa sin que la persona a cargo lo pida.
- Leer [docs/requirements.md](docs/requirements.md) antes de cualquier tarea: trae las reglas, los valores de cada criterio y los casos fáciles de errar.
- **Las reglas clínicas salen de los requisitos y de los criterios del estudio,** no de nosotros. Un caso nuevo se agrega solo con la frase que lo pide; si el texto no responde, es «sin información» o «revisar», y no una regla propia.
- No inventar requisitos. Lo que no está ahí se agrega solo si resuelve un vacío real, y se marca como supuesto o como decisión. Ante la duda, lo más simple, o preguntar.
- **Las reglas se agregan cuando los datos las piden, no cuando se nos ocurren.** Se anticipa solo lo que pide un requisito, o un daño grave (descartar mal a alguien, mostrar un dato personal) si se puede describir cómo ocurriría.
  Y anticipar es escribir la prueba: la regla se agrega si la prueba falla.
- **El código y la especificación dicen lo mismo.** Una regla que sale de `docs/` sale también del código y de sus pruebas, en el mismo PR, y al revés.
- Decir de dónde sale cada cosa: un requisito, una fuente, una medición o una idea propia.
- **Para decidir:** comparar con los requisitos. Con un solo arreglo razonable, se aplica. Si no, se comparan cinco opciones y se parte por la mejor, o por la más simple que cumple y con una meta
  escrita para saber cuándo subir. Datos antes que intuición.

## Notas etiquetadas: no contaminar la medición

Las 30 notas con respuesta oficial sirven **solo para medir**. Si influyen en el desarrollo, la medición no vale.

- No se leen, tampoco ahora que ya se midió: si alguien ajusta el sistema con ellas, dejan de servir para medir el cambio. No abrir `data/official/etiquetas.csv` fila por fila ni leer las notas etiquetadas. Tampoco mostrar `notas_clinicas.csv` completo, porque las incluye.
- Se separan por código (`nota_id` presente en `etiquetas.csv`). Se desarrolla con las otras 30 y con casos propios. Vale también para la regla simple y para los subagentes.
- Excepción declarada: `ejemplos_aceptacion.json` publica la respuesta de NOTA-025 y NOTA-028.
- La lista de datos personales con que se comprueba CA3 la hizo **el modelo local**, después de las corridas de la primera medición. Un agente no lee esas notas para hacerla, y la lista no se publica.
- La primera medición, a ciegas, ya se hizo. Las posteriores van aparte, con todo congelado y diciendo qué cambió. Los resultados están en [reports/README.md](reports/README.md).
- Para comprobar un cambio con frases nuevas hacen falta notas nuevas: las que ya se corrieron no sirven dos veces ([casos propios](data/trap-cases/README.md)).

## Flujo de cada tarea

Los pasos no son fijos: se eligen según el problema. Lo único que siempre va es una rama, pruebas si hay código, CI y la aprobación de una persona.

**Cuatro preguntas para decidir cuánto hacer:**

1. **¿Cuánto daña si sale mal?** Descartar a un candidato o filtrar un dato personal es lo más grave.
2. **¿Se notaría solo?** Un número creíble pero falso es peor que un error que detiene el programa.
3. **¿Qué tan caro es deshacerlo?** Un formato que usan varias partes cuesta más que un nombre.
4. **¿Cuánto no sabemos?** Lo que hoy estaríamos adivinando.

| Paso | Se incluye si |
|---|---|
| Investigar | Hay algo que no sabemos **y** la respuesta cambiaría la decisión |
| Spike | No sabemos si funciona, y probarlo es más barato que discutirlo |
| Conversarlo con la persona a cargo | Es caro de deshacer, o cambia la arquitectura, el flujo o una decisión suya |
| Plan escrito | Hay varias partes que deben calzar |
| Revisar el plan | Daña mucho **y** es caro de deshacer |
| Repartir entre agentes | Las partes son independientes, y el formato que comparten ya está fijado. Cada una en su worktree |
| Revisar el resultado | Daña, y las pruebas solas no lo notarían. Lo hace un agente que no lo escribió |

**Profundidad:** sube con el daño y con lo difícil que sea notarlo. Baja: se hace directo, con pruebas. Media: plan corto y una revisión. Alta: plan revisado, casos límite y hasta dos vueltas de revisión. Son de profundidad alta
ocultar datos, lo que se envía al modelo, verificar citas, decidir y medir. Se para cuando el paso siguiente ya no cambiaría lo que se va a hacer.

**En lo delicado, quien programa no escribe las pruebas ni las notas que miden su trabajo.** Las escribe otro, a partir de los requisitos y sin ver el código, con la respuesta esperada anotada antes de correr nada. Después, un tercero intenta romperlo. Quien entendió mal una regla escribe el error y también la prueba que lo confirma.

Al empezar se dice qué pasos van y cuáles no, con el motivo en una línea.

**Reglas fijas para los agentes**

- Nunca commit ni push directo a `main`, ni aprobar o hacer merge de un PR.
- No leer ni mostrar secretos (`.env`, claves, credenciales). Si hace falta uno, lo configura una persona.
- No debilitar ni borrar tests, ni relajar la CI, para que algo pase.
- Nada personal, ni claves, ni rutas locales en el código, los documentos, los commits o los PR. El historial también cuenta: si algo se coló, avisar antes de seguir, no taparlo con otro commit.

## Subagentes

La calidad va antes que el ahorro de tokens, y el esfuerzo extra va a pensar, revisar y probar mejor, no a construir más.

| Nivel del modelo | Para qué |
|---|---|
| El más capaz | Diseño, investigación, lógica delicada (verificación, decisión, privacidad) y revisión a fondo |
| Intermedio | Trabajo mecánico: refactors repetitivos, tablas, inventarios |
| Liviano | Búsquedas y consultas triviales |

- La sesión principal escribe el encargo, comprueba el resultado y lo presenta. Lo que se resuelve en un par de llamadas se hace directo.
- El encargo a un revisor es neutral: no dice qué opción se prefiere.
- Todo encargo incluye la regla de las notas etiquetadas.

## Revisiones

Valen para código, documentos y diseño. Cada hallazgo trae un ejemplo concreto de qué sale mal; sin ejemplo, es `low`.

| Nivel | Qué es | Qué se hace |
|---|---|---|
| critical | Incumple un requisito, puede descartar mal a un candidato o expone un dato personal | Se corrige |
| high | Da un resultado incorrecto, o impide construir o medir | Se corrige |
| medium | Contradicción, hueco o ambigüedad que obligaría a adivinar | Se corrige |
| low-fix | Menor, pero barato de corregir ahora **o** caro de cambiar después | Se corrige |
| low | Preferencia o mejora sin consecuencia clara | Se anota |

- Se comprueba antes de corregir: el revisor también se equivoca. Lo que no es cierto se descarta, y se anota por qué.
- Máximo dos vueltas. La segunda, solo si la primera trajo algo `critical` o `high`, y mira solo lo corregido. Si aparece otro, se conversa en vez de lanzar una tercera.
- Lo cierto que quede sin corregir se dice en el PR. Si puede descartar mal a alguien, marcarlo candidato por error o mostrar un dato personal, va también a los [límites conocidos](docs/evaluation.md#límites-conocidos).

## Estilo de código

- **Idioma:** todo el código en inglés (identificadores, docstrings, comentarios, logs, tests, commits y PR). En español, lo que lee el usuario final (aviso al médico, reportes, documentación) y los valores oficiales
  (`cumple`, `sin_info`...), traducidos a enums en inglés al leer y escribir. **Excepción:** las instrucciones y los ejemplos para el modelo van en español y en su propio archivo, porque las notas y los criterios lo
  están. Los nombres de campos y estados, en inglés.
- **Simple y autodocumentado:** quien abre un archivo por primera vez debe entenderlo sin ayuda. Funciones cortas con una sola responsabilidad y nombres que digan qué hacen. Entre una solución ingeniosa y una obvia,
  la obvia.
- **Docstrings** de una línea en módulos, clases y funciones. **Comentarios** solo para explicar el porqué.
- **SOLID y DRY sin fanatismo:** nada de abstracciones de un solo uso, y patrones de diseño solo ante un problema real. Una repetición pequeña es mejor que acoplar cosas distintas.
- **Límites y parámetros** en un solo lugar, sin números mágicos repetidos.
- Ante una falla, buscar la causa antes de corregir.

## Git y PR

- Cada tarea sale de `main` en su rama: `<type>/<short-topic>`, por ejemplo `feat/note-redaction`. Los cambios que pida quien aprueba van a la misma rama.
- Commits en inglés, con Conventional Commits: `<type>: <qué hace>`, en imperativo y corto. Un commit, una idea. Cuerpo solo si el porqué no es obvio. Juntar los cambios chicos de una misma idea.
- Un PR tiene un solo propósito. Si es grande, la descripción dice en qué orden leerlo.
- Escribir simple y concreto, sin palabras infladas ni autoelogios. Contar lo que no se ve en el diff. Si algo no se probó o quedó pendiente, decirlo.

| Bien | Mal | Por qué |
|---|---|---|
| `feat: hide phone numbers before calling the model` | `feat: implement comprehensive PII redaction layer` | Dice qué hace, sin adornos |
| `fix: treat a missing HbA1c as unknown` | `fix: address edge case in criteria logic` | Nombra el caso concreto |

Descripción de un PR:

```text
What: one or two sentences about what changes.
Why: the problem it solves.
How I tested it: what was run and what came out.
Docs: what was updated in docs/, or "no changes".
Worth a look: risks, doubts or decisions to review (only if there are any).
```

## Documentos

Los lee una persona que no conoce el proyecto y tiene poco tiempo. Los de `docs/` son para cualquier lector. Los de `docs/implementation/` explican el código a quien lo va a modificar.

**Antes de cambiar una parte del código, leer su documento.** La tabla está en [CONTRIBUTING.md](CONTRIBUTING.md#dónde-está-cada-cosa), junto con el código que se repite a propósito y no se debe unificar.

- **Un documento nuevo, o uno de más de 1.500 palabras, se conversa antes.** Los de `docs/implementation/` tienen un máximo de 700, y una prueba lo comprueba. Si algo no cabe, se resume o se saca lo que menos importa.
- **Qué se escribe:** lo que ayuda a entender el sistema, a usarlo o a cuestionar una decisión. En `docs/implementation/`, solo lo que no se ve abriendo un archivo: cómo se conectan las partes, qué no se debe romper y qué archivos toca un cambio. Se citan archivos y funciones, no líneas, y no se copian valores que ya están en el código. Lo demás va en el código, el commit o el PR.
- **Redacción:** profesional y natural, en frases completas, como se le explicaría a un colega. Sin frases de efecto, sin códigos internos y sin suponer que se leyó otro documento.
- **`docs/` describe lo que existe.** Si cambia una regla, una cifra o una decisión, se actualiza en el mismo PR. Cada dato vive en un solo lugar, salvo el resumen del README.
- Una decisión lleva su motivo y qué se descartó. Si no hay una razón documentada, se declara como criterio nuestro.
- Lo que deja de ser cierto se borra: queda en el historial de git.
