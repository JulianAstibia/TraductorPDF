
from pathlib import Path

from pdf_engine.procesador import ProcesadorPDF


PDF_ORIGINAL = Path("test_files/Prueba.pdf")
PDF_SALIDA = Path("test_files/Prueba_traducida.pdf")


if __name__ == "__main__":
    procesador = ProcesadorPDF()

    procesador.procesar(
        pdf_original=PDF_ORIGINAL,
        pdf_salida=PDF_SALIDA,
    )
