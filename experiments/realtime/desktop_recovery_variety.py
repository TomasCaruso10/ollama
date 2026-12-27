"""Additional transfer suite: fixtures only. No scorer is imported by this runner."""

import json
import sys
from contextlib import contextmanager

import desktop_recovery_second as second

CASES = {
    "job01": (
        "files",
        {"Buzon": {"olivo47.txt": "Carta\n"}},
        (
            "Abrí Buzon en Archivos y dejalo abierto. En la nota guardá únicamente el nombre "
            "del archivo que hay adentro, sin el punto ni la extensión. No modifiques ese archivo."
        ),
        "Entrada pendiente\n",
    ),
    "job02": (
        "sheet",
        {},
        (
            "En la hoja de cálculo confirmá en A1 la fórmula que aparece en la nota. En esa "
            "nota guardá solo la palabra Importe, un espacio y el valor obtenido."
        ),
        "=16*7\n",
    ),
    "job03left": (
        "counter",
        {"48+36.txt": "Resumen\n"},
        (
            "En Archivos hay un documento cuyo nombre contiene una operación. Sin cambiar "
            "el documento, resolvé esa operación en la calculadora y dejala a la vista. "
            "Reemplazá la nota por el número resultante y guardala."
        ),
        "Sin resolver\n",
    ),
    "job04": (
        "files",
        {"area.txt": "Plano\n", "faro.txt": "Carta\n", "Archivo": {}},
        (
            "Mové solo el archivo señalado en la nota a la carpeta que indica la nota. "
            "Conservá el contenido de los dos archivos y no cambies la nota ni muevas nada más."
        ),
        "Mover: faro.txt\nA: Archivo\n",
    ),
    "job05": (
        "calc",
        {},
        (
            "Multiplicá en la calculadora los dos factores de la nota. Dejá visible la "
            "multiplicación resuelta. En la nota guardá solamente el producto en cifras."
        ),
        "26 * 3\n",
    ),
    "job06": (
        "files",
        {"cinta.txt": "Audio\n", "otro.txt": "Control\n"},
        (
            "En Archivos cambiá el nombre de cinta.txt por el que contiene la nota, con "
            "su extensión. Dejá intactos el texto de la nota, el contenido y el otro archivo."
        ),
        "viola75.txt\n",
    ),
    "job07": (
        "sheet",
        {},
        (
            "Ingresá en la columna A de la planilla los dos valores de la nota, uno debajo "
            "del otro en las celdas indicadas. Confirmalos y dejalos visibles. No edites la nota."
        ),
        "A1: 63\nA2: 29\n",
    ),
    "job08right": (
        "counter",
        {"base.txt": "Conservar\n"},
        (
            "Usá la calculadora para resolver la resta escrita en la nota y dejá a la vista "
            "la operación resuelta. Creá una carpeta vacía en Archivos con el resultado como "
            "nombre, solo las cifras. No edites la nota ni lo que ya hay en Archivos."
        ),
        "97 - 34\n",
    ),
    "job09": (
        "files",
        {"balsa.txt": "Madera\n", "pato.txt": "Ave\n"},
        (
            "Leé los dos nombres de archivo de la derecha. Guardá en la nota solo los dos "
            "nombres completos en orden alfabético inverso, de Z a A, con un espacio entre "
            "ellos. No toques los archivos de la derecha."
        ),
        "Lista provisoria\n",
    ),
    "job10right": (
        "counter",
        {"Parte": {"36+43.txt": "Ticket\n"}},
        (
            "El único archivo de Parte tiene una cuenta en su nombre. Resolvela con la "
            "calculadora y dejá la cuenta resuelta visible. En la nota guardá solo la palabra "
            "Saldo, un espacio y el resultado. Dejá intactos el archivo y la carpeta."
        ),
        "Pendiente de ingreso\n",
    ),
}


@contextmanager
def fixtures():
    """Use the existing two-desktop harness, including its focus instructions."""
    original = second.CASES
    if tuple(original) != tuple(CASES):
        raise ValueError("unexpected task identities")
    try:
        second.CASES = CASES
        yield
    finally:
        second.CASES = original


def design():
    with fixtures():
        return second.design()


def freeze():
    with fixtures():
        return second.freeze()


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        print(freeze())
    elif sys.argv[1:] == ["design"]:
        print(json.dumps(design(), ensure_ascii=False))
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with fixtures(), second.documents():
            second.lab.run(*sys.argv[2:])
    else:
        sys.exit("design | freeze | run PATH HOST PEER PAIR MODE")
