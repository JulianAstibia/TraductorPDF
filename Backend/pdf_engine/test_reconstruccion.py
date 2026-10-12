
from pathlib import Path

from pdf_engine.extractor import extraer_bloques
from pdf_engine.reconstructor import ReconstructorPDF


PDF_ORIGINAL = Path("test_files/Prueba.pdf")
PDF_SALIDA = Path("test_files/Prueba_traducida_bloque.pdf")

TEXTO_ORIGINAL = "ABOUT ME"
TEXTO_TRADUCIDO = "SOBRE MÍ"


def probar_reconstruccion():
    bloques = extraer_bloques(str(PDF_ORIGINAL))

    bloque_objetivo = next(
        (
            bloque
            for bloque in bloques
            if bloque["texto"].strip() == TEXTO_ORIGINAL
        ),
        None,
    )

    if bloque_objetivo is None:
        raise ValueError(
            f"No se encontró el bloque: {TEXTO_ORIGINAL}"
        )

    reconstructor = ReconstructorPDF()

    reconstructor.reconstruir(
        pdf_original=PDF_ORIGINAL,
        pdf_salida=PDF_SALIDA,
        bloques=[bloque_objetivo],
        traducciones=[TEXTO_TRADUCIDO],
    )

    print(f"PDF generado: {PDF_SALIDA}")
    print(f"Texto original: {TEXTO_ORIGINAL}")
    print(f"Texto traducido: {TEXTO_TRADUCIDO}")


if __name__ == "__main__":
    probar_reconstruccion()
