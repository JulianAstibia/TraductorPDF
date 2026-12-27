import re
from pathlib import Path

import pymupdf


def _clave_orden_natural(nombre: str) -> tuple[tuple[int, int | str], ...]:
    partes = re.split(r"(\d+)", nombre.casefold())
    return tuple(
        (0, int(parte)) if parte.isdigit() else (1, parte)
        for parte in partes
    )


def unir_pdfs(
    carpeta_entrada: str | Path,
    pdf_salida: str | Path,
) -> Path:
    """Une los PDF de una carpeta en orden natural por nombre de archivo."""
    carpeta_entrada = Path(carpeta_entrada)
    pdf_salida = Path(pdf_salida)

    if not carpeta_entrada.is_dir():
        raise FileNotFoundError(
            f"No se encontró la carpeta con los PDF: {carpeta_entrada}"
        )

    ruta_salida = pdf_salida.resolve()
    archivos_pdf = sorted(
        (
            archivo
            for archivo in carpeta_entrada.iterdir()
            if archivo.is_file()
            and archivo.suffix.casefold() == ".pdf"
            and archivo.resolve() != ruta_salida
        ),
        key=lambda archivo: _clave_orden_natural(archivo.name),
    )
    if not archivos_pdf:
        raise ValueError(
            f"No se encontraron archivos PDF en {carpeta_entrada}."
        )

    with pymupdf.open() as resultado:
        for archivo in archivos_pdf:
            with pymupdf.open(archivo) as documento:
                resultado.insert_pdf(documento)

        pdf_salida.parent.mkdir(parents=True, exist_ok=True)
        resultado.save(pdf_salida, garbage=4, deflate=True)

    return pdf_salida
