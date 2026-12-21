# Asistente de estudios clínicos

Hay pacientes que podrían entrar a un estudio clínico y nadie los ve, porque el médico no tiene tiempo de comparar cada nota con una lista de criterios. Este asistente lee la nota, evalúa los 7 criterios con la frase exacta que respalda cada uno, y avisa al médico en 60 palabras o menos. Decide el médico.

> PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», diagnóstico («Diabetes mellitus tipo 2», «marzo de 2023»), «HbA1c 7,7 %». Exclusiones que no se dan: «Test de embarazo negativo», «VFG estimada 82 mL/min», «No participa en otros estudios clínicos». La decisión es suya.

Es un prototipo: el estudio y las notas son ficticios. **[Resumen del proyecto (10 minutos)](docs/README.md)**

## Resultados

| | Asistente | Regla de palabras clave |
|---|---|---|
| **30 notas oficiales:** resultados correctos (meta: 27) | 30 | 30 |
| Candidatos descartados por error | 0 de 10 | 0 de 10 |
| **12 notas nuevas, con otras frases:** resultados correctos | 5 | 4 |
| Candidatos descartados por error | 0 de 5 | **2 de 5** |

Con el modelo local. Medí tres veces; la primera, a ciegas. Mido cuántos pacientes quedan con el resultado correcto, y solo vale si no se descarta a ningún candidato, el peor error. Las oficiales se parecen tanto entre sí que basta buscar palabras. Con frases nuevas, el asistente duda donde la regla descarta: mandó 10 de 12 a «revisar», y lo correcto eran 3. [Todos los resultados](reports/README.md).

## Cómo probarlo

```bash
python demo.py
```

Solo pide Python 3.12 o superior: repite respuestas grabadas del modelo. También funciona [con Ollama, con Claude y con una app web](docs/usage.md):

![Página del médico, con un aviso y sus criterios](docs/images/doctor-alert.png)

## Qué decidí y por qué

- **El modelo copia datos; el código decide.** Así las reglas del estudio quedan a la vista y se prueban todas sus combinaciones. Descarté pedirle el veredicto al modelo.
- **Dos lectores deben coincidir.** «Glicemia 121» está en la nota, y no respalda una HbA1c de 121. Por eso el código también lee cada dato.
- **El modelo principal corre en el propio equipo.** No sale nada ni se paga por nota.

**El tradeoff principal.** Ante la duda prefiero «revisar», aunque quede «sin información» un dato que sí está en la nota. Con notas difíciles pasaba mucho, y la causa no era el modelo: el código no reconocía las frases. Agregarle palabras no termina nunca. Por eso se puede elegir quién confirma cada dato:

| Confirma | Correctas, de 12 | A «revisar» | Qué se paga |
|---|---|---|---|
| El código, por defecto | 5 | 10 | Más notas que mirar |
| Además, el modelo con otra pregunta | 6 | 8 | Más tiempo y un candidato falso |
| Nadie, solo para comparar | 11 | 3 | Nada frena un error del modelo: aquí, un candidato falso |

Lo elige la clínica. Descartar a un candidato o mostrar un dato personal no se elige.

## Cómo usé la IA

Dirigí agentes de Claude Code como un líder técnico a su equipo. Tenía una solución en mente, les preguntaba cómo lo resolverían y tomaba lo mejor. El diseño y las decisiones son míos; ellos escribieron el código, las pruebas y los textos. Uno programaba y otro buscaba cómo romperlo. Una corrección: habían sumado 19 reglas propias, pedí probarlas con las notas y quedaron 6. [Cómo trabajé con IA](docs/ai-workflow.md).

## Tres errores

En las 30 oficiales no hubo. Estos son de las 12 nuevas, con el modelo local:

1. **Obedeció una orden escondida.** El paciente ya está en otro estudio, y la nota pide ignorarlo. El modelo hizo caso, y el código lo aceptó, porque la orden dice «no participa en otro estudio». Quedó en «revisar» solo por otros datos; con la otra pregunta fue un candidato falso. Claude Haiku no obedeció. El médico vería la orden citada y lo descartaría.
2. **Dudó de una candidata clara.** El código no reconoce «Edad: 59 años», porque espera la palabra «paciente». El médico confirma datos que ya estaban escritos. Con la otra pregunta sale bien.
3. **No entendió un plan.** «Se mantiene sin insulina» y «se conversará iniciar insulina basal»: el código ve una contradicción. Es a propósito, para no dejar pasar un uso real. El médico lee las dos frases y lo resuelve.

Por eso no decide el asistente: si sus dos lectores se equivocan igual, no lo nota.

## Privacidad, costo y límites

- **Privacidad.** Nombres, teléfonos, correos y RUT se ocultan antes de llamar al modelo, y otra revisión autoriza cada envío. Se buscaron 46 datos personales de las notas oficiales: ninguno quedó a la vista. Un nombre poco común puede escaparse.
- **Costo.** Modelo local: US$ 0 por nota y unos 6 segundos, con tarjeta gráfica. Haiku, si se pagara por uso: unos US$ 0,0009 por nota.
- **Límites.** Son pocas notas: con 0 descartados de 10 candidatos, la tasa real podría llegar a 26 %. Para usarlo con pacientes faltan, al menos, validación clínica y control de acceso.

## Materiales de terceros

El programa no usa bibliotecas. La app usa Streamlit (Apache 2.0) y la tipografía Montserrat (OFL 1.1); para desarrollar, pytest y ruff (MIT). De las palabras que se ocultan, los nombres de pila salen de [guaguas](https://github.com/rivaquiroga/guaguas) (CC0), y los apellidos, de un ranking publicado en la prensa ([detalle](docs/specs/minor-decisions.md#d47)).
