# Consultar resultados

Muestra lo que ya está guardado, en tres vistas. **Solo lee:** crear avisos y registrar respuestas es de [otro flujo](alerts.md). Cuando un médico abre a un paciente suyo, el comando llama a los dos: muestra el detalle y registra que lo vio.

| Vista | Para quién | Qué responde | Cubre |
|---|---|---|---|
| Mis avisos | Médico | ¿Qué avisos tengo y en qué estado están? | HU1, S5 |
| Detalle de un paciente | Médico y equipo científico | ¿En qué se basó este resultado? | HU2, RF8 |
| Datos que faltan | Equipo científico | ¿Qué datos hay que pedir? | HU3, RF9 |

Los comandos:

```
list-alerts --run 7 --doctor MED-03
show-patient --run 7 --patient PAC-012
show-patient --run 7 --patient PAC-012 --doctor MED-03
list-missing --run 7
```

**No hay control de acceso** ([D83](minor-decisions.md#d83)). «Mis avisos» muestra a cada médico los suyos, pero quién es se declara en el comando y se da por cierto, y el detalle sin
`--doctor` y los datos que faltan no distinguen quién pregunta. Es un límite: login y roles son [camino a producción](../roadmap.md#5-camino-a-producción).

## Reglas comunes a las tres vistas

- **Criterios de aceptación:**
  - indicar la corrida es obligatorio. Sin ella, da un error con las disponibles ([D82](minor-decisions.md#d82));
  - cada vista dice de qué corrida y fecha es, y si la produjo el asistente o la regla simple;
  - no aparecen datos personales, solo códigos y citas (R6, HU4);
  - ningún error repite lo que se escribió ([D69](minor-decisions.md#d69));
  - mostrar no cambia nada de lo guardado, salvo que el médico abra a un paciente suyo: su aviso queda como «visto» ([D148](minor-decisions.md#d148)).
- **Si falla:** si la corrida, el médico o el paciente no están, o un código está mal escrito, lo dice con un código (`run_not_found`, `doctor_not_found`, `patient_not_found`) y no muestra nada más. Si la corrida tiene notas sin
  procesar, lo avisa: de ellas no se guarda el paciente ni el médico, y una podría ser del que falta.
- **Qué no hacen:** no evalúan y no cambian resultados.

## Vista 1. Mis avisos

- **Entra:** la corrida y el médico. **Sale:** sus avisos, cada uno con el código del paciente, el texto, el estado y su fecha.
- **Criterios de aceptación:**
  - muestra todos los avisos de ese médico y ninguno de otro. El paciente se asocia al médico por el `medico_id` de su nota ([S12](../assumptions.md#s12));
  - el texto es el mismo que se guardó, sin cambios;
  - el estado es el vigente: generado, visto, aceptó evaluar o descartó (R7);
  - mostrarlo no lo marca como visto: mirar la lista no es abrir al paciente ([D148](minor-decisions.md#d148));
  - dice cuántos pacientes suyos quedaron como «no candidato», y sus códigos, para que pueda abrir el detalle si algo le extraña. No es un aviso
    ([D86](minor-decisions.md#d86));
  - si no tiene avisos, lo dice. Si todavía no se generan los de la corrida, también;
  - si la corrida tiene notas sin procesar, lo dice, porque alguna podría ser de un paciente suyo.
- **Qué no hace:** no registra la respuesta ni envía nada.
- **Origen:** HU1, R7, S5.

```text
PAC-340. Estado: descartó, 2026-12-19 17:07 UTC
PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», […]

Sin aviso, porque quedaron como «no candidato»: 1 (PAC-304)
```

## Vista 2. Detalle de un paciente

- **Entra:** la corrida, un `PAC-###` y, si lo abre su médico, su `MED-##`. **Sale:** el resultado y los 7 criterios.
- **Criterios de aceptación:**
  - muestra siempre los 7 criterios, con su valor oficial y una explicación: «Uso de insulina (exclusión): cumple. Usa insulina, así que queda fuera del estudio» (R2, HU2,
    [D88](minor-decisions.md#d88));
  - cada criterio `cumple` o `no_cumple` lleva la frase completa de la nota. Si esa frase trae un dato personal oculto, lleva el fragmento corto (HU2, R3, R6);
  - un `sin_info` muestra el motivo y, si la nota trae algo dudoso o incompleto, la frase. Un `no_aplica` muestra si es por sexo o por edad (S1);
  - en una contradicción muestra las dos frases;
  - la explicación no dice más que la nota. «No participa en otros estudios» habla del presente ([L20](../assumptions.md#casos-límite)), así que dice «La nota no indica otro estudio en los últimos 6 meses»;
  - señala qué criterios causaron el resultado, y muestra el código CIE-10 `E11` junto al diagnóstico;
  - con `--doctor`, muestra lo mismo y registra que ese médico [vio el aviso](alerts.md#paso-4-registrar-la-respuesta). No muestra nada y da un error si:
    - el paciente no es suyo (`not_a_patient_of_doctor`);
    - la corrida solo sirve para comparar, igual que en «mis avisos»: es de la regla simple (`not_an_assistant_run`) o no se confirmaron los datos (`not_a_verified_run`);
  - sin `--doctor` no registra nada: así lo usa el equipo científico.
- **Si falla al registrar:** el detalle ya se mostró, porque se registra después. Se informa la falla, y el comando termina con 1. Se registra al abrirlo otra vez. Quedarse sin el detalle por esa falla sería peor que quedarse sin el «visto».
- **Qué no hace:** no muestra la nota completa, ni la original ni con los datos ocultados ([D89](minor-decisions.md#d89)). Tampoco recomienda qué hacer: la decisión es del
  médico.
- **Origen:** HU2, RF8, R2, R3, R6, S1.

```text
PAC-358: revisar
Causa: Diagnóstico

Diagnóstico (CIE-10: E11): sin información. Incompleto, falta la fecha del diagnóstico.
  «Antecedentes: Diabetes mellitus tipo 2 en control regular, hipertensión arterial.»
HbA1c: cumple. Está entre 7,5 % y 10,0 %.
  «Exámenes recientes: HbA1c 9,3 %, colesterol LDL 125 mg/dL.»
Embarazo (exclusión): no aplica. Es hombre.
```

## Vista 3. Datos que faltan

- **Entra:** la corrida. **Sale:** una fila por criterio sin verificar: paciente, su médico, resultado, criterio y motivo. El médico aparece para saber a quién
  pedirle el dato.
- **Criterios de aceptación:**
  - incluye todos los criterios `sin_info` de todos los pacientes, sin importar su resultado (HU3, RF9), con los de «revisar» primero ([D87](minor-decisions.md#d87));
  - el motivo dice qué hacer: pedir el dato si no está; completarlo si es incompleto, diciendo qué parte falta; o confirmarlo si es dudoso o no se pudo verificar;
  - lista las notas que no se pudieron procesar, con su motivo. Las que no traen un código válido, por número de fila;
  - si no falta nada, lo dice.
- **Qué no hace:** no pide el dato ni contacta a nadie. Tampoco muestra la frase dudosa: está en el detalle.
- **Origen:** HU3, RF9. El orden es nuestro.

```text
Datos que faltan: 6
  PAC-340  MED-06  revisar       Uso de insulina. No está en la nota: pedirlo
  PAC-358  MED-02  revisar       Diagnóstico. Incompleto, falta la fecha del diagnóstico: completarlo
```
