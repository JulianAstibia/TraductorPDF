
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
        bloques_sin_cambio = []
        error_traduccion = None
        intervalo_progreso = max(1, len(bloques) // 100)

        for indice, bloque in enumerate(bloques, start=1):
            texto = bloque["texto"]

            if (
                indice == 1
                or indice % intervalo_progreso == 0
                or indice == len(bloques)
            ):
                print(f"Traduciendo bloque {indice}/{len(bloques)}...")

            try:
                traduccion = self.traductor.traducir(texto)
            except Exception as error:
                error_traduccion = (indice, error)
                print(
                    f"Error al traducir el bloque {indice}: "
                    f"{type(error).__name__}: {error}. "
                    "Se detiene la traducción."
                )
                break

            traducciones.append(traduccion)
            if (
                any(caracter.isalpha() for caracter in texto)
                and (
                    not traduccion.strip()
                    or traduccion.strip().casefold()
                    == texto.strip().casefold()
                )
            ):
                bloques_sin_cambio.append(
                    (indice, bloque["pagina"] + 1)
                )

        if error_traduccion and not traducciones:
            indice, error = error_traduccion
            raise RuntimeError(
                f"Falló la traducción del bloque {indice}; "
                "no hay traducciones previas para generar un PDF parcial."
            ) from error

        # 3. Reconstruir el PDF con las traducciones.
        reconstruccion_parcial = self.reconstructor.reconstruir(
            pdf_original=pdf_original,
            pdf_salida=pdf_salida,
            bloques=bloques[:len(traducciones)],
            traducciones=traducciones,
        )

        if error_traduccion:
            indice, _ = error_traduccion
            print(
                f"Se generó un PDF parcial en {pdf_salida}. "
                f"Se detuvo en el bloque {indice}; "
                f"traducciones completadas: {len(traducciones)}."
            )
        elif reconstruccion_parcial:
            print("Proceso finalizado con un PDF de reconstrucción parcial.")
        else:
            print("Proceso de traducción finalizado.")

        if bloques_sin_cambio:
            paginas_sin_cambio = sorted({
                pagina for _, pagina in bloques_sin_cambio
            })
            paginas = ", ".join(map(str, paginas_sin_cambio))
            print(
                f"El modelo dejó {len(bloques_sin_cambio)} bloques "
                f"con texto alfabético sin cambio (páginas {paginas})."
            )
