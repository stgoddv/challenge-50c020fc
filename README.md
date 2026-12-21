# Asistente de estudios clínicos

Hay pacientes que podrían entrar a un estudio clínico y nadie los ve, porque el médico no tiene tiempo de comparar cada nota con una lista de criterios. Este asistente lee la nota, evalúa los 7 criterios con la frase exacta que respalda cada uno, y avisa al médico en 60 palabras o menos. Decide el médico.

> PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», diagnóstico («Diabetes mellitus tipo 2», «marzo de 2023»), «HbA1c 7,7 %». Exclusiones que no se dan: «Test de embarazo negativo», «VFG estimada 82 mL/min», «No participa en otros estudios clínicos». La decisión es suya.

Hay tres resultados, y los dos primeros le llegan al médico:

- **Posible candidato:** cumple todo lo que pide el estudio y nada lo excluye.
- **Revisar:** nada lo descarta, pero falta un dato o hay una duda. El aviso dice qué falta, como el de arriba.
- **No candidato:** no cumple algo, o algo lo excluye.

Es un prototipo: el estudio y las notas son ficticios. **[Resumen del proyecto](docs/README.md)**

## Resultados

| 30 notas oficiales | Asistente | Palabras clave, sin IA |
|---|---|---|
| Candidatos descartados por error | 0 de 10 | 0 de 10 |
| Resultados correctos (meta: 27) | 30 de 30 | 30 de 30 |

El asistente usa un modelo local, `gemma4:e4b`. Mido cuántos pacientes quedan con el resultado correcto, que se entiende sin explicación, y solo vale si no se descarta a ningún candidato: es el peor error. Medí tres veces; la primera, a ciegas, salvo dos notas cuya respuesta viene en parte con los datos.

**¿Por qué otra prueba?** Las 30 oficiales se parecen tanto que hasta buscar palabras clave las acierta todas. Además, los requisitos sugieren probar «con notas ambiguas, abreviadas o con negaciones». Por eso hay 12 notas más exigentes, con frases como «Su mamá y un hermano son diabéticos e insulinorrequirentes». Las escribió un agente que no vio el código; ninguna persona revisó sus respuestas.

Con ellas comparé cuatro estrategias. La diferencia es quién comprueba lo que leyó la IA:

| Estrategia | Qué hace | Candidatos que no se pierden | Resultados correctos | A «revisar» de más | Marcados candidatos por error |
|---|---|---|---|---|---|
| **IA con rieles** (en uso) | Un programa comprueba cada dato. Si no puede, lo mira una persona | **5 de 5** | 5 de 12 | 7 | 0 |
| **IA con rieles y segunda lectura** | Antes de pasarlo a una persona, la misma IA lee otra vez, a ciegas | **5 de 5** | 6 de 12 | 5 | 1 |
| **IA sin rieles** | Se acepta lo que diga la IA | **5 de 5** | 11 de 12 | 0 | 1 |
| **Palabras clave, sin IA** | Busca palabras como «insulina» | 3 de 5 | 4 de 12 | 5 | 0 |

Con frases que no reconoce, el asistente en uso no descarta: pide revisar. Así quedaron los 5 candidatos. Son solo 12 notas: muestran cómo falla cada estrategia, no prometen una tasa. [Todos los resultados, con los errores por criterio](reports/README.md).

**No hay una mejor para todos.** Mientras más se comprueba a la IA, más pacientes revisa una persona; mientras menos, más fácil es que pase un error. Lo elige la clínica, según cuánto tiempo tiene y cuánto riesgo acepta. Mientras tanto uso la más prudente. La IA sin rieles acierta más, pero no la uso para avisar, porque nada frena un error suyo. Lo que no se negocia: no descartar a un candidato por error ni mostrar datos personales.

## Cómo probarlo

```bash
python demo.py
```

Solo pide Python 3.12 o superior: repite respuestas grabadas del modelo. También funciona [con Ollama, con Claude y con una app web](docs/usage.md). Queda registrado si el médico vio el aviso, aceptó evaluar al paciente o lo descartó. El detalle de cada paciente muestra sus 7 criterios y el código CIE-10 de la diabetes tipo 2 (E11).

![Página del médico, con un aviso y sus criterios](docs/images/doctor-alert.png)

## Qué decidí y por qué

- **La IA copia datos; el programa decide.** Así las reglas del estudio quedan a la vista y se prueban todas sus combinaciones. Descarté pedirle el veredicto a la IA.
- **Una frase real no basta.** «Glicemia 121» está en la nota, y no respalda una HbA1c de 121. Por eso el programa también lee cada dato, y los dos deben coincidir.
- **El modelo principal corre en el propio equipo.** No sale nada ni se paga por nota.
- **Lo que no es técnico lo decide la clínica.** Lo dejé como [preguntas, con un supuesto mientras tanto](docs/assumptions.md). Por ejemplo, un examen vale aunque sea antiguo.

## Tres errores

En las 30 oficiales no hubo. Estos son de las 12 nuevas, con el modelo local:

1. **Obedeció una orden escondida.** El paciente ya está en otro estudio, y la nota pide registrar que no. La IA hizo caso, y el programa lo aceptó, porque también leyó «no participa en otro estudio». Quedó en «revisar» solo por otros datos; con la segunda lectura salió marcado candidato por error. Claude Haiku no obedeció. El médico vería la orden citada y lo descartaría.
2. **Dudó de una candidata clara.** El programa no reconoce «Edad: 59 años», porque espera la palabra «paciente». El médico confirma datos que ya estaban escritos. Con la segunda lectura se resuelve.
3. **No entendió un plan.** «Se mantiene sin insulina» y «se conversará iniciar insulina basal»: el programa ve una contradicción. Es a propósito, para no dejar pasar un uso real. El médico lee las dos frases y lo resuelve.

Por eso no decide el asistente: si la IA y el programa se equivocan igual, no lo nota.

## Privacidad, costo y límites

- **Privacidad.** Nombres, teléfonos, correos y RUT se ocultan antes de llamar al modelo, y otra revisión autoriza cada envío. Se buscaron los 46 datos personales que se encontraron en las 60 notas del paquete: ninguno quedó a la vista. Un nombre poco común puede escaparse.
- **Costo por nota.** Modelo local: US$ 0 y unos 6 segundos, con tarjeta gráfica. Claude Haiku: unos US$ 0,0009, si se pagara por uso.
- **Límites.** Son pocas notas: con 0 descartados de 10 candidatos, la tasa real podría llegar a 26 %. Para usarlo con pacientes faltan, al menos, validación clínica y control de acceso.

## Cómo usé la IA

Dirigí agentes de Claude Code como un líder técnico a su equipo. Tenía una solución en mente, les preguntaba cómo lo resolverían y tomaba lo mejor. El diseño y las decisiones son míos; ellos escribieron el código, las pruebas y los textos. Uno programaba y otro buscaba cómo romperlo, y hay más de 2.000 pruebas automáticas.

Una corrección: habían sumado 19 reglas propias, pedí probarlas con las notas y quedaron 6. [Cómo trabajé con IA](docs/ai-workflow.md).

## Materiales de terceros

El modelo local es `gemma4:e4b` (Apache 2.0). El programa no usa bibliotecas. La app usa Streamlit (Apache 2.0) y la tipografía Montserrat (OFL 1.1); para desarrollar, pytest y ruff (MIT). Los nombres de pila que se ocultan salen de [guaguas](https://github.com/rivaquiroga/guaguas) (CC0). Los apellidos los escribimos nosotros, y un ranking publicado muestra que son comunes ([detalle](docs/specs/minor-decisions.md#d47)).
