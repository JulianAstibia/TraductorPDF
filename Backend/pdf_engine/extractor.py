
import pymupdf


def extraer_bloques(pdf_path: str) -> list[dict]:
    """
    Extrae los bloques de texto de un PDF.

    Conserva la página, las coordenadas y las propiedades
    tipográficas de cada fragmento de texto.
    """

    bloques_extraidos = []

    with pymupdf.open(pdf_path) as documento:
        for numero_pagina, pagina in enumerate(documento):
            datos = pagina.get_text("dict")

            for bloque in datos["blocks"]:
                if "lines" not in bloque:
                    continue

                spans = [
                    span
                    for linea in bloque["lines"]
                    for span in linea["spans"]
                    if span["text"].strip()
                ]

                if not spans:
                    continue

                texto = "\n".join(
                    "".join(
                        span["text"]
                        for span in linea["spans"]
                    )
                    for linea in bloque["lines"]
                ).strip()

                if not texto:
                    continue

                bloques_extraidos.append({
                    "pagina": numero_pagina,
                    "texto": texto,
                    "bbox": bloque["bbox"],
                    "spans": [
                        {
                            "texto": span["text"],
                            "bbox": span["bbox"],
                            "fuente": span["font"],
                            "tamaño": span["size"],
                            "color": span["color"],
                            "flags": span["flags"],
                        }
                        for span in spans
                    ],
                })

    return bloques_extraidos
