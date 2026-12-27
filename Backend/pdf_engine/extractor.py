
from typing import Optional

import numpy as np
import pymupdf


ESCALA_OCR = 2.0
PUNTAJE_OCR_MINIMO = 0.5


def _crear_lector_ocr():
    from rapidocr import RapidOCR

    return RapidOCR()


def _estimar_estilo_ocr(
    imagen_rgb: np.ndarray,
    caja_pixeles: tuple[float, float, float, float],
    caja_pdf: tuple[float, float, float, float],
    alto_texto: float,
    bloques_nativos: list[dict],
) -> dict:
    x0, y0, x1, y1 = map(int, caja_pixeles)
    recorte = imagen_rgb[
        max(0, y0):min(imagen_rgb.shape[0], y1),
        max(0, x0):min(imagen_rgb.shape[1], x1),
    ]
    if recorte.size:
        borde = np.concatenate((
            recorte[0, :, :],
            recorte[-1, :, :],
            recorte[:, 0, :],
            recorte[:, -1, :],
        ))
        fondo = np.median(borde, axis=0)
        distancia = np.linalg.norm(
            recorte.astype(np.float32) - fondo,
            axis=2,
        )
        ruido = float(np.percentile(
            np.linalg.norm(borde.astype(np.float32) - fondo, axis=1),
            90,
        ))
        mascara_tinta = distancia > max(35.0, ruido + 20.0)
        pixeles_tinta = recorte[mascara_tinta]
    else:
        mascara_tinta = np.empty((0, 0), dtype=bool)
        pixeles_tinta = np.empty((0, 3), dtype=np.uint8)

    color_rgb = (
        np.median(pixeles_tinta, axis=0).astype(int)
        if len(pixeles_tinta)
        else np.array((0, 0, 0))
    )
    color = (
        (int(color_rgb[0]) << 16)
        | (int(color_rgb[1]) << 8)
        | int(color_rgb[2])
    )
    densidad_tinta = (
        float(mascara_tinta.mean()) if mascara_tinta.size else 0.0
    )

    span_cercano = None
    distancia_minima = float("inf")
    centro_x = (caja_pdf[0] + caja_pdf[2]) / 2
    centro_y = (caja_pdf[1] + caja_pdf[3]) / 2
    for bloque in bloques_nativos:
        bbox = bloque["bbox"]
        centro_bloque_x = (bbox[0] + bbox[2]) / 2
        centro_bloque_y = (bbox[1] + bbox[3]) / 2
        distancia_bloque = (
            (centro_x - centro_bloque_x) ** 2
            + (centro_y - centro_bloque_y) ** 2
        )
        if distancia_bloque < distancia_minima and bloque.get("spans"):
            span_cercano = bloque["spans"][0]
            distancia_minima = distancia_bloque

    fuente = span_cercano.get("fuente", "Helvetica") if span_cercano else "Helvetica"
    flags = span_cercano.get("flags", 0) if span_cercano else 0
    if densidad_tinta > 0.14:
        flags |= 16

    return {
        "tamaño": max(4, alto_texto / 0.75),
        "fuente": fuente,
        "color": color,
        "flags": flags,
    }


def _bloque_nativo_solapado(
    caja_ocr: pymupdf.Rect,
    bloques_nativos: list[dict],
) -> Optional[dict]:
    area_ocr = caja_ocr.width * caja_ocr.height
    if area_ocr <= 0:
        return None

    mejor_bloque = None
    mejor_solapamiento = 0.35
    for bloque in bloques_nativos:
        interseccion = caja_ocr & pymupdf.Rect(bloque["bbox"])
        area_interseccion = interseccion.width * interseccion.height
        solapamiento = area_interseccion / area_ocr
        if solapamiento >= 0.35 and (
            mejor_bloque is None or solapamiento > mejor_solapamiento
        ):
            mejor_bloque = bloque
            mejor_solapamiento = solapamiento

    return mejor_bloque


def _extraer_bloques_ocr(
    pagina,
    numero_pagina: int,
    bloques_nativos: list[dict],
    lector_ocr,
) -> list[dict]:
    pixmap = pagina.get_pixmap(
        matrix=pymupdf.Matrix(ESCALA_OCR, ESCALA_OCR),
        alpha=False,
    )
    imagen_rgb = np.frombuffer(
        pixmap.samples,
        dtype=np.uint8,
    ).reshape(pixmap.height, pixmap.width, pixmap.n)

    import cv2

    imagen_bgr = cv2.cvtColor(imagen_rgb, cv2.COLOR_RGB2BGR)
    resultado = lector_ocr(imagen_bgr)
    if resultado.boxes is None:
        return []

    escala_x = pixmap.width / pagina.rect.width
    escala_y = pixmap.height / pagina.rect.height
    bloques_ocr = []

    for caja, texto, puntaje in zip(
        resultado.boxes,
        resultado.txts,
        resultado.scores,
    ):
        texto = texto.strip()
        if (
            puntaje < PUNTAJE_OCR_MINIMO
            or not texto
            or not any(caracter.isalpha() for caracter in texto)
        ):
            continue

        puntos_x = [float(punto[0]) for punto in caja]
        puntos_y = [float(punto[1]) for punto in caja]
        rect = pymupdf.Rect(
            pagina.rect.x0 + min(puntos_x) / escala_x,
            pagina.rect.y0 + min(puntos_y) / escala_y,
            pagina.rect.x0 + max(puntos_x) / escala_x,
            pagina.rect.y0 + max(puntos_y) / escala_y,
        )
        rect &= pagina.rect

        bloque_nativo = _bloque_nativo_solapado(rect, bloques_nativos)
        if bloque_nativo is not None:
            regiones = bloque_nativo.setdefault("regiones_imagen", [])
            caja_imagen = tuple(rect)
            rect_imagen = pymupdf.Rect(caja_imagen)
            fusionada = False
            for indice, region in enumerate(regiones):
                rect_region = pymupdf.Rect(region)
                interseccion = rect_imagen & rect_region
                area_menor = min(
                    rect_imagen.width * rect_imagen.height,
                    rect_region.width * rect_region.height,
                )
                if area_menor and (
                    interseccion.width * interseccion.height / area_menor
                    >= 0.5
                ):
                    regiones[indice] = tuple(rect_region | rect_imagen)
                    fusionada = True
                    break
            if not fusionada:
                regiones.append(caja_imagen)
            continue

        estilo = _estimar_estilo_ocr(
            imagen_rgb,
            (
                min(puntos_x),
                min(puntos_y),
                max(puntos_x),
                max(puntos_y),
            ),
            tuple(rect),
            rect.height,
            bloques_nativos,
        )
        bloques_ocr.append({
            "pagina": numero_pagina,
            "texto": texto,
            "bbox": tuple(rect),
            "spans": [estilo],
            "lineas": [{"texto": texto, "bbox": tuple(rect)}],
            "pagina_ancho": pagina.rect.width,
            "pagina_alto": pagina.rect.height,
            "alineacion": detectar_alineacion(
                [{"texto": texto, "bbox": tuple(rect)}],
                pagina.rect.width,
                tuple(rect),
            ),
            "texto_en_imagen": True,
            "escala_ocr": ESCALA_OCR,
        })

    return bloques_ocr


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
    lector_ocr = None

    with pymupdf.open(pdf_path) as documento:
        for numero_pagina, pagina in enumerate(documento):
            inicio_bloques_pagina = len(bloques_extraidos)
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

            bloques_nativos = bloques_extraidos[inicio_bloques_pagina:]
            if pagina.get_images(full=True):
                for bloque in bloques_nativos:
                    bloque["regiones_imagen"] = [
                        linea["bbox"] for linea in bloque.get("lineas", [])
                    ] or [bloque["bbox"]]
                    bloque["escala_ocr"] = ESCALA_OCR

                if lector_ocr is None:
                    lector_ocr = _crear_lector_ocr()
                bloques_extraidos.extend(
                    _extraer_bloques_ocr(
                        pagina,
                        numero_pagina,
                        bloques_nativos,
                        lector_ocr,
                    )
                )

    return bloques_extraidos
