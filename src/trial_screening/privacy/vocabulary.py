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

TITLES = _words("sr sra srta senor senora senorita dr dra doctor doctora don dona")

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

# From the criteria of the study and the notes without an official answer.
_CLINICAL_WORDS = (
    "acido actividad actualmente adherencia alimentacion ambulatorio ano anos antecedentes "
    "arterial atorvastatina ayunas clinico clinicos colesterol control controlada controles "
    "creatinina diabetes diabetica diabetico diagnosticada diagnosticado diagnostico diarios dm "
    "edad embarazada embarazo empagliflozina estable estimada estudio estudios examen examenes "
    "femenina femenino filtracion fisica fisico funcion glargina glicemia glicosilada glomerular "
    "grave habitos hallazgos hemoglobina hipertension hombre horas importancia insuficiencia "
    "insulina ldl lesiones linagliptina losartan manana masculina masculino medicamentos mellitus "
    "metformina mujer noche nph paciente participacion periodicos peso pies positivo presion "
    "proximo recientes regular relevantes renal rutina semanas sintomas test tipo tratamiento ui "
    "ultimo ultimos uso varon velocidad vfg"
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


# Written by us, without an external source: frequent in Chile, and not a common word nor a
# clinical term. "Rojas", "Flores" or "Reyes" are left out for that reason.
_COMMON_SURNAMES = _words(
    "alvarez araya cardenas carrasco castro contreras diaz espinoza fernandez figueroa garcia "
    "gomez gonzalez gutierrez guzman hernandez herrera jimenez lopez maldonado martinez miranda "
    "munoz nunez orellana ortiz perez pizarro ramirez riquelme rodriguez sanchez sandoval "
    "sepulveda silva soto valenzuela vasquez vergara zuniga"
)

COMMON_NAMES = _read_first_names() | _COMMON_SURNAMES
