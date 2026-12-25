
from collections import defaultdict
from pathlib import Path

import pymupdf


class ReconstructorPDF:
    """Reemplaza bloques de texto de un PDF y guarda una copia."""

    @staticmethod
    def _redactar_bloques(pagina, trabajos: list[dict]) -> None:
        for trabajo in trabajos:
            rect = pymupdf.Rect(trabajo["bloque"]["bbox"])
            area_borrado = pymupdf.Rect(
                rect.x0 - 1,
                rect.y0 - 1,
                rect.x1 + 1,
                rect.y1 + 1,
            )
            pagina.add_redact_annot(area_borrado, fill=(1, 1, 1))

        pagina.apply_redactions(images=2, graphics=0)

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
        alineacion = alineaciones.get(
            bloque.get("alineacion", "indeterminada"),
            pymupdf.TEXT_ALIGN_LEFT,
        )

        while True:
            resultado = pagina.insert_textbox(
                area_texto,
                trabajo["traduccion"],
                fontname="hebo",
                fontsize=tamaño_fuente,
                color=(0, 0, 0),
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
        tamaño_minimo: float = 1,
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

            if traduccion.strip() == texto_original.strip():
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
                            error_insercion = (
                                numero_pagina,
                                "la traducción no cabe ni reduciendo la "
                                f"fuente a {tamaño_minimo:g} puntos",
                            )
                            break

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

        if error_insercion:
            print(
                f"Reconstrucción parcial: falló la página "
                f"{numero_pagina_fallida + 1} ({motivo}). "
                f"El PDF contiene las {numero_pagina_fallida} páginas "
                "anteriores completas."
            )

        return error_insercion is not None
