"""New synthetic documents for the two/three-window test. No answer key here.

Only the isolated runner's fixture registry receives documents. Application
code, keyboard grammar, camera, controller and evaluator are not replaced.
"""

import hashlib
import json
import sys
from contextlib import contextmanager

import desktop_recovery_transfer as lab

CASES = {
    "job01": (
        "files",
        {"Cofre": {"vela62.txt": "Vale\n"}},
        (
            "En Archivos, abrí Cofre y dejalo abierto. Anotá en el documento de la izquierda "
            "solo el nombre completo del único archivo de esa carpeta, con extensión. Guardá "
            "la nota. No cambies los archivos de Cofre."
        ),
        "Registro pendiente\n",
    ),
    "job02": (
        "sheet",
        {},
        (
            "Usá la fórmula de la nota en A1 de la hoja de cálculo y confirmala. Guardá en la "
            "nota únicamente el valor numérico que dio la fórmula."
        ),
        "=31*3\n",
    ),
    "job03left": (
        "counter",
        {"42+35.txt": "Remito\n"},
        (
            "El nombre del archivo de texto es una cuenta. Hacela en la calculadora, dejá la "
            "cuenta resuelta a la vista y guardá en la nota solo el resultado, sin tocar el archivo de la cuenta."
        ),
        "Saldo\n",
    ),
    "job04": (
        "files",
        {"rio.txt": "Agua\n", "mar.txt": "Sal\n", "Sur": {}},
        (
            "En Archivos trasladá el documento indicado a la carpeta de destino que figura en "
            "la nota. Dejá la nota y el resto del directorio tal cual."
        ),
        "Archivo: rio.txt\nDestino: Sur\n",
    ),
    "job05": (
        "calc",
        {},
        (
            "Hacé en la calculadora la resta que aparece en la nota. Dejá visible la operación "
            "resuelta y guardá esa misma nota con el número resultante, sin nada más."
        ),
        "136 - 48\n",
    ),
    "job06": (
        "files",
        {"ficha.txt": "Lote\n", "guia.txt": "Manual\n"},
        (
            "La nota contiene el nombre completo que debe tener ficha.txt. Hacé ese cambio de "
            "nombre en Archivos y conservá la nota y todos los contenidos intactos."
        ),
        "sur66.txt\n",
    ),
    "job07": (
        "sheet",
        {},
        (
            "Pasá los dos números de la nota a las celdas que se indican, confirmá ambos y dejalos "
            "visibles en la planilla. Conservá la nota sin cambios."
        ),
        "A1: 34\nB1: 67\n",
    ),
    "job08right": (
        "counter",
        {"guia.txt": "Manual\n"},
        (
            "Creá en Archivos una carpeta vacía que se llame como el resultado de la suma que "
            "aparece en la nota, solo el número. Hacé la cuenta en la calculadora y dejala resuelta "
            "a la vista. Conservá los archivos y la nota."
        ),
        "43 + 28\n",
    ),
    "job09": (
        "files",
        {"nube.txt": "Cielo\n", "cima.txt": "Monte\n"},
        (
            "En la nota de la izquierda, guardá solamente los dos nombres completos que ves en Archivos, "
            "en orden alfabético y separados por un espacio. No cambies esos archivos."
        ),
        "Listado\n",
    ),
    "job10right": (
        "counter",
        {"Cofre": {"84-25.txt": "Vale\n"}},
        (
            "En Cofre hay un solo archivo. Hacé en la calculadora la cuenta que figura en su nombre. "
            "Dejá el resultado a la vista y guardá la nota con el texto Total, un espacio y el número que "
            "obtuviste, sin nada más. Conservá Cofre y el archivo."
        ),
        "Total pendiente\n",
    ),
}


@contextmanager
def documents():
    if tuple(CASES) != tuple(lab.CASES):
        raise ValueError("unexpected case order")
    old = lab.CASES.copy()
    try:
        for key, (kind, files, request, note) in CASES.items():
            if old[key][0] != kind:
                raise ValueError("unexpected application")
            focus = lab.THREE if kind == "counter" else lab.FOCUS
            lab.CASES[key] = (kind, files, focus + request, note)
        yield
    finally:
        lab.CASES.update(old)


def design():
    with documents():
        return [lab.plan(i + 1) for i in range(len(lab.PAIRS))]


def freeze():
    return hashlib.sha256(json.dumps(design(), sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        print(freeze())
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with documents():
            lab.run(*sys.argv[2:])
    else:
        sys.exit("freeze | run PATH HOST PEER PAIR MODE")
