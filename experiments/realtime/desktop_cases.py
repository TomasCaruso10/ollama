"""Unseen task variants. Setup and user messages only, no actions or answers."""

# The reference document is visible only as part of the ordinary desktop.
# Neither identifiers nor its text go into the request. The second instance
# of each task has exactly the same user instruction.
PAIR_FAMILIES = {
    "copy": (
        "text",
        {"note.txt": "Borrador\n"},
        "Reemplazá todo el texto de la nota derecha por la primera línea de la nota izquierda y guardá la de la derecha. No edites la izquierda.",
        ("Puerto 46", "Valle 73"),
    ),
    "math": (
        "calc",
        {},
        "En la calculadora de la derecha resolvé exactamente la cuenta que está escrita en la nota izquierda. Dejá el resultado visible.",
        ("64 + 28", "92 - 16"),
    ),
    "organize": (
        "files",
        {"lago.txt": "Agua\n"},
        "En la ventana de archivos a la derecha creá una carpeta con el nombre que aparece en la nota izquierda. Conservá el resto.",
        ("Oeste", "Norte"),
    ),
    "retag": (
        "files",
        {"alfa.txt": "36\n", "beta.txt": "48\n"},
        "La nota a la izquierda muestra primero el nombre actual y debajo el nombre nuevo. En Archivos renombrá solamente ese archivo y conservá el otro.",
        ("alfa.txt\nsol.txt", "beta.txt\nmar.txt"),
    ),
    "transfer": (
        "sheet",
        {},
        "Copiá en la celda A1 de la planilla de la derecha la fórmula que figura en la nota izquierda. Confirmala para que se vea el resultado.",
        ("=13*7", "=58+32"),
    ),
}

PAIRS = {
    key + suffix: (program, files, task, None, value + "\n")
    for key, (program, files, task, values) in PAIR_FAMILIES.items()
    for suffix, value in zip("ab", values, strict=True)
}

VALIDATION = {
    "letter": (
        "text",
        {"note.txt": "Entregar el lunes\n"},
        "Cambiá todo el contenido de la nota por Entregar el jueves y guardá los cambios.",
    ),
    "account": (
        "calc",
        {},
        "Usá la calculadora para resolver 83 menos 26. Dejá el resultado a la vista.",
    ),
    "place": (
        "files",
        {"ruta.txt": "Sur\n"},
        "En la ubicación actual creá una carpeta llamada Bosque. No muevas los demás archivos.",
    ),
    "name": (
        "files",
        {"norte.txt": "28\n", "pasto.txt": "41\n"},
        "Cambiá el nombre del archivo que está a la izquierda a valle.txt. Conservá la extensión txt y dejá el otro intacto.",
    ),
    "cell": (
        "sheet",
        {},
        "En la celda A1 ingresá la fórmula =81/3 y confirmala para que se vea el resultado.",
    ),
    "memo": (
        "text",
        {"note.txt": "Reunion Lunes\n"},
        'Dejá solamente "Martes 12" en esta nota y guardala.',
    ),
    "balance": (
        "calc",
        {},
        "En la calculadora resolvé 56 menos 19 y dejá el resultado en pantalla.",
    ),
    "directory": (
        "files",
        {"mapa.txt": "Camino\n"},
        "Creá una carpeta llamada Sierra Sur en esta ubicación. Dejá intacto el archivo que ya está.",
    ),
    "retitle": (
        "files",
        {"azul.txt": "71\n", "pino.txt": "63\n"},
        "Renombrá el archivo de la izquierda a rio.txt, sin alterar el otro.",
    ),
    "grid": (
        "sheet",
        {},
        "Poné la fórmula =36+19 en B2 y confirmala para que se vea el resultado.",
    ),
}
