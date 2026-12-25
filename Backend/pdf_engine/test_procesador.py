
from pathlib import Path

from pdf_engine.procesador import ProcesadorPDF


PDF_ORIGINAL = Path("test_files/paginas_15_a_20.pdf")
PDF_SALIDA = Path("test_files/tsr02009 - 14-19 AD&D Monster Manual_traducida.pdf")


if __name__ == "__main__":
    procesador = ProcesadorPDF()

    procesador.procesar(
        pdf_original=PDF_ORIGINAL,
        pdf_salida=PDF_SALIDA,
    )
