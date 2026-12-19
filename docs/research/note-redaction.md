# Ocultar datos personales en notas clínicas en español

Investigación del 2026-12-18, ampliada el 2026-12-19 con derivaciones chilenas reales.

## Pregunta

¿Qué método oculta nombres, teléfonos, correos y RUT dentro del propio equipo, sin borrar datos que los criterios necesitan, y cómo se comprueba
lo que se le escapa?

## Respuesta corta

Reglas en varias capas cuyos hallazgos se unen, más una segunda revisión con otras reglas antes de cada envío. Los modelos que reconocen nombres
pierden mucho al cambiar de tipo de texto, y los servicios de nube reciben la nota original, que es lo que se quiere evitar. Ningún método publicado
llega a cero filtraciones: hay que medir con datos sembrados y declarar lo que queda fuera. El resultado es una nota desidentificada, no anónima.

## Qué encontramos

### Los modelos no se trasladan bien de un texto a otro

Las filas usan corpus y métricas distintas: no se comparan entre sí.

| Texto evaluado | Resultado | Fuente |
|---|---|---|
| Notas chilenas de salud laboral | Entrenado con MEDDOCAN (casos clínicos de España con datos inventados): F1 0,990 en MEDDOCAN y **0,498 o 0,381** en las chilenas. Entrenado con las chilenas: 0,853 y 0,834 | [ClinicalNLP 2024](https://aclanthology.org/2024.clinicalnlp-1.11.pdf) |
| Notas reales de un hospital de Barcelona, solo nombres de personal sanitario | Entrenado con MEDDOCAN: recall 0,992 en MEDDOCAN y **0,207** en las notas reales. Sumando notas propias: 0,966 | [CARMEN-I, 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12215073/) |
| Informes radiológicos de Valencia | Recall global 97,18 % en casa y 69,18 % en MEDDOCAN. Un modelo de MEDDOCAN logró **26,54 %** en los informes. Solo nombres: 94 a 96 % en casa, 77 a 84 % fuera | [Pérez-Díez y otros, 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8006627/) |
| 599 casos reales de Málaga | Recall de personas 0,969: 4 de 130 nombres no quedaron bien marcados | [López-García y otros](https://riuma.uma.es/bitstreams/1ddb8e1e-b897-423a-a8fa-30479cfc4a0a/download) |
| CARMEN-I, comparación de métodos | F1: expresiones regulares de otro hospital 0,001; Llama 3.1 con instrucciones 0,098; spaCy entrenado ahí 0,657 | [ClinicalNLP 2026](https://aclanthology.org/2026.clinicalnlp-1.31.pdf) |

Con cambio de lugar o de tipo de texto, los modelos encontraron entre 20 y 84 % de los nombres. Las reglas tampoco se trasladan solas, como muestra
la última fila.

### Las capas se complementan

Medición propia con un boceto de reglas sobre 250 casos de [MEDDOCAN](https://zenodo.org/records/4279323) (1.003 nombres) y una lista de 238 nombres y
apellidos de Chile:

| Capas | Palabras de nombres ocultas | Nombres completos ocultos |
|---|---|---|
| Solo contexto (etiquetas como «Sra.») | 55,3 % | 55,5 % |
| Solo lista | 75,7 % | 66,8 % |
| Solo parejas de palabras con mayúscula | 89,4 % | 75,7 % |
| Todas menos parejas | 88,1 % | 86,1 % |
| Todas menos contexto | 93,7 % | 85,6 % |
| Todas menos lista | 99,2 % | 98,8 % |
| Todas menos repetición | 98,8 % | 98,6 % |
| **Todas** | **99,4 %** | **99,1 %** |
| Todas, con los nombres en minúsculas | 6,7 % | 1,0 % |

Las parejas son la capa que más aporta sola. Contexto y parejas se complementan: sin una u otra quedan ocultos cerca de 86 % de los nombres completos. La
lista suma poco, pero es la única que ve un nombre suelto sin etiqueta. El hueco principal son los nombres en minúsculas.

El costo de las parejas: unas 56 parejas clínicas ocultadas de más en los 250 casos, sin contar dos rótulos fijos del corpus. Entre ellas, «Etopósido y
Cisplatino» y «Diabetes Mellitus». Por eso hace falta un vocabulario clínico permitido.

### En derivaciones chilenas reales, lo que se escapaba eran apellidos de médicos

Medición propia en [9.000 derivaciones reales de hospitales públicos chilenos](https://zenodo.org/records/7555181), que ya vienen desidentificadas pero conservan apellidos de médicos. Solo sirven para ver cómo se
escribe y qué texto clínico se tapa, no cómo aparece el paciente.

- Hay 145 menciones de «Dr.» o «Dra.». En 11 quedaba a la vista parte del nombre: un apellido en minúsculas («dr quilodran»), tras un signo («DR, QUILODRAN») o tras una inicial («Dra G. Quilodran»).
- Hay un solo teléfono, de 8 dígitos, y lo anuncia la palabra «fono».
- Aceptar un signo o iniciales tras «Dr.», un número tras «fono» y una lista de 100 apellidos cambió 8 textos, y en los 8 lo ocultado es un dato personal.
- «SRA» suele ser «sin ruidos agregados», y «H. PYLORI» o «E. Chagas» tienen la forma de una inicial y un apellido. Por eso el signo y las iniciales se aceptan solo tras «Dr.».

### Validar el dígito del RUT produce filtraciones

Las notas traen RUT con dígito verificador inválido a propósito. En Presidio, un validador que falla deja el puntaje en 0 y
[descarta el hallazgo](https://github.com/data-privacy-stack/presidio/blob/main/presidio-analyzer/presidio_analyzer/pattern_recognizer.py). Microsoft
Purview [exige un dígito válido](https://learn.microsoft.com/en-us/purview/sit-defn-chile-identity-card-number). Presidio, además, no trae reconocedor
de RUT y por defecto [busca teléfonos de ocho países](https://github.com/data-privacy-stack/presidio/blob/main/presidio-analyzer/presidio_analyzer/predefined_recognizers/generic/phone_recognizer.py),
sin Chile, y solo acepta números válidos.

### La coincidencia aproximada trae mucho ruido

No encontramos un estudio publicado que lo midiera. Medición propia en los mismos 250 casos (87.582 palabras, sin los datos personales):

| Forma de comparar con la lista | Falsos por mil palabras | Falsos por caso | Ejemplos |
|---|---|---|---|
| Exacta, solo con mayúscula inicial | 0,1 | 0,04 | ANA (anticuerpos antinucleares), Medina |
| Exacta, sin mirar mayúsculas | 0,8 | 0,3 | luz, máximo, paredes, campos, dolores |
| Una letra de diferencia, 6 letras o más | 1,7 | 0,6 | varias, sector, cadenas, gramos |
| Una letra de diferencia, 5 letras o más | 3,7 | 1,3 | media, viral, mareo, corte |
| Una letra de diferencia, 4 letras o más | 15,2 | 5,3 | para, días, vena, cara, hora |

### Una segunda revisión solo sirve si usa otra señal

Repetir los mismos detectores descubre errores de programación, no lo que esos detectores desconocen
([Morpheus, 2026](https://arxiv.org/pdf/2610.25155)). Una revisión por «@», números largos y etiquetas de contacto habría detenido por error 14 de los 250
casos (5,6 %, medición propia). Su límite: «Se conversa con Bernarda Cifuentes» la pasó. Ese nombre lo encontró la capa de parejas.

### Cero filtraciones en pocas notas prueba poco

| Notas sin ninguna filtración | Tasa máxima compatible (95 % de confianza) |
|---|---|
| 10 | 26 % |
| 60 | 4,9 % |
| 300 | 1 % |

El cálculo supone notas independientes. Las variantes hechas con una misma plantilla no lo son, así que el 1 % solo vale para formatos parecidos a los
probados.

### Alternativas evaluadas

| Alternativa | A favor | Por qué no es la base |
|---|---|---|
| [Presidio](https://github.com/data-privacy-stack/presidio) 2.2.366, local, MIT | Buen modelo de tramos | RUT y teléfonos de Chile habría que agregarlos; su lista permitida borra hallazgos de cualquier detector; suma un modelo de spaCy |
| spaCy y Stanza, locales | Español listo para usar | Sin RUT. Los modelos de spaCy en español son GPL-3.0 y están entrenados con noticias y Wikipedia |
| [Philter](https://pmc.ncbi.nlm.nih.gov/articles/PMC7156708/), local, BSD-3 | Oculta todo lo que no reconoce como seguro: recall 99,5 % en sus propias notas | Reglas y listas en inglés |
| [Modelo clínico del BSC](https://huggingface.co/BSC-NLP4BIA/bsc-bio-ehr-es-carmen-meddocan), local, CC-BY-4.0 | Español clínico, entrenado también con notas reales; 124 M de parámetros, unos 500 MB | Suma `torch` y `transformers`, y no asegura cero. **Es el primer candidato si las reglas no bastan** |
| LLM local | Entiende nombres raros por contexto | Puede omitir o inventar. En [DeidSharp](https://arxiv.org/pdf/2611.12709) (inglés) por sí solo encontró 95,6 %; un modelo de entidades, 87,0 %; y la unión, 98,7 %; las mejores configuraciones exigían una GPU de 16 GB |
| AWS Comprehend y Bedrock Guardrails | Español y bajo costo: unos 0,04 y 0,01 dólares por 60 notas, estimado con precios de lista de EE. UU. | Reciben la nota original. Ninguno trae RUT; Guardrails admite un patrón propio |
| Azure Language PII y Google Sensitive Data Protection | Incluyen la cédula chilena | Reciben la nota original. No documentan si validan el dígito |
| Contenedores comerciales (Azure, Limina, John Snow Labs) | Corren en la propia infraestructura | Licencia y peso excesivos para este tamaño. Limina no tiene variante de Chile |

El enmascarado de Bedrock Guardrails [no se aplica a los registros de invocación](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-sensitive-filters.html),
que guardan la entrada original. Tampoco conviene que un modelo reescriba la nota: en las notas chilenas, GPT-3.5 corrigió ortografía y agregó puntuación,
lo que rompe la cita literal ([ClinicalNLP 2024](https://aclanthology.org/2024.clinicalnlp-1.11.pdf)).

## Qué decidimos

- **Reglas en capas, en el propio equipo** ([D7](../decisions.md#d7)). Si una capa marca algo, se oculta: filtrar es peor que ocultar de más. Se sube un
  escalón solo si se escapa algo cubierto y ajustar las reglas no basta: primero el modelo del BSC, que solo podría agregar hallazgos; después, un LLM
  local u ocultar todo lo no permitido.
- **Una segunda revisión autoriza cada envío** ([D8](../decisions.md#d8)), con reglas más gruesas y los nombres que ya se ocultaron. Si encuentra algo, la nota queda «no procesada»
  ([D6](../decisions.md#d6)). La investigación sugería «requiere revisión», pero ese es un resultado clínico y esto es una falla técnica.
- **Marcas como `[NOMBRE]`, no nombres ficticios** ([D111](../design/minor-decisions.md#d111)). Un nombre inventado podría terminar en una cita como si fuera real. A favor de los ficticios: en un ataque
  simulado, el atacante reconoció solo el 68 % de 310 datos filtrados ([Carrell, 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6857511/)).
- **El texto de la nota no se copia a la base** ([D9](../decisions.md#d9)) ni aparece en registros o errores.
- **Minúsculas desde el inicio.** La investigación las dejaba para una etapa posterior. Se adelantaron porque cada médico y cada sistema escribe distinto.
- **Bloque «Datos de contacto:» completo.** La investigación proponía tomar el nombre hasta la primera coma. Se oculta todo lo que sigue, para no depender de
  reconocer cada dato.
- **La lista de nombres se queda,** aunque aporte poco en la medición: es barata y cubre el nombre suelto. Una capa se quita si oculta información clínica. Los nombres
  de pila vienen de una fuente abierta. Los apellidos, 100, los escribimos nosotros, porque no encontramos una lista con licencia abierta; el ranking de inscripciones de 2017 muestra que son comunes ([D47](../design/minor-decisions.md#d47)).
- **Sin coincidencia aproximada** por ahora. Si los errores de tipeo causan filtraciones, se usaría solo junto a una etiqueta o contra un nombre ya hallado,
  con 6 letras o más.
- **Meta de cero filtraciones solo para lo cubierto.** Un nombre poco común, suelto y sin etiqueta, o un «arroba» escrito con letras, se informan sin meta.

Las elecciones menores están en [decisiones menores](../design/minor-decisions.md#privacidad).

## Qué tan firme es

- **Bien respaldado:** la caída de los modelos al cambiar de texto, en tres estudios en español (Chile, Barcelona y Valencia). El comportamiento de
  Presidio, leído en su código.
- **Medido en otro contexto:** las mediciones propias usan casos de España, con otro formato y muchos nombres con etiqueta. El 99,4 % no es una cifra esperable en
  nuestras notas. A favor del resultado, el vocabulario permitido se ajustó mirando falsos positivos de esos mismos casos; en contra, la lista es de
  nombres chilenos.
- **Medido por sus autores:** los resultados de DeidSharp y Philter. DeidSharp y Morpheus no tienen revisión por pares.
- **Juicio de ingeniería:** que las reglas bastan aquí, que la marca es mejor que el nombre ficticio y las metas de la prueba.
- **Sin comprobar:** el rendimiento de los modelos abiertos en el equipo disponible (GPU de 6 GB), porque no se ejecutó ninguno para esta tarea; si el
  contenedor de Azure cubre español; y la vigencia de Comprehend, porque dos páginas de AWS se contradicen.
- **Desidentificar no es anonimizar.** Se conservan edad, mes y año del diagnóstico, exámenes y medicamentos. No cumple
  [HIPAA Safe Harbor](https://www.ecfr.gov/current/title-45/section-164.514), que exige quitar 18 identificadores y toda fecha salvo el año.
- **Uso con pacientes reales:** la [Ley 21.719](https://www.bcn.cl/leychile/navegar?idNorma=1209272) trata los datos de salud como sensibles y rige desde el
  15-10-2027, postergada por la Ley 21.855. Muchas páginas aún muestran la fecha anterior, 1-12-2026. La
  [Ley 20.584](https://www.bcn.cl/leychile/navegar?idNorma=1039348) ya protege la ficha clínica. Haría falta revisión legal, contrato con el proveedor del
  modelo, más tipos de dato ocultos y cruce con los datos del paciente en la ficha, que es la señal más fuerte.

## Detalle para construir

### Orden y unión de tramos

1. Cada capa busca sobre el original y devuelve tramos (inicio, fin, tipo, capa). En cadena, una capa borraría el contexto que necesita la siguiente.
2. La copia en minúsculas y sin tildes debe tener el mismo número de caracteres, para que las posiciones valgan.
3. La repetición va al final, porque usa los nombres que hallaron las otras.
4. Los tramos solapados se unen completos, con el tipo del más largo. No se vota ni se elige el de mejor puntaje.
5. Se reemplaza una sola vez. Lo que está fuera de un tramo se copia tal cual, con espacios, saltos y tildes.
6. Antes de empezar, comprobar que la nota no traiga ya una marca igual.
7. Si un detector falla, la nota se detiene. Un error nunca significa «no hay datos».
8. Una cita vale solo si no contiene marcas y está tanto en el texto oculto como en el original. Si trae una marca, se rechaza; restaurarla mostraría el dato.
9. Registrar solo código de nota, tipo, capa, cantidad y resultado. OWASP pide dejar fuera de los registros los datos de salud y los identificadores
   oficiales ([guía](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)).

### Qué puede anular el vocabulario clínico permitido

| Detector | ¿Puede anularlo? |
|---|---|
| Correo, teléfono, RUT | No |
| Nombre con etiqueta («Sra.», «Datos de contacto:») | No |
| Repetición de un nombre hallado | No, salvo un mes seguido de año |
| Lista de nombres sin otra señal | Sí, solo si el término completo está permitido |
| Pareja con mayúsculas | Sí |

Permitir palabras sueltas es riesgoso: si «Hodgkin» está permitido, un paciente con ese apellido solo se oculta si tiene etiqueta.

### Patrones de partida

```python
DASH = r"[-\u2010-\u2015\u2212]"
EMAIL = r"[^\s@<>,;:()]+\s?@\s?[^\s@<>,;:()]+\w"
# The check digit is never validated: the notes carry invalid ones.
RUT = rf"(?<![\w.,])\d{{1,2}}(?:[. ,]?\d{{3}}){{2}}\s?{DASH}\s?[\dkK](?!\w)"
PHONE = r"(?<![\w.,])(?:\+?\s?56[\s.-]*)?(?:\(?0?\d{1,2}\)?[\s.-]*)?\d{3,4}[\s.-]*\d{4}(?!\w)"
```

Son un boceto. Al ejecutarlos sobre cadenas inventadas aparecieron fallas por corregir:

- `PHONE` toma por teléfono un rango de años («2019-2023») y un valor seguido de un año («glicemia 145 2023»).
- `PHONE` cruza el punto: en «diagnosticada en 2019. 1000 mg de metformina» marca «2019. 1000», y se pierde el año del diagnóstico.
- `PHONE` no reconoce un número escrito en pares («+56 9 12 34 56 78»), de a tres («987 654 321») ni «+56 9 876 54321». Debe detenerlos la segunda revisión.
- `RUT` exige el guion. Sin guion ni dígito verificador («12.345.678») no lo ve ningún patrón, y la segunda revisión debe detenerlo por sus 8 dígitos.
  Nueve dígitos seguidos se ocultan como teléfono.

### Casos de prueba

| Caso | Ejemplo inventado | Qué se espera |
|---|---|---|
| Nombre que es palabra común | Dolores, Rosa, Luz | Ocultar con etiqueta, en pareja o repetido; no por la lista sola |
| Nombre que es sigla médica | Ana y ANA | Una sigla clínica es ambigua: necesita etiqueta o ir en pareja. «MARTA» se oculta ([D47](../design/minor-decisions.md#d47)) |
| Mes que es apellido | Rosa Mayo y «mayo 2023» | Ocultar el nombre y conservar la fecha |
| Enfermedad o examen con apellido | Linfoma de Hodgkin, escala de Gleason | Conservar |
| Medicamentos con mayúscula | Etopósido y Cisplatino; Insulina Lantus | Conservar |
| Nombre en minúsculas | juan pérez | Ocultar si está en la lista o en el bloque. Con una etiqueta no basta ([D43](../design/minor-decisions.md#d43)) |
| Un solo nombre | «Marta refiere» | Ocultar cada parte de un nombre ya hallado |
| Familiar o acompañante | «su hija Marta Leiva» | Ocultar el nombre y conservar el parentesco |
| Parentesco que también es apellido | Nieto, Primo, Sobrino | Ocultar con etiqueta o en pareja; los demás parentescos, negaciones y verbos nunca se ocultan |
| Nombre dentro del correo | elba.quiroz1@… | Ocultar el correo y buscar sus partes en la nota |
| RUT con otra forma | 12345678-k; 12.345.678 - 0; guion largo | Ocultar sin validar |
| Número clínico parecido | Plaquetas 250.000; 12-05-2023 | Conservar |
| Apellido compuesto | Elba Quiroz de la Fuente | Ocultar completo, con sus partículas |

Comprobaciones generales: cada capa por separado y el conjunto; aplicar el proceso dos veces no cambia nada; ninguna marca queda en una cita aceptada; un detector
que falla detiene la nota.

### Cómo medir sin usar el mismo detector

- Variantes con datos sembrados, escritas sin ver las reglas. La investigación proponía unas 300, y se parte con unas [40](../../data/trap-cases/README.md#datos-personales). La respuesta se conoce porque el dato lo puso quien generó el caso.
- Unidad de medida: nota con al menos una filtración. Se buscan los valores completos y por partes.
- Se revisa el mensaje que de verdad sale hacia el modelo, incluidas instrucciones y ejemplos, y toda salida.
- La segunda revisión se prueba aparte, con notas sin ocultar. Si no, la primera taparía sus fallas.
- Vigilar copias laterales: caché, trazas, depuración HTTP, archivos temporales y resultados de pruebas.

**Lista que se usa:** los nombres de pila salen del conjunto [guaguas](https://github.com/rivaquiroga/guaguas), con las inscripciones del Registro Civil de 1920 a 2021 y licencia CC0. Los 300 más
frecuentes entre 1936 y 2008 suman 78,6 % de las inscripciones de esos años, antes de quitar los que se confunden con una palabra, una sigla o una enfermedad.

Para la medición de arriba se usaron otras fuentes, que no declaran una licencia abierta: [apellidos más inscritos](https://www.t13.cl/noticia/nacional/gonzalez-munoz-rojas-100-apellidos-mas-inscritos-ultima-decada-chile-8-4-2024)
y [nombres más inscritos en 2024](https://www.elmostrador.cl/datos-utiles/2024/12/12/100-nombres-mas-inscritos-en-chile-durante-el-2024-segun-el-registro-civil/).
La segunda solo refleja inscripciones de 2024: la medición sumó unos 40 nombres de adultos. No se confirmó si el Registro Civil ofrece listas completas ni con qué licencia.

## Fuentes

Consultadas el 2026-12-18. «Abierta» significa leída completa o en la parte citada.

| Fuente | Lectura |
|---|---|
| [Notas chilenas, ClinicalNLP 2024](https://aclanthology.org/2024.clinicalnlp-1.11.pdf) | Abierta |
| [CARMEN-I, Scientific Data 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12215073/) | Abierta |
| [Pérez-Díez y otros, 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8006627/) | Abierta |
| [López-García y otros, Málaga](https://riuma.uma.es/bitstreams/1ddb8e1e-b897-423a-a8fa-30479cfc4a0a/download) | Abierta |
| [Comparación de métodos en español, ClinicalNLP 2026](https://aclanthology.org/2026.clinicalnlp-1.31.pdf) | Abierta |
| [MEDDOCAN, resumen de la tarea, 2019](https://ceur-ws.org/Vol-2421/MEDDOCAN_overview.pdf) | Abierta |
| [Chilean Waiting List Corpus](https://zenodo.org/records/7555181), licencia no comercial | Los 9.000 textos, procesados en el propio equipo |
| [Apellidos inscritos en 2017, Registro Civil, publicados por Emol](https://www.emol.com/especiales/2018/actualidad/nacional/ranking-apellidos/RankingApellidos2017.json) | Datos completos; no declara licencia |
| [DeidSharp, 2026](https://arxiv.org/pdf/2611.12709) y [Morpheus, 2026](https://arxiv.org/pdf/2610.25155) | Abiertas; sin revisión por pares |
| [Philter, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7156708/) y su [código](https://github.com/BCHSI/philter-ucsf) | Abiertos |
| [Código de Presidio](https://github.com/data-privacy-stack/presidio) | Abierto |
| [Modelo clínico del BSC](https://huggingface.co/BSC-NLP4BIA/bsc-bio-ehr-es-carmen-meddocan) | Documentación abierta; modelo no ejecutado |
| [Modelos de spaCy](https://github.com/explosion/spacy-models) | Solo metadatos |
| [Carrell y otros, 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6857511/) | Solo el resumen |
| [AWS Comprehend PII](https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html) y [Bedrock Guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-sensitive-filters.html) | Abiertas |
| [Azure, idiomas](https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support) y [contenedor](https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers) | Abiertas |
| [Purview, cédula chilena](https://learn.microsoft.com/en-us/purview/sit-defn-chile-identity-card-number) | Abierta |
| [Google, tipos de dato](https://docs.cloud.google.com/sensitive-data-protection/docs/infotypes-reference) | Abierta |
| [Limina, idiomas](https://docs.getlimina.ai/languages.md) y [John Snow Labs](https://www.johnsnowlabs.com/deidentification) | Abiertas |
| [OWASP, registros](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | Abierta, parte citada |
| [45 CFR 164.514](https://www.ecfr.gov/current/title-45/section-164.514) | Abierta; no se revisó una enmienda del 19-11-2026 |
| [Ley 21.719](https://www.bcn.cl/leychile/navegar?idNorma=1209272) y [Ley 20.584](https://www.bcn.cl/leychile/navegar?idNorma=1039348) | Texto consolidado, abierto |
| [Postergación de la Ley 21.719, Cuatrecasas](https://www.cuatrecasas.com/es/latam/propiedad-intelectual/art/ley-posterga-proteccion-datos-personales) | Abierta; no se leyó la Ley 21.855 en el Diario Oficial |
