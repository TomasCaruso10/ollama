"""Final transfer tasks. No private answer keys are passed to the controller."""

import json
import sys
from contextlib import contextmanager

import desktop_recovery_second as second

CASES = {
    "job01": (
        "files",
        {"Turnos": {"dulce52.txt": "Lunes\n"}},
        "Abrí Turnos y dejá la carpeta a la vista. En la nota guardá únicamente el nombre de su documento sin la extensión, conservando el original.",
        "Cita pendiente\n",
    ),
    "job02": (
        "sheet",
        {},
        "Copiá la fórmula de la nota en la celda A1 de Calc y confirmala. Dejá la nota guardada con el texto Neto, un espacio y el valor numérico que resultó.",
        "=13*8\n",
    ),
    "job03left": (
        "counter",
        {"62+33.txt": "Resumen\n"},
        "Usá como cuenta el nombre del archivo de texto, sin la extensión. Resolvela en la calculadora, dejala visible y guardá únicamente su resultado en la nota. Conservá el archivo.",
        "Resumen sin calcular\n",
    ),
    "job04": (
        "files",
        {"lirio.txt": "Flor\n", "menta.txt": "Hoja\n", "Envio": {}},
        "Leé la nota y mové solamente el archivo mencionado a la carpeta de destino indicada. Conservá la nota, los contenidos y la posición del otro archivo.",
        "Archivo: lirio.txt\nDestino: Envio\n",
    ),
    "job05": (
        "calc",
        {},
        "Resolvé en la calculadora la diferencia escrita en la nota. Mantené esa operación resuelta en pantalla y en la misma nota guardá solo el resultado numérico.",
        "126 - 59\n",
    ),
    "job06": (
        "files",
        {"acta.txt": "Acta\n", "otro.txt": "Control\n"},
        "Renombrá acta.txt con el nombre completo que aparece en la nota. La nota y el otro documento deben quedar iguales. No cambies los contenidos.",
        "pampa37.txt\n",
    ),
    "job07": (
        "sheet",
        {},
        "Completá y confirmá las dos celdas de la primera columna con los valores de la nota, según indica cada línea. Dejalas a la vista y no edites la nota.",
        "A1: 35\nA2: 72\n",
    ),
    "job08right": (
        "counter",
        {"control.txt": "Original\n"},
        "Hacé la suma de la nota en la calculadora y dejala resuelta a la vista. En Archivos creá una carpeta vacía de nombre igual al resultado en cifras. Conservá la nota y los archivos.",
        "28 + 69\n",
    ),
    "job09": (
        "files",
        {"isla.txt": "Isla\n", "polo.txt": "Polo\n"},
        "Armá y guardá en la nota la lista de los dos documentos de Archivos: nombres completos en orden alfabético de A a Z, separados por una coma y un espacio. Sin otro texto. Conservá los documentos.",
        "Dos documentos\n",
    ),
    "job10right": (
        "counter",
        {"Giros": {"94-32.txt": "Pago\n"}},
        "Buscá en Giros un archivo con una cuenta en el nombre. Dejala resuelta en la calculadora y guardá en la nota solo Pago, un espacio y el número obtenido. No cambies la carpeta ni el archivo.",
        "Falta calcular\n",
    ),
}


@contextmanager
def documents():
    previous = second.CASES
    try:
        second.CASES = CASES
        with second.documents():
            yield
    finally:
        second.CASES = previous


def design():
    with documents():
        return [second.lab.plan(i) for i in range(1, 6)]


if __name__ == "__main__":
    if sys.argv[1:] == ["design"]:
        print(json.dumps(design(), ensure_ascii=False))
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with documents():
            second.lab.run(*sys.argv[2:])
    else:
        sys.exit("design | run PATH HOST PEER PAIR MODE")
