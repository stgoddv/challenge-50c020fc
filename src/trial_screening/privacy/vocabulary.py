"""Words that decide what is a name and what is not, without capitals or accents."""

from importlib import resources

from trial_screening.privacy.text import fold


def _words(text: str) -> frozenset[str]:
    """Splits a list written as a text."""
    return frozenset(text.split())


PARTICLES = _words("de del la las los")

MONTHS = _words(
    "enero febrero marzo abril mayo junio julio agosto septiembre setiembre octubre noviembre "
    "diciembre"
)

# Only after these, a sign or initials can come before the name. Not after "sra", which in a
# note can also mean "sin ruidos agregados".
DOCTOR_ABBREVIATIONS = _words("dr dra drs dres")

TITLES = DOCTOR_ABBREVIATIONS | _words("sr sra srta senor senora senorita doctor doctora don dona")

# Only after these, a name can come between commas. Not after "sra", for the same reason.
TITLES_IN_FULL = _words("senor senora senorita doctor doctora")

PHONE_LABELS = _words("fono fonos telefono telefonos tel cel celular")

# They stay visible: without them, what a relative does would read as done by the patient.
RELATIVES = _words(
    "madre padre mama papa hijo hija hermano hermana esposo esposa marido conyuge pareja abuelo "
    "abuela tio tia nieta prima sobrina suegro suegra yerno nuera cunado cunada vecino vecina "
    "cuidador cuidadora"
)

# A capitalized word after one of these is a name.
BEFORE_A_NAME = RELATIVES | {"paciente"}

# Written with a capital letter they are taken as surnames.
RELATIVES_THAT_ARE_SURNAMES = _words("nieto primo sobrino")

_NEGATIONS = (
    "no ni sin niega nunca jamas tampoco ningun ninguna negativo descarta descarto dejo rechaza "
    "suspende suspendio"
)

_VERBS = (
    "acude consulta conversa cursa evalua indica inicia inicio participa participo presenta "
    "refiere refuerzan solicita solicitan termino tiene toma usa vive"
)

# From the criteria of the study and the notes without an official answer. The last line is other
# ways to say an exclusion: hidden as a name, a patient who does not qualify could pass.
_CLINICAL_WORDS = (
    "acido actividad actualmente adherencia alimentacion ambulatorio ano anos antecedentes "
    "arterial atorvastatina ayunas clinico clinicos colesterol control controlada controles "
    "creatinina diabetes diabetica diabetico diagnosticada diagnosticado diagnostico diarios dm "
    "edad embarazada embarazo empagliflozina estable estimada estudio estudios examen examenes "
    "femenina femenino filtracion fisica fisico funcion glargina glicemia glicosilada glomerular "
    "grave habitos hallazgos hemoglobina hipertension hombre horas importancia insuficiencia "
    "insulina insulinoterapia ldl lesiones linagliptina losartan manana masculina masculino "
    "medicamentos mellitus metformina mujer noche nph paciente participacion periodicos peso "
    "pies positivo presion proximo recientes regular relevantes renal rutina semanas sintomas "
    "test tipo tratamiento ui ultimo ultimos uso varon velocidad vfg "
    "dializada dializado gestante hemodializada hemodializado insulinizada insulinizado "
    "insulinodependiente insulinorrequirente"
)

_LABELS = "datos contacto nombre telefono fono celular correo email mail electronico rut"

_CONNECTORS = (
    "a al ante cada como con cuando desde durante e el en entre es esta hace hasta hoy le lo mas "
    "muy nuevos o otro otros para pero por porque que quien se segun sobre su sus tras un una y ya"
)

NEVER_HIDDEN = (
    RELATIVES | TITLES | _words(f"{_NEGATIONS} {_VERBS} {_CLINICAL_WORDS} {_LABELS} {_CONNECTORS}")
)


def _read_first_names() -> frozenset[str]:
    """Returns the list of first names, without its comments."""
    lines = (resources.files(__package__) / "common_names.txt").read_text("utf-8").splitlines()
    return frozenset(fold(line) for line in lines if not line.startswith("#"))


# Written by us. All are among the 150 most frequent of the births registered in Chile in 2017,
# counting together the forms with and without accents:
# https://www.emol.com/especiales/2018/actualidad/nacional/ranking-apellidos/RankingApellidos2017.json
# Left out, because in a clinical note they can also be something else:
# - words: "Rojas", "Flores", "Reyes", "Romero", "Bustos"
# - a score, a classification and a disease: "Alvarado", "Medina", "Moya"
_COMMON_SURNAMES = _words(
    "acevedo acuna aguilar aguilera alarcon alfaro alvarez arancibia aravena araya arias "
    "arriagada astudillo bustamante cabrera caceres calderon cardenas carrasco carvajal castro "
    "chavez cifuentes contreras cornejo diaz donoso escobar espinoza farias fernandez figueroa "
    "gajardo gallardo garcia garrido godoy gomez gonzalez gutierrez guzman henriquez hernandez "
    "herrera inostroza jara jimenez leiva lopez maldonado martinez mendez mendoza miranda molina "
    "munoz navarrete navarro nunez ojeda olivares orellana ortega ortiz osorio pacheco perez "
    "pizarro poblete ponce quezada ramirez riquelme rodriguez ruiz saavedra saez salazar sanchez "
    "sandoval sanhueza sepulveda silva soto tapia troncoso ulloa valdes valenzuela vargas "
    "vasquez velasquez venegas vergara vidal villalobos villarroel yanez zapata zuniga"
)

COMMON_NAMES = _read_first_names() | _COMMON_SURNAMES
