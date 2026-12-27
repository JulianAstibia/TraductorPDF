"""Interfaz de línea de comandos para las herramientas de PDF."""

import argparse
from pathlib import Path
from typing import Sequence


CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
CARPETA_ENTRADA = CARPETA_PROYECTO / "entrada"
CARPETA_SALIDA = CARPETA_PROYECTO / "salida"
CARPETA_UNIR = CARPETA_PROYECTO / "unir"


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Traduce y divide archivos PDF localmente."
    )
    comandos = parser.add_subparsers(dest="comando", required=True)

    traducir = comandos.add_parser(
        "traducir",
        help="Traduce un PDF del inglés al español.",
    )
    traducir.add_argument(
        "entrada",
        type=Path,
        help=(
            "PDF que se traducirá. Si indicas solo el nombre, "
            "se busca en la carpeta entrada del proyecto."
        ),
    )
    traducir.add_argument(
        "-o",
        "--salida",
        type=Path,
        help=(
            "Ruta del PDF traducido "
            "(por defecto, dentro de la carpeta salida del proyecto)."
        ),
    )

    dividir = comandos.add_parser(
        "dividir",
        help="Guarda un rango de páginas de un PDF.",
    )
    dividir.add_argument(
        "entrada",
        type=Path,
        help=(
            "PDF que se dividirá. Si indicas solo el nombre, "
            "se busca en la carpeta entrada del proyecto."
        ),
    )
    dividir.add_argument(
        "--desde",
        type=int,
        required=True,
        help="Primera página del rango (numeración desde 1).",
    )
    dividir.add_argument(
        "--hasta",
        type=int,
        required=True,
        help="Última página del rango, inclusive.",
    )
    dividir.add_argument(
        "-o",
        "--salida",
        type=Path,
        help="Ruta del PDF resultante.",
    )

    unir = comandos.add_parser(
        "unir",
        help="Une los PDF de la carpeta unir en un solo archivo.",
    )
    unir.add_argument(
        "-o",
        "--salida",
        type=Path,
        help="Ruta del PDF resultante (por defecto, salida/unido.pdf).",
    )
    return parser


def _ruta_salida(entrada: Path, sufijo: str) -> Path:
    return CARPETA_SALIDA / f"{entrada.stem}_{sufijo}.pdf"


def _resolver_entrada(entrada: Path) -> Path:
    if entrada.is_file():
        return entrada

    if not entrada.is_absolute() and entrada.parent == Path("."):
        entrada_en_carpeta = CARPETA_ENTRADA / entrada.name
        if entrada_en_carpeta.is_file():
            return entrada_en_carpeta

    return entrada


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = crear_parser()
    opciones = parser.parse_args(argumentos)

    if opciones.comando == "unir":
        from pdf_engine.unir import unir_pdfs

        salida = opciones.salida or CARPETA_SALIDA / "unido.pdf"
        unir_pdfs(CARPETA_UNIR, salida)
        print(f"PDF generado: {salida}")
        return 0

    entrada = _resolver_entrada(opciones.entrada)

    if not entrada.is_file():
        parser.error(
            f"No se encontró el PDF: {opciones.entrada}. "
            "Indica la ruta completa o coloca el archivo en la carpeta entrada."
        )

    if opciones.comando == "traducir":
        from pdf_engine.procesador import ProcesadorPDF

        salida = opciones.salida or _ruta_salida(
            entrada,
            "traducido",
        )
        ProcesadorPDF().procesar(entrada, salida)
        return 0

    from pdf_engine.divisor import dividir_pdf

    sufijo = f"paginas_{opciones.desde}-{opciones.hasta}"
    salida = opciones.salida or _ruta_salida(entrada, sufijo)
    dividir_pdf(
        entrada,
        salida,
        opciones.desde,
        opciones.hasta,
    )
    print(f"PDF generado: {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
