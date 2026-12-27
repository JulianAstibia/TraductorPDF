
from collections import defaultdict
from pathlib import Path

import pymupdf


class ReconstructorPDF:
    """Reemplaza bloques de texto de un PDF y guarda una copia."""

    @staticmethod
    def _redactar_bloques(pagina, trabajos: list[dict]) -> None:
        regiones_imagen = []
        for trabajo in trabajos:
            bloque = trabajo["bloque"]
            regiones = bloque.get("regiones_imagen")
            if bloque.get("texto_en_imagen") or regiones:
                regiones_imagen.extend(regiones or [bloque["bbox"]])

        for trabajo in trabajos:
            rect = pymupdf.Rect(trabajo["bloque"]["bbox"])
            area_borrado = pymupdf.Rect(
                rect.x0 - 1,
                rect.y0 - 1,
                rect.x1 + 1,
                rect.y1 + 1,
            )
            pagina.add_redact_annot(area_borrado, fill=None)

        pagina.apply_redactions(images=0, graphics=0)

        if regiones_imagen:
            ReconstructorPDF._reconstruir_fondo_imagen(
                pagina,
                regiones_imagen,
            )

    @staticmethod
    def _reconstruir_fondo_imagen(
        pagina,
        regiones: list[tuple],
    ) -> None:
        import cv2
        import numpy as np

        escala = 3.0
        pixmap = pagina.get_pixmap(
            matrix=pymupdf.Matrix(escala, escala),
            alpha=False,
        )
        imagen_rgb = np.frombuffer(
            pixmap.samples,
            dtype=np.uint8,
        ).reshape(pixmap.height, pixmap.width, pixmap.n)
        imagen_gris = cv2.cvtColor(imagen_rgb, cv2.COLOR_RGB2GRAY)
        mascara_total = np.zeros(
            (pixmap.height, pixmap.width),
            dtype=np.uint8,
        )
        escala_x = pixmap.width / pagina.rect.width
        escala_y = pixmap.height / pagina.rect.height

        for bbox in regiones:
            rect = pymupdf.Rect(bbox)
            relleno_x = max(1.5, min(rect.height * 0.12, 3.0))
            relleno_y = max(1.5, min(rect.height * 0.18, 3.0))
            margen = max(5.0, relleno_y + 3.0)
            x0 = max(
                0,
                int((rect.x0 - pagina.rect.x0 - margen) * escala_x),
            )
            y0 = max(
                0,
                int((rect.y0 - pagina.rect.y0 - margen) * escala_y),
            )
            x1 = min(
                pixmap.width,
                int((rect.x1 - pagina.rect.x0 + margen) * escala_x) + 1,
            )
            y1 = min(
                pixmap.height,
                int((rect.y1 - pagina.rect.y0 + margen) * escala_y) + 1,
            )
            recorte = imagen_gris[y0:y1, x0:x1]
            if recorte.size == 0:
                continue

            alto_recorte, ancho_recorte = recorte.shape
            lado_kernel = min(
                31,
                max(7, int(rect.height * escala_y * 0.7) | 1),
            )
            lado_maximo = min(alto_recorte, ancho_recorte)
            if lado_maximo % 2 == 0:
                lado_maximo -= 1
            lado_kernel = min(lado_kernel, lado_maximo)
            if lado_kernel < 3:
                continue

            fondo_local = cv2.medianBlur(recorte, lado_kernel)
            borde = np.concatenate((
                recorte[0, :],
                recorte[-1, :],
                recorte[:, 0],
                recorte[:, -1],
            ))
            fondo_borde = float(np.median(borde))
            ruido_borde = float(np.median(np.abs(borde - fondo_borde)))
            umbral = max(35.0, min(90.0, ruido_borde * 2.5))
            diferencia_borde = cv2.absdiff(
                recorte,
                np.full_like(recorte, round(fondo_borde)),
            )
            diferencia_local = cv2.absdiff(recorte, fondo_local)
            mascara = cv2.bitwise_or(
                cv2.threshold(
                    diferencia_borde,
                    umbral,
                    255,
                    cv2.THRESH_BINARY,
                )[1],
                cv2.threshold(
                    diferencia_local,
                    max(28.0, umbral * 0.75),
                    255,
                    cv2.THRESH_BINARY,
                )[1],
            )

            texto_x0 = max(
                0,
                int(
                    (rect.x0 - pagina.rect.x0 - relleno_x) * escala_x
                ) - x0 - 1,
            )
            texto_y0 = max(
                0,
                int(
                    (rect.y0 - pagina.rect.y0 - relleno_y) * escala_y
                ) - y0 - 1,
            )
            texto_x1 = min(
                ancho_recorte,
                int(
                    (rect.x1 - pagina.rect.x0 + relleno_x) * escala_x
                ) - x0 + 2,
            )
            texto_y1 = min(
                alto_recorte,
                int(
                    (rect.y1 - pagina.rect.y0 + relleno_y) * escala_y
                ) - y0 + 2,
            )
            region_texto = np.zeros_like(recorte)
            region_texto[texto_y0:texto_y1, texto_x0:texto_x1] = 255
            mascara = cv2.bitwise_and(mascara, region_texto)
            mascara = cv2.dilate(
                mascara,
                np.ones((5, 5), dtype=np.uint8),
                iterations=1,
            )
            mascara = cv2.bitwise_and(mascara, region_texto)
            mascara_total[y0:y1, x0:x1] = cv2.bitwise_or(
                mascara_total[y0:y1, x0:x1],
                mascara,
            )

        if cv2.countNonZero(mascara_total) == 0:
            return

        imagen_restaurada = cv2.inpaint(
            imagen_rgb,
            mascara_total,
            5,
            cv2.INPAINT_TELEA,
        )

        imagen_bgr = cv2.cvtColor(
            imagen_restaurada,
            cv2.COLOR_RGB2BGR,
        )
        codificado, datos_png = cv2.imencode(".png", imagen_bgr)
        if not codificado:
            raise RuntimeError("No se pudo reconstruir el fondo del texto OCR.")

        pagina.insert_image(
            pagina.rect,
            stream=datos_png.tobytes(),
            keep_proportion=False,
            overlay=True,
        )

    @staticmethod
    def _estilo_traduccion(
        bloque: dict,
    ) -> tuple[str, tuple[float, float, float]]:
        span = max(
            bloque.get("spans", []),
            key=lambda elemento: elemento.get("tamaño", 0),
            default={},
        )
        fuente = span.get("fuente", "Helvetica").casefold()
        flags = int(span.get("flags", 0))
        negrita = bool(flags & 16) or "bold" in fuente
        cursiva = bool(flags & 2) or "italic" in fuente or "oblique" in fuente
        monoespaciada = bool(flags & 8) or any(
            nombre in fuente for nombre in ("mono", "courier", "typewriter")
        )
        serifada = bool(flags & 4) or any(
            nombre in fuente for nombre in ("times", "serif", "roman")
        )

        fuentes = {
            "co": {
                (False, False): "cour",
                (True, False): "cobo",
                (False, True): "coit",
                (True, True): "cobi",
            },
            "ti": {
                (False, False): "tiro",
                (True, False): "tibo",
                (False, True): "tiit",
                (True, True): "tibi",
            },
            "he": {
                (False, False): "helv",
                (True, False): "hebo",
                (False, True): "heit",
                (True, True): "hebi",
            },
        }
        familia = (
            "co" if monoespaciada else
            "ti" if serifada else
            "he"
        )
        fuente_pdf = fuentes[familia][(negrita, cursiva)]
        color = span.get("color", 0)
        if isinstance(color, (tuple, list)):
            color_rgb = tuple(float(canal) for canal in color)
        else:
            color_rgb = (
                ((int(color) >> 16) & 255) / 255,
                ((int(color) >> 8) & 255) / 255,
                (int(color) & 255) / 255,
            )

        return fuente_pdf, color_rgb

    @staticmethod
    def _insertar_traduccion(
        pagina,
        trabajo: dict,
        alineaciones: dict,
        tamaño_minimo: float,
    ) -> float:
        bloque = trabajo["bloque"]
        rect = pymupdf.Rect(bloque["bbox"])
        area_texto = pymupdf.Rect(
            rect.x0 - 1,
            rect.y0 - 1.5,
            rect.x1 + 1,
            rect.y1 + 2,
        )

        tamaños_originales = [
            span["tamaño"]
            for span in bloque.get("spans", [])
            if span.get("tamaño", 0) > 0
        ]
        tamaño_fuente = max(
            max(tamaños_originales, default=11),
            tamaño_minimo,
        )
        fuente, color = ReconstructorPDF._estilo_traduccion(bloque)
        alineacion = alineaciones.get(
            bloque.get("alineacion", "indeterminada"),
            pymupdf.TEXT_ALIGN_LEFT,
        )

        while True:
            resultado = pagina.insert_textbox(
                area_texto,
                trabajo["traduccion"],
                fontname=fuente,
                fontsize=tamaño_fuente,
                color=color,
                align=alineacion,
            )

            if resultado >= 0 or tamaño_fuente <= tamaño_minimo:
                return resultado

            tamaño_fuente = max(
                tamaño_minimo,
                round(tamaño_fuente - 0.5, 2),
            )

    def reconstruir(
        self,
        pdf_original: str | Path,
        pdf_salida: str | Path,
        bloques: list[dict],
        traducciones: list[str],
        tamaño_minimo: float = 0.3,
    ) -> bool:
        if len(bloques) != len(traducciones):
            raise ValueError(
                "La cantidad de bloques y traducciones debe coincidir."
            )

        if tamaño_minimo <= 0:
            raise ValueError("El tamaño mínimo debe ser positivo.")

        pdf_original = Path(pdf_original)
        pdf_salida = Path(pdf_salida)

        if pdf_original.resolve() == pdf_salida.resolve():
            raise ValueError(
                "El archivo de salida no puede ser el original."
            )

        # Preparar únicamente los bloques que necesitan reemplazo.
        trabajos = []

        for bloque, traduccion in zip(bloques, traducciones):
            texto_original = bloque["texto"]

            if not traduccion or not traduccion.strip():
                continue

            tiene_imagen = (
                bloque.get("texto_en_imagen")
                or bloque.get("regiones_imagen")
            )
            if (
                traduccion.strip() == texto_original.strip()
                and not tiene_imagen
            ):
                continue

            trabajos.append({
                "bloque": bloque,
                "traduccion": traduccion.strip(),
            })

        if not trabajos:
            raise ValueError(
                "No hay bloques que necesiten ser traducidos."
            )

        # Agrupar los reemplazos por página.
        trabajos_por_pagina = defaultdict(list)

        for trabajo in trabajos:
            numero_pagina = trabajo["bloque"]["pagina"]
            trabajos_por_pagina[numero_pagina].append(trabajo)

        alineaciones = {
            "izquierda": pymupdf.TEXT_ALIGN_LEFT,
            "centro": pymupdf.TEXT_ALIGN_CENTER,
            "derecha": pymupdf.TEXT_ALIGN_RIGHT,
        }

        with pymupdf.open(pdf_original) as documento:
            trabajos_exitosos = []
            trabajos_sin_caber = []
            error_insercion = None

            # Probar cada página en una copia para no borrar el original
            # de los bloques que no se puedan insertar.
            for numero_pagina, trabajos_pagina in trabajos_por_pagina.items():
                if not 0 <= numero_pagina < len(documento):
                    raise ValueError(
                        f"Número de página fuera de rango: {numero_pagina}."
                    )

                documento_prueba = pymupdf.open()
                trabajos_pagina_exitosos = []

                try:
                    documento_prueba.insert_pdf(
                        documento,
                        from_page=numero_pagina,
                        to_page=numero_pagina,
                    )
                    pagina_prueba = documento_prueba[0]
                    self._redactar_bloques(
                        pagina_prueba,
                        trabajos_pagina,
                    )

                    for trabajo in trabajos_pagina:
                        resultado = self._insertar_traduccion(
                            pagina_prueba,
                            trabajo,
                            alineaciones,
                            tamaño_minimo,
                        )

                        if resultado < 0:
                            trabajos_sin_caber.append(trabajo)
                            continue

                        trabajos_pagina_exitosos.append(trabajo)
                except Exception as error:
                    error_insercion = (
                        numero_pagina,
                        f"{type(error).__name__}: {error}",
                    )
                finally:
                    documento_prueba.close()

                if error_insercion:
                    break

                trabajos_exitosos.extend(trabajos_pagina_exitosos)

            exitosos_por_pagina = defaultdict(list)

            for trabajo in trabajos_exitosos:
                exitosos_por_pagina[trabajo["bloque"]["pagina"]].append(
                    trabajo
                )

            # Aplicar únicamente las redacciones cuya traducción pasó la prueba.
            for numero_pagina, trabajos_pagina in exitosos_por_pagina.items():
                try:
                    pagina = documento[numero_pagina]
                    self._redactar_bloques(pagina, trabajos_pagina)

                    for trabajo in trabajos_pagina:
                        resultado = self._insertar_traduccion(
                            pagina,
                            trabajo,
                            alineaciones,
                            tamaño_minimo,
                        )

                        if resultado < 0:
                            raise RuntimeError(
                                "La traducción dejó de caber después de "
                                "superar la validación previa."
                            )
                except Exception as error:
                    error_insercion = (
                        numero_pagina,
                        f"{type(error).__name__}: {error}",
                    )
                    break

            if error_insercion:
                numero_pagina_fallida, motivo = error_insercion
                trabajos_exitosos = [
                    trabajo
                    for trabajo in trabajos_exitosos
                    if trabajo["bloque"]["pagina"] < numero_pagina_fallida
                ]

                if numero_pagina_fallida == 0:
                    raise ValueError(
                        "Falló la reconstrucción en la primera página; "
                        f"no hay páginas anteriores para guardar: {motivo}"
                    )

                for numero in range(
                    len(documento) - 1,
                    numero_pagina_fallida - 1,
                    -1,
                ):
                    documento.delete_page(numero)

            pdf_salida.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            documento.save(
                pdf_salida,
                garbage=4,
                deflate=True,
            )

        if error_insercion:
            print(f"PDF parcial generado: {pdf_salida}")
        else:
            print(f"PDF generado correctamente: {pdf_salida}")

        print(f"Bloques reemplazados: {len(trabajos_exitosos)}")

        for trabajo in trabajos_sin_caber:
            pagina = trabajo["bloque"]["pagina"] + 1
            texto = " ".join(trabajo["bloque"]["texto"].split())[:80]
            print(
                f"Advertencia: la traducción no cabe en la página {pagina} "
                f"ni a {tamaño_minimo:g} puntos; se conservó el texto "
                f"original de ese bloque: {texto!r}"
            )

        if error_insercion:
            print(
                f"Reconstrucción parcial: falló la página "
                f"{numero_pagina_fallida + 1} ({motivo}). "
                f"El PDF contiene las {numero_pagina_fallida} páginas "
                "anteriores completas."
            )

        return error_insercion is not None
