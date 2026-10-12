
from collections import defaultdict
from pathlib import Path

import pymupdf


class ReconstructorPDF:
    """Reemplaza bloques de texto de un PDF y guarda una copia."""

    def reconstruir(
        self,
        pdf_original: str | Path,
        pdf_salida: str | Path,
        bloques: list[dict],
        traducciones: list[str],
        tamaño_minimo: float = 7,
    ) -> None:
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

            # FASE 1: agregar todas las redacciones por página.
            for numero_pagina, trabajos_pagina in trabajos_por_pagina.items():
                pagina = documento[numero_pagina]

                for trabajo in trabajos_pagina:
                    rect = pymupdf.Rect(
                        trabajo["bloque"]["bbox"]
                    )

                    area_borrado = pymupdf.Rect(
                        rect.x0 - 1,
                        rect.y0 - 1,
                        rect.x1 + 1,
                        rect.y1 + 1,
                    )

                    pagina.add_redact_annot(
                        area_borrado,
                        fill=(1, 1, 1),
                    )

            # FASE 2: aplicar las redacciones una sola vez por página.
            for numero_pagina in trabajos_por_pagina:
                documento[numero_pagina].apply_redactions(
                    images=0,
                    graphics=0,
                )

            # FASE 3: insertar las traducciones.
            errores = []

            for trabajo in trabajos:
                bloque = trabajo["bloque"]
                traduccion = trabajo["traduccion"]

                pagina = documento[bloque["pagina"]]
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

                resultado = -1

                while True:
                    resultado = pagina.insert_textbox(
                        area_texto,
                        traduccion,
                        fontname="hebo",
                        fontsize=tamaño_fuente,
                        color=(0, 0, 0),
                        align=alineacion,
                    )

                    if resultado >= 0:
                        break

                    if tamaño_fuente <= tamaño_minimo:
                        break

                    tamaño_fuente = max(
                        tamaño_minimo,
                        round(tamaño_fuente - 0.5, 2),
                    )

                if resultado < 0:
                    errores.append({
                        "pagina": bloque["pagina"] + 1,
                        "texto": bloque["texto"][:60],
                        "traduccion": traduccion[:60],
                    })

            # Si algo no cabe, no guardar un PDF incompleto.
            if errores:
                detalle = "\n".join(
                    f"- Página {error['pagina']}: "
                    f"{error['texto']!r} -> "
                    f"{error['traduccion']!r}"
                    for error in errores
                )

                raise ValueError(
                    "No se pudieron insertar todas las traducciones. "
                    "No se guardó el PDF de salida:\n"
                    f"{detalle}"
                )

            pdf_salida.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            documento.save(
                pdf_salida,
                garbage=4,
                deflate=True,
            )

        print(f"PDF generado correctamente: {pdf_salida}")
        print(f"Bloques reemplazados: {len(trabajos)}")
