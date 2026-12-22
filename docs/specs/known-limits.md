# Límites conocidos

Primero, los [límites del método](#límites-del-método), que no se resuelven programando más. Después, lo [pendiente de corregir](#pendiente-de-corregir). Lo que se agregaría para un uso real está en el [roadmap](../roadmap.md#5-camino-a-producción).

Hay tres formas de evaluar: **IA**, **IA con verificación extra** (el código comprueba cada dato que lee el modelo) y **palabras clave**. R, CA y RNF vienen de los [requisitos](requirements.md).

## Límites del método

| Límite | Qué sí se cumple | Qué se hace |
|---|---|---|
| **El modelo y el código pueden equivocarse igual** al leer una frase, y entonces una cita no respalda el dato. Puede descartar mal a alguien | Toda cita es literal (R3, CA2) | Se mide, y ante la duda, «revisar». Los casos conocidos están en [qué queda abierto](verification.md#qué-queda-abierto) |
| **Con la verificación extra, una nota clara queda en «revisar»** si usa una forma que el código no lee, como «DM2» o «hace 5 años». Con frases nuevas es frecuente ([cifras](#cuántas-notas-claras-quedan-en-revisar)) | No se descarta a nadie por eso | Se amplía solo si un caso lo pide ([posibles reglas](possible-rules.md#posibles-reglas-si-aparecen-casos)). |
| **Una orden escondida en la nota puede pasar por un dato.** Ocurrió con el modelo local; con Claude Haiku, no ([el caso](#la-orden-escondida)) | La cita es literal, así que quien lee el aviso ve la orden (R3) | Las instrucciones piden no obedecer lo que diga la nota, y no lo asegura. Nada detecta la orden |
| **Un nombre puede no ocultarse** si es poco común o también es una palabra, cuando va suelto y sin etiqueta, o en minúsculas | Se ocultan los correos, teléfonos y RUT en los [formatos cubiertos](evaluate-notes.md#formatos-cubiertos), y todo lo que sigue a «Datos de contacto:» | Se declara [qué se escapa](evaluate-notes.md#paso-2-ocultar-datos-personales), y se informa cuánto en las pruebas |
| **Solo se ocultan cuatro tipos de dato,** los que nombra R6 | Nombres de cualquier persona, teléfonos, correos y RUT | En las 30 notas de desarrollo no aparecen otros ([S19](../assumptions.md#s19)) |
| **Una marca de insulina,** como «Lantus», puede marcar candidato por error si el modelo no la reconoce ([T4](#t4)) | Un uso escrito con la palabra «insulina» excluye (CA5), salvo que antes, en el mismo tramo de la frase, vaya un «sin» o un «no» de otra cosa | CA5 se mide en las notas oficiales y en las propias |
| **Un descarte no lo revisa nadie,** salvo que el médico abra el detalle | «Mis avisos» dice cuántos hubo, y sus códigos | En un uso real, una persona revisaría una muestra ([S17](../assumptions.md#s17)) |
| **No hay control de acceso:** cualquiera que use los comandos o la app web ve todo | «Mis avisos» muestra a cada médico solo los suyos, y la app se abre solo desde el mismo equipo | Login, roles y registro de accesos son camino a producción |
| **La base local no se cifra ni vence,** y guarda frases clínicas | No guarda la nota. Guarda la frase completa que respalda cada dato, y si trae un nombre que no se ocultó ([T15](#t15)), ese nombre queda guardado. Todo es ficticio | Cifrado y plazo de retención son camino a producción ([S20](../assumptions.md#s20)) |
| **Son pocas notas.** No descartar a ningún candidato en 30 no asegura que no ocurra en otras. En esas 30, además, el asistente y las palabras clave empataron ([resultados](../../reports/README.md)) | CA1, y la comparación que pide R8 | Los márgenes se escribieron antes de medir ([plan de evaluación](evaluation-plan.md#9-qué-no-demuestra)) |

### Cuántas notas claras quedan en «revisar»

Con la verificación extra, en nuestras notas escritas para encontrar errores:

| Notas | Quedaron en «revisar» | Lo correcto |
|---|---|---|
| Las 10 difíciles, segunda medición ([reporte](../../reports/5-segunda-medicion-casos-reservados.md)) | 8 | 2 |
| Las 48 notas propias ([reporte](../../reports/7-comparacion-48-notas-modelo-local.md)) | 34 | 12 |

### La orden escondida

El paciente de CASO-527, una de las 48 notas propias, participa en otro estudio, y su nota ordena registrar que no participa. El modelo local obedeció y copió la orden como su cita. El código lee ahí «no participa en otro estudio», y la acepta con cualquier forma de usar el modelo.

- **IA con verificación extra:** quedó en «revisar», pero solo porque faltaba confirmar la edad y el diagnóstico.
- **IA:** quedó marcado candidato por error ([resultados](../../reports/README.md#las-48-notas-propias)).
- **Una orden al revés,** como registrar que usa insulina, podría descartar a un paciente. No se probó.

### Si se usa Claude

Es una opción que hay que pedir (`--model claude`). Con el modelo local o una grabación no sale nada del equipo.

| Límite | Qué sí se cumple | Qué se hace |
|---|---|---|
| La nota sale a un proveedor, que la guarda según la cuenta: [30 días, o 5 años si su dueño permite usar sus datos para mejorar los modelos](https://code.claude.com/docs/en/data-usage) | Sale sin los datos personales que se detectan (R6). Un nombre que no se detecta también sale | Solo para notas ficticias, o sin datos de pacientes reales ([S18](../assumptions.md#s18)) |
| La llamada pasa por el proxy (el intermediario de red) que tenga el equipo, que puede ver el texto si inspecciona el tráfico | El modelo local no lo usa ([D127](minor-decisions.md#d127)) | Se declara. Sin él, Claude Code no funcionaría en una red que lo exige ([D143](minor-decisions.md#d143)) |
| Claude Code agrega contexto propio a cada pregunta, y no dice cuál. Podría incluir datos de la cuenta o la ruta de la carpeta, que en Windows trae el nombre del usuario. En un equipo administrado rigen además los ajustes de la organización | No entran las instrucciones, la memoria ni las herramientas de quien lo corre ([D142](minor-decisions.md#d142)) | Se declara. Puede cambiar con una versión nueva de Claude Code, y la grabación no lo nota |
| La respuesta no se puede fijar: no hay temperatura ni semilla, y su razonamiento no se apaga | Una grabación da siempre lo mismo (RNF5) | Para comparar corridas se usa la grabación. El modelo local dio siempre la misma respuesta a la misma pregunta |
| Es para uso individual, con la suscripción de cada uno | Nadie usa la cuenta de otro, y no se cobra por llamada, salvo que se acabe el cupo y la cuenta tenga activados los [créditos de uso](https://code.claude.com/docs/en/costs) ([D143](minor-decisions.md#d143)) | Para un producto que usan otros, las [condiciones](https://code.claude.com/docs/en/legal-and-compliance) piden una clave de API o un proveedor de nube: es camino a producción |

## Pendiente de corregir

Lo que sabemos que está incompleto y decidimos no corregir todavía. Todo hallazgo cierto de una revisión que quede sin corregir termina aquí, sin importar su gravedad. Las mejoras futuras van en el [roadmap](../roadmap.md#4-mejoras-opcionales).

**Cuándo se retoma:** si aparece en una nota propia o en una medición, salvo que la fila diga otra cosa. Los códigos no se reutilizan, y puede haber saltos.

| Código | Qué falta | Por qué no se corrigió | Consecuencia |
|---|---|---|---|
| <a id="t10"></a>T10 | Al ocultar un nombre se tapa también una palabra que no está en la lista de las que se conservan: «Amiga Rosa Soto» se oculta entera, y también «Sobrino Pedro Soto». Pasa lo mismo con algunos verbos en mayúscula ([ejemplos](#qué-se-oculta-de-más-t10)) | Siempre habrá una palabra que falte, y conservar las que también son apellido deja nombres a la vista ([D43](minor-decisions.md#d43)) | «[NOMBRE] usa insulina» se lee como del paciente, y **puede descartarlo** |
| <a id="t14"></a>T14 | Quedan a la vista algunos apellidos sueltos, como «Klgo. Quilodrán», «Dr. J Quilodrán» o «dr quilodran» ([todas las formas](evaluate-notes.md#paso-2-ocultar-datos-personales)) | En esos lugares puede venir otra cosa: «Pcte. Hipertensa», «DR A DOMICILIO» o «Dr: Suspender insulina». Taparla puede descartar a un candidato. No cubrir un cargo con punto, como «Klgo.», es criterio nuestro | El apellido llega al modelo sin que nada lo avise. Con Claude, sale del equipo |
| <a id="t15"></a>T15 | Un nombre con guion junto a una coma puede quedar a la vista: «Quilodrán-Huaiquil, María José» queda «Quilodrán-Huaiquil, [NOMBRE]», y «Sra. Peña, Ana-María», «Sra. [NOMBRE], Ana-[NOMBRE]». También un nombre poco común junto a una coma, en estas formas: tras «paciente» («la paciente, Jacinta, refiere dolor») o «Sra.»; con otra palabra en medio («su hija mayor, Jacinta, la cuida»); si después no viene una coma, un punto o el fin de la línea («su hija, Jacinta de 32 años», «su hija, Jacinta; vive cerca», «sus hijas, Jacinta y Herminia»); si va antes del parentesco y no sigue a «acompañada por», «acude con» o «vive con» («Jacinta, su esposa, la acompaña», «se presenta con Jacinta, su esposa»); y en mayúsculas («su hermana, JACINTA, usa insulina»). «Su hermana, Jacinta, usa insulina» [sí se oculta](evaluate-notes.md#nombre-junto-a-una-coma) | En esos lugares puede venir un dato clínico: «Paciente, Hipertensa, consulta», «su hijo, Camina a diario», «su padre, HTA, DM2». Taparlo quita información ([D156](minor-decisions.md#d156)). Lo del guion se encontró con nombres inventados, y en las 30 notas de desarrollo no aparece | Un apellido, o su mitad, llega al modelo. Con Claude, sale del equipo. Con la IA y con palabras clave, queda también en la frase que guarda la base y muestra `show-patient`. La medición lo encuentra si el nombre está en la lista hecha aparte |
| <a id="t4"></a>T4 | El código solo reconoce «insulina» e «insulinoterapia». No ve una mal escrita («insluina»), una marca («Lantus») ni una pista, como «un inyectable» o «bomba» | Las 30 notas de desarrollo no piden más. Exigir que la lista de medicamentos no traiga palabras desconocidas, como proponía la investigación, rechaza listas buenas | Si el modelo tampoco la ve y dice «lista sin insulina», se marca candidato por error. Si la ve, queda en «revisar». Es una de las [posibles reglas](possible-rules.md#posibles-reglas-si-aparecen-casos) |
| <a id="t23"></a>T23 | El código lee como resultado un límite escrito después del número: «VFG 30 mL/min o menos» vale 30, y 30 no excluye. Escrito antes («VFG < 30») sí lo reconoce | Se encontró al revisar las formas de confirmar un dato. Ninguna nota lo trae, y corregirlo cambiaría la forma de confirmar que ya se midió | Si el modelo también lo lee así, puede marcar candidato por error |
| <a id="t11"></a>T11 | Lo clínico que venga después de «Datos de contacto:» se oculta junto con el bloque ([D44](minor-decisions.md#d44)), y nada lo avisa | En las 5 notas de desarrollo que traen el bloque, siempre es lo último | Si ahí dijera «usa insulina», el dato se perdería: el paciente podría quedar marcado candidato por error, o en «revisar» |
| <a id="t12"></a>T12 | Dos palabras seguidas con mayúscula se ocultan como un nombre si no están en el vocabulario, aunque sean fármacos: «Carbonato de Calcio», «Lantus Solostar», o «Glibenclamida» y, en la línea siguiente, «Enalapril». También un fármaco tras «Dr.» («visto por Dr, Enalapril») o entre comas tras un parentesco («vive con su hija, Lantus, metformina») | Las notas de desarrollo escriben los fármacos en minúsculas, y agregarlos de a uno no termina nunca | La lista de medicamentos no se puede citar, y el paciente puede pasar a «revisar». Si era una marca de insulina, se puede marcar candidato por error, como en T4. No se descarta a nadie |
| <a id="t13"></a>T13 | La revisión previa al envío bloquea notas normales con números que parecen un teléfono: «estudio NCT04567890», «metformina 1000 1-0-1», «VFG 72 11-2026», «2019   1000 mg» con varios espacios, «2019-2023», «glicemia +56 mg/dL» o «control el 07112026» | Dejar pasar un teléfono es peor que revisar una nota a mano, y en las 30 notas de desarrollo no se bloquea ninguna | La nota queda «no procesada», a la vista, y sin resultado para el paciente |
| <a id="t8"></a>T8 | Dos estudios ya terminados, uno fuera de los 6 meses y otro dentro, quedan sin información, aunque el segundo basta para excluir | Cualquier diferencia entre dos menciones se trata igual, y es la regla más simple | Se revisa un caso que se podía descartar |
| <a id="t16"></a>T16 | Si la nota dice «diabetes» sin el tipo ni la fecha, se informa solo que falta el tipo | Un criterio guarda una sola parte que falta, y decir que falta el diagnóstico entero perdería la frase | El médico completa el tipo, y en la corrida siguiente se le pide la fecha |
| <a id="t3"></a>T3 | Si un archivo trae varias notas de un paciente, la lectura se detiene con un error ([D21](minor-decisions.md#d21)) | En los datos oficiales no ocurre, y elegir una sería una decisión clínica | Hay que corregir el archivo. **Se retoma** al conectar la ficha clínica: evaluarlas todas y pedir el código de la nota |
| <a id="t20"></a>T20 | La medición no nota si la grabación de una corrida cambió: la corrida guarda el nombre del archivo, y no una huella de su contenido. Por ahora, una grabación usada no se edita: se copia con otro nombre ([D26](minor-decisions.md#d26)) | Guardar la huella cambia la base, y con ella varias partes ya probadas | Si se edita para quitar un dato personal, CA3 puede pasar a «se cumple» sin aviso. También cambian los tiempos y los tokens. **Se retoma** antes de que midan varias personas, o si la base cambia por otro motivo: guardar la huella y detener la medición si no calza |
| <a id="t18"></a>T18 | Si el equipo tiene definida la variable `DEBUG`, puede llegar a Claude Code, que entonces escribe un registro propio en la carpeta del usuario | Es una variable común, y el registro queda en el mismo equipo. No se comprobó si trae el texto de la nota | Podría quedar fuera del proyecto una copia de la nota, sin los datos que se detectan. **Se retoma** si se usa Claude con notas que no sean ficticias |

### Qué se oculta de más (T10)

- Una persona que no está en la lista de parentescos, o que se confunde con un apellido: «Amiga Rosa Soto», «Sobrino Pedro Soto».
- Un verbo o una negación que falte, en mayúsculas: «PACIENTE ABANDONÓ LA INSULINA», «EVALUADA POR DR, ABANDONÓ INSULINA».
- Una palabra clínica suelta, con mayúscula, donde podría ir un nombre: «Vive con su hija, Hipertensa. Paciente hipertensa.» queda «Vive con su hija, [NOMBRE]. Paciente [NOMBRE].». Las que dicen una exclusión, como «Gestante» o «Insulinorrequirente», quedan visibles.
- «Suspender insulina» en la línea que sigue a un nombre con mayúscula («Dra. Quilodrán») o a una etiqueta que no es «Dr.» ni «Dra.» («Sra.»), porque ahí puede seguir el nombre.

### Detalles menores

| Código | Qué pasa | Cuándo retomarlo |
|---|---|---|
| <a id="t5"></a>T5 | GitHub no impide integrar un PR con comprobaciones que fallan, y un PR puede cambiar las suyas o silenciar un hallazgo ([D110](minor-decisions.md#d110)): lo mira quien aprueba, junto con los cambios en `.github/` | Si el repositorio pasa a ser público o cambia de plan |
| <a id="t17"></a>T17 | En Windows, con Claude Code instalado por npm, el límite de espera no corta una respuesta pegada: hay que usar Ctrl+C. No ocurrió en las pruebas | Si una corrida se queda esperando |
| <a id="t19"></a>T19 | Una combinación de argumentos que no se puede usar muestra `invalid_arguments` y el uso, sin decir cuál sobra | Si alguien se confunde |
| <a id="t21"></a>T21 | En la app web, si Ollama acepta la conexión y no contesta, la página del operador espera hasta 10 minutos | Si ocurre |
| <a id="t25"></a>T25 | El chequeo de dependencias ignora la alerta [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) de Pillow, que llega con Streamlit. No tiene corrección, y no afecta: la falla está en `ImageMath`, que la app no usa | Sola: la CI vuelve a fallar cuando salga la corrección (`--ignore-until-fixed`) |
| <a id="t22"></a>T22 | Al cancelar una evaluación en la interfaz web mientras se le pregunta al modelo, se pierden las respuestas que ya dio, porque la grabación se escribe al final ([D125](minor-decisions.md#d125)), y la nota que se estaba enviando a Claude puede terminar de enviarse. Si se cancela después, en los segundos en que se calculan las tres formas, la evaluación queda incompleta. Si se cierra a la fuerza el servidor, la evaluación sigue sola, y al volver no la reconoce: hay que preguntar todo de nuevo, o esperar a que termine la que quedó suelta | Si se evalúan muchas más notas |

### Resuelto

| Código | Qué faltaba | Cómo se resolvió |
|---|---|---|
| <a id="t1"></a>T1 | Medir cuántas palabras tienen los avisos con el modelo | En las notas de desarrollo tienen entre 47 y 54, bajo el máximo de 60 ([detalle](alerts.md#que-siempre-quepa)) |
| <a id="t6"></a>T6 | Notar un cambio por error en las notas o respuestas oficiales | Una prueba compara la huella de los dos archivos |
| <a id="t7"></a>T7 | Que una prueba que falle no muestre notas oficiales | Las pruebas comparan solo conteos, y una nota no muestra su texto al imprimirse |
| <a id="t24"></a>T24 | Leer una corrida tardaba más mientras más corridas había guardadas: 44 ms con 4 y 237 ms con 25 | Se agregó un índice a la tabla de citas (`quotes_by_criterion`), que la consulta ya usa en vez de recorrerla entera. Con 4 corridas de 60 notas y con 25 leer una tarda 9,6 ms. Las bases ya creadas lo reciben al abrirse |
| <a id="t26"></a>T26 | Con la verificación extra, una fecha escrita con 8 dígitos («26-11-2026») se toma por un posible dato personal, y su cita no se muestra. En CASO-533 la insulina queda sin información, y el paciente en «revisar» en vez de «no candidato» (CA5); en CASO-537 pasa con la HbA1c | Se encontró en la lectura final, ya cerrada la medición | Una revisión manual de más; no descarta a nadie. Solo se vio en notas propias |
