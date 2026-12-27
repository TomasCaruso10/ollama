"""Fresh multi-program fixtures. No verification logic in the runner."""

import json
import sys
from contextlib import contextmanager

import desktop_recovery_second as second

CASES = {
    "job01": (
        "files",
        {"Avisos": {"cedro86.txt": "Parte\n"}},
        (
            "Dejá abierta la carpeta Avisos y guardá en la nota solo el nombre completo, "
            "con extensión, del único archivo que contiene. Conservá ese archivo intacto."
        ),
        "Listado provisorio\n",
    ),
    "job02": (
        "sheet",
        {},
        (
            "Confirmá en A1 de la planilla la fórmula que está escrita en la nota. "
            "Reemplazá la nota por la palabra Total, un espacio y el resultado. Guardá la nota."
        ),
        "=39+27\n",
    ),
    "job03left": (
        "counter",
        {"76-34.txt": "Entrada\n"},
        (
            "El nombre del documento en Archivos indica una cuenta. Hacela en la calculadora "
            "y conservá la operación resuelta a la vista. Guardá en la nota solo el resultado, "
            "sin modificar el documento."
        ),
        "Resultado pendiente\n",
    ),
    "job04": (
        "files",
        {"costa.txt": "Parte\n", "junco.txt": "Ficha\n", "Salida": {}},
        (
            "La nota indica un archivo y su destino. Trasladá únicamente el indicado. "
            "No edites la nota, no cambies los contenidos y dejá el otro archivo donde está."
        ),
        "Mover: costa.txt\nDestino: Salida\n",
    ),
    "job05": (
        "calc",
        {},
        (
            "Hacé la multiplicación de la nota en la calculadora, sin borrar la cuenta "
            "resuelta. Guardá en la nota exclusivamente el número que dio."
        ),
        "18 * 6\n",
    ),
    "job06": (
        "files",
        {"ruta.txt": "Mapa\n", "turno.txt": "Control\n"},
        (
            "Cambiá el nombre de ruta.txt por el texto completo de la nota. Mantené los "
            "contenidos, la nota y el otro archivo sin cambios."
        ),
        "humo83.txt\n",
    ),
    "job07": (
        "sheet",
        {},
        (
            "Pasá los dos valores de la nota a sus celdas indicadas en la primera fila "
            "de la hoja. Confirmá ambas, dejalas visibles y conservá la nota."
        ),
        "A1: 47\nB1: 62\n",
    ),
    "job08right": (
        "counter",
        {"parte.txt": "Registro\n"},
        (
            "Resolvé en la calculadora la resta de la nota. Dejá la operación con su "
            "resultado visible y creá una carpeta vacía que se llame como ese resultado, "
            "solo el número. No modifiques la nota ni los archivos existentes."
        ),
        "82 - 35\n",
    ),
    "job09": (
        "files",
        {"campo.txt": "Campo\n", "zanja.txt": "Zanja\n"},
        (
            "Guardá en la nota únicamente los dos nombres completos de Archivos, de Z a A, "
            "separados por un espacio. No cambies los archivos de lugar ni los edites."
        ),
        "Inventario sin terminar\n",
    ),
    "job10right": (
        "counter",
        {"Vales": {"24+59.txt": "Detalle\n"}},
        (
            "Dentro de Vales hay un documento cuyo nombre indica una operación. Hacela "
            "en la calculadora y dejala resuelta a la vista. Guardá en la nota solamente "
            "la palabra Monto, un espacio y el resultado. No alteres Vales ni el documento."
        ),
        "A calcular\n",
    ),
}


@contextmanager
def fixtures():
    original = second.CASES
    if tuple(original) != tuple(CASES):
        raise ValueError("unexpected fixture order")
    try:
        second.CASES = CASES
        yield
    finally:
        second.CASES = original


def design():
    with fixtures():
        return second.design()


if __name__ == "__main__":
    if sys.argv[1:] == ["design"]:
        print(json.dumps(design(), ensure_ascii=False))
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with fixtures(), second.documents():
            second.lab.run(*sys.argv[2:])
    else:
        sys.exit("design | run PATH HOST PEER PAIR MODE")
