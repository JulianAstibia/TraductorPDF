
from pathlib import Path

from pdf_engine.extractor import extraer_bloques
from pdf_engine.traductor import Traductor
from pdf_engine.reconstructor import ReconstructorPDF


class ProcesadorPDF:
    """Coordina la extracción, traducción y reconstrucción de un PDF."""

    def __init__(self):
        self.traductor = Traductor()
        self.reconstructor = ReconstructorPDF()

    def procesar(
        self,
        pdf_original: str | Path,
        pdf_salida: str | Path,
    ) -> None:
        pdf_original = Path(pdf_original)
        pdf_salida = Path(pdf_salida)

        # 1. Extraer los bloques de texto.
        bloques = extraer_bloques(str(pdf_original))

        if not bloques:
            raise ValueError(
                "No se encontraron bloques de texto en el PDF."
            )

        print(f"Bloques encontrados: {len(bloques)}")

        # 2. Traducir cada bloque.
        traducciones = []

        for indice, bloque in enumerate(bloques, start=1):
            texto = bloque["texto"]

            print(
                f"Traduciendo bloque {indice}/{len(bloques)}..."
            )

            traduccion = self.traductor.traducir(texto)
            traducciones.append(traduccion)

        # 3. Reconstruir el PDF con las traducciones.
        self.reconstructor.reconstruir(
            pdf_original=pdf_original,
            pdf_salida=pdf_salida,
            bloques=bloques,
            traducciones=traducciones,
        )

        print("Proceso de traducción finalizado.")
