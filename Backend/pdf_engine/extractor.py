
import pymupdf


def detectar_alineacion(
    lineas: list[dict],
    ancho_pagina: float,
    bbox_bloque: tuple,
) -> str:
    """
    Estima la alineación a partir de la posición de las líneas.

    Devuelve: izquierda, centro, derecha o indeterminada.
    """
    if not lineas:
        return "indeterminada"

    tolerancia = max(2.0, ancho_pagina * 0.005)

    posiciones = [linea["bbox"] for linea in lineas]
    inicios = [bbox[0] for bbox in posiciones]
    finales = [bbox[2] for bbox in posiciones]
    centros = [(bbox[0] + bbox[2]) / 2 for bbox in posiciones]

    variacion_inicio = max(inicios) - min(inicios)
    variacion_final = max(finales) - min(finales)
    variacion_centro = max(centros) - min(centros)

    # Con varias líneas, comparamos sus bordes y centros.
    if len(lineas) >= 2:
        if (
            variacion_centro <= tolerancia
            and variacion_inicio > tolerancia
            and variacion_final > tolerancia
        ):
            return "centro"

        if (
            variacion_inicio <= tolerancia
            and variacion_final > tolerancia
        ):
            return "izquierda"

        if (
            variacion_final <= tolerancia
            and variacion_inicio > tolerancia
        ):
            return "derecha"

        # Bordes inicial y final estables pueden indicar texto justificado,
        # pero también otros casos que no podemos distinguir con seguridad.
        return "indeterminada"

    # Una sola línea no permite comparar varias posiciones.
    # Como aproximación, comprobamos si está cerca del centro de la página.
    x0, _, x1, _ = bbox_bloque
    centro_bloque = (x0 + x1) / 2

    if abs(centro_bloque - ancho_pagina / 2) <= tolerancia:
        return "centro"

    return "indeterminada"


def extraer_bloques(pdf_path: str) -> list[dict]:
    bloques_extraidos = []

    with pymupdf.open(pdf_path) as documento:
        for numero_pagina, pagina in enumerate(documento):
            datos = pagina.get_text("dict")
            ancho_pagina = pagina.rect.width
            alto_pagina = pagina.rect.height

            for bloque in datos["blocks"]:
                if "lines" not in bloque:
                    continue

                lineas_extraidas = []
                spans_extraidos = []

                for linea in bloque["lines"]:
                    spans_validos = [
                        span
                        for span in linea["spans"]
                        if span["text"].strip()
                    ]

                    if not spans_validos:
                        continue

                    texto_linea = "".join(
                        span["text"] for span in linea["spans"]
                    ).strip()

                    if not texto_linea:
                        continue

                    # Calculamos el rectángulo de la línea a partir
                    # de los rectángulos de sus fragmentos de texto.
                    cajas = [
                        span["bbox"] for span in spans_validos
                    ]

                    bbox_linea = (
                        min(caja[0] for caja in cajas),
                        min(caja[1] for caja in cajas),
                        max(caja[2] for caja in cajas),
                        max(caja[3] for caja in cajas),
                    )

                    lineas_extraidas.append({
                        "texto": texto_linea,
                        "bbox": bbox_linea,
                    })

                    for span in spans_validos:
                        spans_extraidos.append({
                            "texto": span["text"],
                            "bbox": span["bbox"],
                            "fuente": span["font"],
                            "tamaño": span["size"],
                            "color": span["color"],
                            "flags": span["flags"],
                        })

                if not lineas_extraidas:
                    continue

                texto = "\n".join(
                    linea["texto"] for linea in lineas_extraidas
                ).strip()

                if not texto:
                    continue

                bbox_bloque = bloque["bbox"]

                alineacion = detectar_alineacion(
                    lineas=lineas_extraidas,
                    ancho_pagina=ancho_pagina,
                    bbox_bloque=bbox_bloque,
                )

                bloques_extraidos.append({
                    "pagina": numero_pagina,
                    "texto": texto,
                    "bbox": bbox_bloque,
                    "spans": spans_extraidos,
                    "lineas": lineas_extraidas,
                    "pagina_ancho": ancho_pagina,
                    "pagina_alto": alto_pagina,
                    "alineacion": alineacion,
                })

    return bloques_extraidos
